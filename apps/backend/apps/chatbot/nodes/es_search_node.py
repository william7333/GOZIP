"""Apply the same hard constraints to geographic, text and vector candidates."""

import re

from elastic_transport import ApiError, TransportError

from apps.chatbot.state import RAGState
from apps.search.es_client import get_es_client

from . import listing_facts, neo4j_search_node, soft_filter_rerank_node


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

        ids = []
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
        price = "sale_price" if hard_filters.get("deal_type") == "매매" else "deposit"
        for key, field, op in (
            ("max_deposit", price, "lte"),
            ("min_deposit", price, "gte"),
            ("min_rent", "monthly_rent", "gte"),
            ("max_rent", "monthly_rent", "lte"),
        ):
            if hard_filters.get(key) is not None:
                filter_clauses.append({"range": {field: {op: hard_filters[key]}}})

        matching = listing_facts.restrict(hard_filters, area, ids)
        if matching is not None:
            filter_clauses.append(
                {"terms": {"land_num": matching}} if matching else {"match_none": {}}
            )
        for location in hard_filters.get("excluded_locations") or []:
            must_not_clauses.append({"match_phrase": {"address": location}})

        hard_query = {
            "bool": {
                "must": must_clauses or [{"match_all": {}}],
                "filter": filter_clauses,
                "must_not": must_not_clauses,
            }
        }
        relaxed = False
        if state.get("similar_id"):
            results = soft_filter_rerank_node.similar(
                es, hard_query, state["similar_id"], existing_results
            )
            if results is None:
                return {
                    "error_type": "missing_embedding",
                    "answer": "기준 매물의 유사도 정보를 확인할 수 없어요.",
                    "graph_results": [],
                }
        else:
            order = None
            if state.get("ranking_priority") == "price" or not (
                soft_filters or unmapped_styles or existing_results
            ):
                fields = [price, "land_num"]
                if hard_filters.get("deal_type") in ("월세", "단기임대"):
                    fields.insert(0, "monthly_rent")
                if "보증금" in state.get("question", "") and re.search(
                    r"보증금[이가 ]*(?:낮|높|순|저렴|싼|비싼)",
                    state.get("question", ""),
                ):
                    fields = [price, "land_num"]
                descending = re.search(
                    "비싼|높은 순|높은순|고가|내림차|최고가", state.get("question", "")
                )
                order = [
                    {field: "desc" if descending and i == 0 else "asc"}
                    for i, field in enumerate(fields)
                ]
            results, relaxed = soft_filter_rerank_node.search(
                es,
                hard_query,
                soft_filters,
                unmapped_styles,
                existing_results,
                order,
                state.get("ranking_priority", "style"),
            )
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

        return {"graph_results": results, "style_filter_removed": relaxed}
    except (ApiError, TransportError):
        return {"error_type": "search_unavailable", "graph_results": []}
