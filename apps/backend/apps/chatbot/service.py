import logging
import time
from functools import lru_cache

from asgiref.sync import sync_to_async

from apps.search.models import UserSearchLog

from .redis_cache import (
    clear_collected_conditions,
    get_collected_conditions,
    get_search_context,
    reset_session,
    save_collected_conditions,
    save_conversation_turn,
    save_search_context,
)

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_graph():
    from .graph import create_rag_graph

    return create_rag_graph()


def _load_state(question, session_id):

    context = get_search_context(session_id)
    return {
        "question": question,
        "session_id": session_id,
        "previous_filters": context.get("filters"),
        "cached_property_ids": context.get("property_ids", [])[:3],
        "accumulated_results": context.get("accumulated_results", {}),
        "collected_conditions": get_collected_conditions(session_id),
    }


async def ask(question, session_id):
    start = time.monotonic()
    state = await sync_to_async(_load_state)(question, session_id)
    graph = await sync_to_async(get_graph)()
    result = await graph.ainvoke(state)
    return await sync_to_async(_build_response)(state, result, start)


def _build_response(state, result, start):
    question = state["question"]
    session_id = state["session_id"]
    if result.get("error_type"):
        return {
            "answer": result["answer"],
            "session_id": session_id,
            "awaiting_input": False,
            "properties": [],
        }
    if result.get("reset_session") and result.get("session_id"):
        reset_session(session_id)
    conditions = result.get("collected_conditions") or {}
    filters = {
        key: result.get(key)
        for key in (
            "hard_filters",
            "soft_filters",
            "unmapped_styles",
            "search_strategy",
            "ranking_priority",
        )
    }
    info = _format_filter_info(
        conditions,
        filters["hard_filters"],
        filters["soft_filters"],
        filters["search_strategy"],
    )
    props = result.get("graph_results") or []
    ids = [str(p["id"]) for p in props]
    pending = result.get("pending_question")
    answer = pending or result["answer"]
    if pending:
        save_collected_conditions(session_id, conditions)
    elif props and result["intent"] not in ("compare", "detail"):
        save_search_context(session_id, ids, props, filters)
        clear_collected_conditions(session_id)
    save_conversation_turn(session_id, question, answer)
    if props and not pending:
        try:
            UserSearchLog.objects.create(
                session_id=session_id,
                query=question,
                result_ids=ids,
                result_count=len(props),
                filters=info["details"],
                search_duration_ms=int((time.monotonic() - start) * 1000),
            )
        except Exception:
            logger.exception("챗봇 검색 로그 저장 실패")
    return {
        "answer": answer,
        "session_id": session_id,
        "awaiting_input": bool(pending),
        "filter_info": info,
        "properties": props[:20],
        "result_count": len(props),
        **({"collected_conditions": conditions} if pending else {}),
    }


def _format_price_kr(val):
    """만원 단위 숫자를 한국어 금액 표현으로 변환 (예: 10000 -> 1억)"""
    if val is None:
        return ""
    try:
        # 숫자가 아닌 경우 (이미 '1억' 등으로 들어온 경우) 처리
        if isinstance(val, str) and not val.isdigit():
            return val

        val_int = int(val)
        if val_int >= 10000:
            eok = val_int // 10000
            man = val_int % 10000
            if man > 0:
                return f"{eok}억 {man}만원"
            return f"{eok}억"
        return f"{val_int}만원"
    except Exception:
        return str(val)


