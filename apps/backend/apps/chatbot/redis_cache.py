"""Redis storage for chat sessions."""

import json
import os
from functools import lru_cache

import redis

MAX_CONVERSATION_HISTORY = 5  # 최근 5개 질문만 유지


def save_conversation_turn(
    session_id: str, question: str, answer: str, ttl: int = 86400
):
    """
    대화 턴 저장 (최근 5개만 유지)

    Args:
        session_id: 세션 ID
        question: 사용자 질문
        answer: 챗봇 응답 (요약본)
        ttl: 캐시 유지 시간 (기본 24시간)
    """
    try:
        r = get_redis_client()
        key = f"conversation:{session_id}"

        # 기존 히스토리 로드
        existing = r.get(key)
        history = json.loads(existing) if existing else []

        # 새 턴 추가
        history.append(
            {
                "question": question,
                "answer": answer[:500] if answer else "",  # 답변은 500자로 제한
            }
        )

        # 최근 5개만 유지
        history = history[-MAX_CONVERSATION_HISTORY:]

        r.setex(key, ttl, json.dumps(history, ensure_ascii=False))
        print(
            f"[ConversationCache] ✓ Saved turn ({len(history)}/{MAX_CONVERSATION_HISTORY})"
        )
    except Exception as e:
        print(f"[ConversationCache] ✗ Save failed: {e}")


def get_conversation_history(session_id: str) -> list:
    """
    대화 히스토리 조회 (최근 5개)

    Returns:
        [{"question": "...", "answer": "..."}, ...]
    """
    try:
        r = get_redis_client()
        key = f"conversation:{session_id}"
        data = r.get(key)
        if data:
            history = json.loads(data)
            print(f"[ConversationCache] ✓ Loaded {len(history)} turns")
            return history
        print("[ConversationCache] No history for session")
        return []
    except Exception as e:
        print(f"[ConversationCache] ✗ Load failed: {e}")
        return []


@lru_cache(maxsize=1)
def get_redis_client():
    url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    return redis.from_url(
        url, decode_responses=True, socket_connect_timeout=3, socket_timeout=3
    )


def reset_session(session_id):
    get_redis_client().delete(
        *(
            f"{prefix}:{session_id}"
            for prefix in ("conversation", "conditions", "search", "session_loc")
        )
    )


def save_search_context(session_id, property_ids, graph_results, filters, ttl=7200):
    snapshot = {
        str(r["id"]): {
            k: r[k] for k in ("id", "style_tags", "poi_details", "nearby") if k in r
        }
        for r in graph_results[:3]
    }
    data = {
        "property_ids": property_ids[:3],
        "filters": filters,
        "accumulated_results": snapshot,
    }
    get_redis_client().setex(f"search:{session_id}", ttl, json.dumps(data))


def get_search_context(session_id: str) -> dict:
    """저장된 검색 컨텍스트 조회"""
    try:
        r = get_redis_client()
        key = f"search:{session_id}"
        data = r.get(key)
        if data:
            context = json.loads(data)
            print(
                f"[RedisCache] ✓ Loaded {len(context.get('property_ids', []))} IDs, facilities: {context.get('facility_types', [])}"
            )
            return context
        print("[RedisCache] No cached context for session")
        return {}
    except Exception as e:
        print(f"[RedisCache] ✗ Load failed: {e}")
        return {}


def save_collected_conditions(session_id: str, conditions: dict, ttl: int = 3600):
    """
    수집된 조건 저장 (1시간 유지)

    Args:
        session_id: 세션 ID
        conditions: {
            "location": "홍대역",
            "deal_type": "월세",
            "style": ["풀옵션", "채광좋음"],
            "price_info": {"max_deposit": 1000, "max_rent": 50}
        }
        ttl: 캐시 유지 시간 (기본 1시간)
    """
    try:
        r = get_redis_client()
        key = f"conditions:{session_id}"
        r.setex(key, ttl, json.dumps(conditions, ensure_ascii=False))
        print(f"[ConditionsCache] ✓ Saved conditions: {list(conditions.keys())}")
    except Exception as e:
        print(f"[ConditionsCache] ✗ Save failed: {e}")


def get_collected_conditions(session_id: str) -> dict:
    """
    수집된 조건 조회

    Returns:
        저장된 조건 dict (없으면 빈 dict)
    """
    try:
        r = get_redis_client()
        key = f"conditions:{session_id}"
        data = r.get(key)
        if data:
            conditions = json.loads(data)
            print(f"[ConditionsCache] ✓ Loaded conditions: {list(conditions.keys())}")
            return conditions
        print("[ConditionsCache] No conditions for session")
        return {}
    except Exception as e:
        print(f"[ConditionsCache] ✗ Load failed: {e}")
        return {}


def clear_collected_conditions(session_id: str):
    """조건 초기화 (검색 완료 후)"""
    try:
        r = get_redis_client()
        r.delete(f"conditions:{session_id}")
        print("[ConditionsCache] ✓ Cleared conditions")
    except Exception as e:
        print(f"[ConditionsCache] ✗ Clear failed: {e}")
