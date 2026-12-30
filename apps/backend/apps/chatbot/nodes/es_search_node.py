"""Apply the same hard constraints to geographic, text and vector candidates."""

from elastic_transport import ApiError, TransportError

from apps.chatbot.state import RAGState
from apps.search.es_client import get_es_client

from . import neo4j_search_node, soft_filter_rerank_node


def search(state: RAGState) -> RAGState:
    """두 검색 경로에 동일한 매물 범위와 필수 조건을 적용한다."""
    hard_filters = state.get("hard_filters") or {}
    existing_results = state.get("graph_results") or []
    soft_filters = state.get("soft_filters") or []
    unmapped_styles = state.get("unmapped_styles") or []
    try:
        es = get_es_client()
        must_clauses = []
        filter_clauses = []
        must_not_clauses = []

        if existing_results:
            ids = [str(r["id"]) for r in existing_results if r.get("id")]
            filter_clauses.append({"terms": {"land_num": ids}})
        elif state.get("graph_summary"):
            # 위치 검색 결과가 비어 있으면 다른 지역으로 검색 범위를 넓히지 않는다.
            filter_clauses.append({"match_none": {}})
        area = neo4j_search_node.administrative_area(hard_filters)
        if area:
            filter_clauses.append(
                {
                    "match": {
                        "address": {
                            "query": area,
                            "operator": "and",
                        }
                    }
                }
            )

        for field in ("building_type", "deal_type"):
            if hard_filters.get(field):
                filter_clauses.append({"term": {field: hard_filters[field]}})
        for key, field, op in (
            ("max_deposit", "deposit", "lte"),
            ("min_deposit", "deposit", "gte"),
            ("max_rent", "monthly_rent", "lte"),
        ):
            if hard_filters.get(key) is not None:
                filter_clauses.append({"range": {field: {op: hard_filters[key]}}})

        if hard_filters.get("direction"):
            must_clauses.append({"match": {"search_text": hard_filters["direction"]}})
        for floor in hard_filters.get("excluded_floors") or []:
            must_not_clauses.append({"match_phrase": {"search_text": floor}})
        for location in hard_filters.get("excluded_locations") or []:
            must_not_clauses.append({"match_phrase": {"address": location}})

        hard_query = {
            "bool": {
                "must": must_clauses or [{"match_all": {}}],
                "filter": filter_clauses,
                "must_not": must_not_clauses,
            }
        }
        results, relaxed = soft_filter_rerank_node.search(
            es, hard_query, soft_filters, unmapped_styles, existing_results
        )
        if relaxed:
            state["style_filter_removed"] = True
            state["original_soft_filters"] = soft_filters.copy()
            state["original_unmapped_styles"] = unmapped_styles.copy()
            state["soft_filters"] = []
            state["unmapped_styles"] = []

        if results:
            enriched = neo4j_search_node.enrich_properties_with_stations(
                [r["id"] for r in results if not r.get("nearby", {}).get("subway")]
            )
            stations = {str(e["id"]): e["poi_details"] for e in enriched}
            for result in results:
                station = result.get("nearby", {}).get("subway")
                result["poi_details"] = (
                    [station] if station else stations.get(result["id"], [])
                )

        applied_optional_filters = []

        # ★★★ 필터 이름 한글 매핑 (사용자 친화적 메시지용) ★★★
        FILTER_NAME_MAPPING = {
            "direction": "방향",
            "excluded_floors": "층수 제외",
            "max_rent": "월세 상한",
            "max_deposit": "보증금 상한",
            "min_deposit": "보증금 하한",
            "options": "옵션",
            "style": "스타일",
            "unmapped_style": "스타일 키워드",
            "building_type": "건물 유형",
        }

        # ★★★ 이미 제거된 필터 목록 확인 (무한 루프 방지) ★★★
        removed_filters = state.get("removed_filters", [])

        # 제거 가능한 필터 식별 (필수가 아닌 조건들, 이미 제거된 것 제외)
        # 우선순위: 스타일 > 방향 > 층수 > 옵션 > 가격

        # 1. 스타일 필터 (가장 먼저 제거 제안)
        current_soft_filters = state.get("soft_filters", [])
        if current_soft_filters and "style" not in removed_filters:
            style_str = (
                ", ".join(current_soft_filters[:2])
                if len(current_soft_filters) > 2
                else ", ".join(current_soft_filters)
            )
            applied_optional_filters.append(
                ("style", style_str, FILTER_NAME_MAPPING["style"])
            )

        # 2. 매핑되지 않은 스타일 키워드
        current_unmapped_styles = state.get("unmapped_styles", [])
        if current_unmapped_styles and "unmapped_style" not in removed_filters:
            unmapped_str = (
                ", ".join(current_unmapped_styles[:2])
                if len(current_unmapped_styles) > 2
                else ", ".join(current_unmapped_styles)
            )
            applied_optional_filters.append(
                ("unmapped_style", unmapped_str, FILTER_NAME_MAPPING["unmapped_style"])
            )

        # 3. 방향 필터
        if hard_filters.get("direction") and "direction" not in removed_filters:
            applied_optional_filters.append(
                (
                    "direction",
                    hard_filters.get("direction"),
                    FILTER_NAME_MAPPING["direction"],
                )
            )

        # 4. 층수 제외 필터
        if (
            hard_filters.get("excluded_floors")
            and "excluded_floors" not in removed_filters
        ):
            floors_str = ", ".join(hard_filters.get("excluded_floors", []))
            applied_optional_filters.append(
                ("excluded_floors", floors_str, FILTER_NAME_MAPPING["excluded_floors"])
            )

        # 5. 옵션 필터
        if hard_filters.get("options") and "options" not in removed_filters:
            options = hard_filters.get("options", [])
            if options:
                options_str = (
                    ", ".join(options[:3]) if len(options) > 3 else ", ".join(options)
                )
                applied_optional_filters.append(
                    ("options", options_str, FILTER_NAME_MAPPING["options"])
                )

        # 6. 가격 필터 (마지막에 제거 제안)
        if hard_filters.get("max_rent") and "max_rent" not in removed_filters:
            applied_optional_filters.append(
                (
                    "max_rent",
                    f"{hard_filters.get('max_rent')}만원",
                    FILTER_NAME_MAPPING["max_rent"],
                )
            )
        if hard_filters.get("max_deposit") and "max_deposit" not in removed_filters:
            applied_optional_filters.append(
                (
                    "max_deposit",
                    f"{hard_filters.get('max_deposit')}만원",
                    FILTER_NAME_MAPPING["max_deposit"],
                )
            )

        # 결과가 적고 제거 가능한 필터가 있으면 제안
        if not results and applied_optional_filters:
            state["suggest_filter_removal"] = True
            state["low_result_filters"] = applied_optional_filters

            # ★★★ 제안 메시지 생성 (Requirements 7.2) ★★★
            first_filter = applied_optional_filters[0]
            filter_key, filter_value, filter_display_name = first_filter

            # ★★★ 핵심 수정: collected_conditions에 pending_filter_removal 설정 ★★★
            # 이렇게 해야 query_analyzer에서 사용자의 "응", "웅" 응답을 처리할 수 있음
            collected = state.get("collected_conditions", {}) or {}
            collected["pending_filter_removal"] = filter_key
            collected["pending_filter_value"] = filter_value
            collected["pending_filter_display_name"] = filter_display_name

            # ★★★ 현재 필터 상태 저장 (복원용) ★★★
            collected["saved_hard_filters"] = hard_filters.copy()
            collected["saved_soft_filters"] = state.get("soft_filters", []).copy()
            collected["saved_unmapped_styles"] = state.get("unmapped_styles", []).copy()

            state["collected_conditions"] = collected
            print(
                f"[ES Keyword] 🔧 pending_filter_removal 설정: {filter_key} ('{filter_value}')"
            )
            print(
                f"[ES Keyword] 💡 저결과 감지! 제거 가능 필터: {[(f[0], f[1]) for f in applied_optional_filters]}"
            )
        else:
            state["suggest_filter_removal"] = False
            state["low_result_filters"] = []
            state["filter_removal_message"] = ""

        state["graph_results"] = results
    except (ApiError, TransportError) as exc:
        print(f"[ES] 검색 실패: {type(exc).__name__}")
        state["error_type"] = "search_unavailable"
        state["graph_results"] = []

    return state