def _format_filter_info(
    collected: dict = None,
    hard_filters: dict = None,
    soft_filters: list = None,
    search_strategy: str = None,
) -> dict:
    """
    필터링 과정을 한국어로 포맷팅하여 사용자에게 표시

    Returns:
        {
            "summary": "홍대역 | 월세 | 풀옵션",  # 한 줄 요약
            "details": {
                "location": "홍대역",
                "deal_type": "월세",
                "style": ["풀옵션", "채광좋음"],
                ...
            },
            "search_strategy": "거리·조건"
        }
    """
    collected = collected or {}
    hard_filters = hard_filters or {}

    details = {}
    summary_parts = []

    # 위치 조건
    location = collected.get("location") or hard_filters.get("location")
    if location:
        details["location"] = location
        summary_parts.append(f"📍 {location}")

    # 시설 조건
    facilities = collected.get("facilities") or hard_filters.get("facilities", [])
    if facilities:
        facility_names = {
            "subway": "역세권",
            "convenience": "편세권",
            "safety": "치안좋음",
            "hospital": "병원가까움",
            "park": "공원가까움",
            "pharmacy": "약국",
            "general_hospital": "종합병원",
            "university": "대학가",
        }
        details["facilities"] = [facility_names.get(f, f) for f in facilities]

    # 거래 유형
    deal_type = collected.get("deal_type") or hard_filters.get("deal_type")
    if deal_type:
        details["deal_type"] = deal_type
        summary_parts.append(f"🏠 {deal_type}")

    # 건물 타입
    building_type = collected.get("building_type") or hard_filters.get("building_type")
    if building_type:
        details["building_type"] = building_type
        summary_parts.append(f"🏢 {building_type}")

    # 가격 조건
    price_info = collected.get("price_info", {})
    max_deposit = price_info.get("max_deposit", hard_filters.get("max_deposit"))
    max_rent = price_info.get("max_rent", hard_filters.get("max_rent"))
    price_name = {"매매": "매매가", "전세": "전세가"}.get(deal_type, "보증금")
    if max_deposit is not None:
        deposit_str = _format_price_kr(max_deposit)
        details["max_deposit"] = f"{deposit_str} 이하"
        summary_parts.append(f"💰 {price_name} {deposit_str}↓")
    if max_rent is not None:
        rent_str = _format_price_kr(max_rent)
        details["max_rent"] = f"{rent_str} 이하"
        summary_parts.append(f"💵 월세 {rent_str}↓")

    # 스타일/선호도
    styles = collected.get("style") or soft_filters or []
    if styles:
        details["style"] = styles if isinstance(styles, list) else [styles]
        style_str = ", ".join(details["style"][:3])  # 최대 3개만 표시
        if len(details["style"]) > 3:
            style_str += f" 외 {len(details['style']) - 3}개"
        summary_parts.append(f"✨ {style_str}")

    # 제외 조건 (층, 방향 등)
    excluded_floors = collected.get("excluded_floors") or hard_filters.get(
        "excluded_floors", []
    )
    if excluded_floors:
        details["excluded_floors"] = (
            excluded_floors if isinstance(excluded_floors, list) else [excluded_floors]
        )
        summary_parts.append(f"🚫 {', '.join(details['excluded_floors'])} 제외")

    # 선호 방향
    direction = collected.get("direction") or hard_filters.get("direction")
    if direction:
        details["direction"] = direction
        summary_parts.append(f"☀️ {direction}")

    # 옵션 (세탁기, 에어컨 등)
    options = collected.get("options") or hard_filters.get("options", [])
    if options:
        details["options"] = options if isinstance(options, list) else [options]
        # ★★★ 핵심 수정: 스타일(✨)과 중복되는 옵션은 요약에서 제외 (예: 풀옵션) ★★★
        summary_parts.append(f"🔧 {', '.join(details['options'][:2])}")

    for field, label, unit in (
        ("min_rent", "월세", "만원 이상"),
        ("min_deposit", price_name, "만원 이상"),
        ("max_size", "전용", "평 이하"),
    ):
        if hard_filters.get(field) is not None:
            details[field] = hard_filters[field]
            summary_parts.append(f"{label} {details[field]}{unit}")
    if hard_filters.get("limits"):
        details["limits"] = hard_filters["limits"]

    strategy_names = {
        "filters": "조건 검색",
        "hybrid": "키워드·벡터",
        "geo": "거리·조건",
        "geo_hybrid": "거리·키워드·벡터",
    }

    return {
        "summary": " | ".join(summary_parts) if summary_parts else "조건 수집 중...",
        "details": details,
        "search_strategy": strategy_names.get(search_strategy, search_strategy)
        if search_strategy
        else None,
    }
