import json
import time

from openai import OpenAIError

from apps.chatbot.llm import FollowUps, structured_response
from apps.chatbot.state import RAGState


def format_distance(detail, kind="subway"):
    from .neo4j_search_node import LABELS

    name = detail.get("name") or LABELS[kind]
    if kind == "subway" and not name.split("(")[0].endswith("역"):
        name = name.replace("(", "역(", 1) if "(" in name else name + "역"
    elif kind != "subway" and LABELS[kind] not in name:
        name = f"{LABELS[kind]} {name}"
    text = f"{name} 직선 {detail['dist']}m"
    minutes = detail.get("time")
    if minutes is not None:
        text += f" (도보 약 {minutes}분)" if minutes else " (도보 1분 미만 추정)"
    return text


def recommendation_reason(item, state):
    """Use only verified amounts, stored distances and explicit matches in the listing."""
    filters = state.get("hard_filters") or {}
    reasons = []
    for kind, detail in item.get("nearby", {}).items():
        reasons.append(format_distance(detail, kind))
    row = item["postgres_details"]
    for key, column, label in (
        ("max_rent", "monthly_rent", "월세"),
        ("max_deposit", "deposit", "보증금"),
    ):
        if filters.get(key) is not None and row.get(column) is not None:
            diff = filters[key] - row[column]
            reasons.append(
                f"{label} 상한보다 {diff:,}만원 저렴"
                if diff
                else f"{label} 상한과 일치"
            )
    tags = [
        tag
        for tag in state.get("soft_filters") or []
        if tag in (item.get("style_tags") or [])
    ]
    if tags:
        reasons.append("매물 태그에 " + ", ".join(tags) + " 표시")
    elif state.get("soft_filters") or state.get("unmapped_styles"):
        reasons.append("선호 스타일은 매물 태그에서 확인되지 않음")
    if not reasons:
        reasons.append(
            " ".join(
                filter(
                    None,
                    [
                        filters.get("location"),
                        row.get("deal_type"),
                        row.get("building_type"),
                    ],
                )
            )
            + " 조건에 해당"
        )
    return " · ".join(reasons)


