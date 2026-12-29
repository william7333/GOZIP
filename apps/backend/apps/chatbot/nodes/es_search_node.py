"""Filter Neo4j candidates for intermediate chat results."""
import logging
from typing import Any, Dict, List, Optional

from apps.search.es_client import ES_INDEX_NAME, get_es_client

logger = logging.getLogger(__name__)


def build_hybrid_query(
    keyword: Optional[str] = None,
    candidate_ids: Optional[List[str]] = None,
    style_tags: Optional[List[str]] = None,
    min_deposit: Optional[int] = None,
    max_deposit: Optional[int] = None,
    building_type: Optional[str] = None,
    deal_type: Optional[str] = None,
    max_rent: Optional[int] = None,
) -> Dict[str, Any]:
    """
    하이브리드 검색을 위한 ES bool 쿼리 빌드
    """
    query: Dict[str, Any] = {
        "bool": {
            "must": [],
            "filter": [],
            "should": []
        }
    }

    # 키워드 검색 (search_text 필드)
    if keyword:
        query["bool"]["should"].append({
            "multi_match": {
                "query": keyword,
                "fields": ["search_text^3", "address^2", "style_tags"],
                "type": "best_fields"
            }
        })

    # 후보 ID 필터 (Neo4j 결과 기반)
    if candidate_ids:
        query["bool"]["filter"].append({
            "terms": {"land_num": candidate_ids}
        })

    # 스타일 태그 필터
    if style_tags:
        query["bool"]["filter"].append({
            "terms": {"style_tags": style_tags}
        })

    # [NEW] 건물 유형 필터 (text 필드이므로 match 사용)
    if building_type:
        query["bool"]["filter"].append({
            "match": {"building_type": building_type}
        })

    # [NEW] 거래 유형 필터 (text 필드이므로 match 사용)
    if deal_type:
        query["bool"]["filter"].append({
            "match": {"deal_type": deal_type}
        })

    # 보증금 범위 필터
    if min_deposit is not None or max_deposit is not None:
        deposit_range: Dict[str, Any] = {"range": {"deposit": {}}}
        if min_deposit is not None:
            deposit_range["range"]["deposit"]["gte"] = min_deposit
        if max_deposit is not None:
            deposit_range["range"]["deposit"]["lte"] = max_deposit
        query["bool"]["filter"].append(deposit_range)

    # [NEW] 월세 상한 필터
    if max_rent is not None:
        rent_range: Dict[str, Any] = {"range": {"monthly_rent": {"lte": max_rent}}}
        query["bool"]["filter"].append(rent_range)

    return query


def search_with_es(
    candidate_ids: List[str],
    keyword: Optional[str] = None,
    style_tags: Optional[List[str]] = None,
    min_deposit: Optional[int] = None,
    max_deposit: Optional[int] = None,
    building_type: Optional[str] = None,
    deal_type: Optional[str] = None,
    max_rent: Optional[int] = None,
    size: int = 300
) -> Dict[str, Any]:
    """
    ES를 활용한 하이브리드 검색 (Neo4j 후보 기반)
    """
    empty_result: Dict[str, Any] = {'ids': [], 'scores': {}, 'total': 0}

    if not candidate_ids:
        logger.warning("[ES Node] No candidate IDs provided")
        return empty_result

    try:
        es = get_es_client()

        query = build_hybrid_query(
            keyword=keyword,
            candidate_ids=candidate_ids,
            style_tags=style_tags,
            min_deposit=min_deposit,
            max_deposit=max_deposit,
            building_type=building_type,
            deal_type=deal_type,
            max_rent=max_rent
        )

        response = es.search(
            index=ES_INDEX_NAME,
            query=query,
            size=size,
            _source=["land_num", "address", "search_text", "deposit", "monthly_rent", "style_tags", "building_type", "deal_type"]
        )

        ids: List[str] = []
        scores: Dict[str, float] = {}

        for hit in response['hits']['hits']:
            land_num = hit['_source'].get('land_num')
            if land_num:
                ids.append(str(land_num))
                scores[str(land_num)] = hit['_score'] or 0.0

        total = response['hits']['total']
        total_count = total['value'] if isinstance(total, dict) else total

        logger.info(f"[ES Node] Found {len(ids)} results from {len(candidate_ids)} candidates")

        return {
            'ids': ids,
            'scores': scores,
            'total': total_count
        }

    except Exception as e:
        logger.error(f"[ES Node] Search error: {e}")
        return empty_result