def generate(state: RAGState) -> RAGState:
    if state.get("error_type") == "search_unavailable":
        state["answer"] = (
            "검색 서비스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."
        )
        return state
    # 검색 시작 시간 기록 (로깅용)
    start_time = time.time()

    question = state["question"]
    graph_results = state.get("graph_results", [])
    sql_results = state.get("sql_results", [])
    search_context = state.get("search_context")
    use_cache = state.get("use_cache", False)

    print(f"\n{'=' * 60}")
    print("[LLM] 🚀 답변 생성 시작")
    print(f"{'=' * 60}")

    def format_details(details):
        return ", ".join(format_distance(d) for d in details)

    # Process and Merge Results
    unique_results = []
    seen_ids = set()

    # graph_results를 ID 맵으로 변환
    graph_map = {}
    if isinstance(graph_results, list):
        for item in graph_results:
            if isinstance(item, list):
                for sub in item:
                    if isinstance(sub, dict):
                        gid = sub.get("p.id") or sub.get("id")
                        if gid:
                            graph_map[str(gid)] = sub
            elif isinstance(item, dict):
                gid = item.get("p.id") or item.get("id")
                if gid:
                    graph_map[str(gid)] = item

    # sql_results 순서대로 병합
    for sql_row in sql_results:
        prop_id = sql_row.get("land_num") or sql_row.get("land_id")
        if not prop_id:
            continue

        prop_id_str = str(prop_id)
        if prop_id_str not in seen_ids:
            seen_ids.add(prop_id_str)

            # graph_results에서 기본 정보 가져오기
            result = graph_map.get(prop_id_str, {})

            # 병합
            merged = {**result}
            merged["postgres_details"] = sql_row

            # ID 필드 통일
            if "id" not in merged:
                merged["id"] = prop_id_str

            merged["formatted_poi"] = format_details(result.get("poi_details", []))

            # 5. Pre-generate detail link (확실한 링크 생성!)
            postgres_details = merged.get("postgres_details", {})
            land_id = postgres_details.get("land_id")
            if land_id:
                merged["detail_link"] = f"[📋 상세보기](/landDetail/{land_id})"
            else:
                merged["detail_link"] = ""

            # 6. 외부 URL 제거 (LLM이 내부 링크만 사용하도록)
            if "url" in postgres_details:
                del postgres_details["url"]

            unique_results.append(merged)

    context = unique_results
    print("\n[Generate] ✅ Context merging complete!")
    print(
        f"[Generate] 📝 Prepared {len(context)} unique properties for answer generation"
    )

    # ★★★ 핵심 수정: 좌측 리스트 순서 동기화 ★★★
    # 챗봇 답변과 좌측 매물 리스트의 순서를 일치시키기 위해 graph_results 업데이트
    state["graph_results"] = unique_results

    # Check for zero results - return immediately without LLM call
    if not context or len(context) == 0:
        print("[Generate] ⚠️ No results found - returning 'no match' message")
        state["answer"] = "죄송합니다. 해당 조건을 만족하는 매물이 없습니다."

        return state

    # Select top 3 for display
    context_for_display = context[:3]
    print(f"[Generate] 📊 Showing top 3 out of {len(context)} total results")

    # ------------------------------------------------------------------
    # [Input Diet] LLM 입력 데이터 최적화
    # ------------------------------------------------------------------
    slim_context = []

    for item in context_for_display:
        new_item = item.copy()
        new_item["reason"] = recommendation_reason(item, state)

        # 1. postgres_details 경량화 (White-listing)
        details = item.get("postgres_details", {})
        slim_details = {}

        whitelist_keys = [
            "address",
            "trade_info",
            "listing_info",
            "floor_info",
            "direction",
        ]
        for k in whitelist_keys:
            if k in details:
                slim_details[k] = details[k]

        # 2. 가격 정보 Pre-formatting (토큰 절약) - trade_info에서 직접 파싱
        trade_info = details.get("trade_info", {})

        # trade_info가 딕셔너리인지 확인
        if isinstance(trade_info, dict):
            trade_type = trade_info.get("거래유형", "")
            deposit_str = trade_info.get("보증금", "-")
            rent_str = trade_info.get("월세", "-")
            sale_str = trade_info.get("매매가", "-")

            # 가격 문자열 생성
            if trade_type == "월세":
                if rent_str and rent_str != "-":
                    price_str = f"보증금 {deposit_str}, 월세 {rent_str}"
                else:
                    price_str = f"보증금 {deposit_str}"
            elif trade_type == "전세":
                price_str = f"전세 {deposit_str}"
            elif trade_type == "매매":
                price_str = f"매매 {sale_str}"
            elif trade_type == "단기임대":
                if rent_str and rent_str != "-":
                    price_str = f"단기임대 보증금 {deposit_str}, 월세 {rent_str}"
                else:
                    price_str = f"단기임대 보증금 {deposit_str}"
            else:
                # 기타: 있는 정보로 조합
                parts = []
                if deposit_str and deposit_str != "-":
                    parts.append(f"보증금 {deposit_str}")
                if rent_str and rent_str != "-":
                    parts.append(f"월세 {rent_str}")
                if sale_str and sale_str != "-":
                    parts.append(f"매매 {sale_str}")
                price_str = ", ".join(parts) if parts else "가격 정보 없음"
        else:
            price_str = "가격 정보 없음"

        slim_details["formatted_price"] = price_str

        # trade_info는 LLM에 보내지 않음 (formatted_price로 대체)
        slim_details.pop("trade_info", None)

        # 3. listing_info 파싱 (면적과 방/욕실 분리)
        listing_info = slim_details.get("listing_info", "")
        if listing_info:
            import re

            # listing_info가 딕셔너리인 경우
            if isinstance(listing_info, dict):
                # 딕셔너리에서 직접 값 추출
                area_info = listing_info.get(
                    "전용/공급면적", listing_info.get("면적", "")
                )
                room_info = listing_info.get("방/욕실개수", "")

                if not area_info:
                    # 다른 키 시도
                    for key in listing_info:
                        if "면적" in key or "㎡" in str(listing_info.get(key, "")):
                            area_info = str(listing_info[key])
                            break

                if not room_info:
                    for key in listing_info:
                        if "방" in key or "욕실" in key:
                            room_info = str(listing_info[key])
                            break

                # m2를 ㎡로 통일하고, 빈 값(-㎡, -평) 제거
                area_str = (
                    str(area_info).replace("m2", "㎡").replace("M2", "㎡")
                    if area_info
                    else ""
                )
                import re

                # "/-㎡" 제거 (슬래시 뒤의 빈 면적)
                area_str = re.sub(r"/-㎡", "", area_str)
                # "/-평" 제거 (슬래시 뒤의 빈 평수)
                area_str = re.sub(r"/-평", "", area_str)
                area_str = area_str.strip()
                slim_details["listing_area"] = area_str

                # "1개/1개" 또는 "1/1" 형식을 "방 X개, 욕실 X개"로 변환
                room_str = str(room_info) if room_info else ""
                if room_str and "/" in room_str:
                    parts = room_str.replace("개", "").split("/")
                    if len(parts) == 2:
                        room_str = f"방 {parts[0].strip()}개, 욕실 {parts[1].strip()}개"
                slim_details["listing_room"] = room_str
            else:
                # 문자열인 경우 정규식으로 추출
                listing_str = str(listing_info)

                # 면적 추출
                area_match = re.search(
                    r"전용\s*[\d.]+㎡?\s*/\s*공급\s*[\d.]+㎡?", listing_str
                )
                if area_match:
                    slim_details["listing_area"] = area_match.group()
                else:
                    alt_area = re.search(r"[\d.]+㎡", listing_str)
                    slim_details["listing_area"] = alt_area.group() if alt_area else ""

                # 방/욕실 추출
                room_match = re.search(r"방\s*\d+개", listing_str)
                bath_match = re.search(r"욕실\s*\d+개", listing_str)
                room_info = room_match.group() if room_match else ""
                bath_info = bath_match.group() if bath_match else ""
                slim_details["listing_room"] = f"{room_info}, {bath_info}".strip(", ")

            # 원본 listing_info 삭제
            del slim_details["listing_info"]

        new_item["postgres_details"] = slim_details

        # 3. 불필요한 중간 데이터 삭제
        for key in [
            "poi_details",
            "med_details",
            "pharm_details",
            "conv_details",
            "park_details",
            "edu_details",
            "trans_details",
            "police_details",
            "fire_details",
        ]:
            if key in new_item:
                del new_item[key]

        slim_context.append(new_item)

    # 가격, 주소, 순위, 링크는 검색 결과에서 그대로 표시한다.
    parts = []
    for rank, item in enumerate(slim_context, 1):
        details = item.get("postgres_details", {})
        parts.append(f"""**{rank}순위**
- 추천 근거: {item["reason"]}
- 주소: {details.get("address") or "주소 정보 없음"}
- 가격: {details.get("formatted_price") or "가격 정보 없음"}
- 면적: {details.get("listing_area") or "정보 없음"}
- 구성: {details.get("listing_room") or "정보 없음"}
- 역: {item.get("formatted_poi") or "정보 없음"}
{item.get("detail_link", "")}""")

    if parts:
        try:
            suggestions = structured_response(
                FollowUps,
                "서울 매물 검색 사용자가 이어서 입력할 짧고 서로 다른 한국어 질문 두 개를 작성하세요. "
                "검색 조건을 좁히거나 바꿀 수 있도록 한 줄씩 번호 없이 작성하세요.",
                json.dumps(
                    {
                        "question": question,
                        "previous_search": search_context if use_cache else None,
                        "listings": parts,
                    },
                    ensure_ascii=False,
                ),
            )
            if suggestions.questions:
                parts.append(
                    "💡 추가질문\n"
                    + "\n".join(q.strip() for q in suggestions.questions)
                )
        except (OpenAIError, ValueError) as exc:
            print(f"[Generate] 후속 질문 생성 실패: {type(exc).__name__}")

    state["answer"] = "\n\n".join(parts)
    print(f"[Generate] 매물 {len(slim_context)}건, {time.time() - start_time:.2f}s")
    return state
