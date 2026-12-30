"""공통 필수 조건으로 검색한 키워드·벡터 후보를 매물번호별 RRF로 합친다."""

import logging

from apps.chatbot.embedding_service import embed_text
from apps.search.es_client import ES_INDEX_NAME

from .preference_evidence import terms

logger = logging.getLogger(__name__)

WINDOW = 50
RANK_CONSTANT = 60
GEO_WEIGHT = 2.0
FIELDS = [
    "land_num",
    "style_tags",
    "address",
    "search_text",
    "deposit",
    "monthly_rent",
    "building_type",
    "deal_type",
]


def reciprocal_rank_fusion(
    *rankings, constant=RANK_CONSTANT, weights=None, limit=WINDOW
):
    """각 목록에서 최초 순위만 반영한다. 동점은 먼저 등장한 매물이 앞선다."""
    scores = {}
    documents = {}
    if weights is None:
        weights = [1.0] * len(rankings)
    for ranking, weight in zip(rankings, weights, strict=True):
        seen = set()
        for hit in ranking:
            key = str(hit["_source"]["land_num"])
            if key in seen:
                continue
            seen.add(key)
            documents.setdefault(key, hit["_source"])
            scores[key] = scores.get(key, 0.0) + weight / (constant + len(seen))

    ordered = sorted(scores, key=scores.get, reverse=True)
    return [
        {**documents[key], "id": key, "total_score": scores[key], "source": "rrf"}
        for key in ordered[:limit]
    ]


def _vector_hits(es, hard_query, preferences):
    if not preferences:
        return []
    eligible = {"bool": {"filter": [hard_query, {"exists": {"field": "embedding"}}]}}
    try:
        if not es.count(index=ES_INDEX_NAME, query=eligible, terminate_after=1)[
            "count"
        ]:
            return []
        vector = embed_text(" ".join(preferences))
        response = es.search(
            index=ES_INDEX_NAME,
            size=WINDOW,
            _source=FIELDS,
            knn={
                "field": "embedding",
                "query_vector": vector,
                "filter": eligible,
                "k": WINDOW,
                "num_candidates": WINDOW * 3,
            },
        )
        return response["hits"]["hits"]
    except Exception as exc:  # noqa: BLE001 - 벡터 처리 오류가 있어도 키워드 추천은 유지한다.
        logger.warning("벡터 검색 실패, 키워드 순위 유지 (%s)", type(exc).__name__)
        return []


def keyword_candidates(es, hard_query, tags, phrases, order=None):
    """스타일 조건은 키워드 검색에만 적용하고 벡터 후보의 범위는 제한하지 않는다."""
    styles = [
        {"match": {"search_text": {"query": word, "boost": 1.5}}} for word in phrases
    ]
    if tags:
        styles.append(
            {
                "bool": {
                    "should": [{"term": {"style_tags": t}} for t in tags],
                    "minimum_should_match": 1,
                }
            }
        )

    def keyword_hits(query):
        response = es.search(
            index=ES_INDEX_NAME,
            query=query,
            size=WINDOW,
            _source=FIELDS,
            sort=order or [{"_score": "desc"}, {"land_num": "asc"}],
        )
        return response["hits"]["hits"]

    query = {"bool": {"must": [hard_query, *styles]}} if styles else hard_query
    return keyword_hits(query)


def geographic_hits(es, hard_query, ordered):
    """Read in distance order, stopping only after 50 eligible documents."""
    hits = []
    for start in range(0, len(ordered), 256):
        ids = [item["id"] for item in ordered[start : start + 256]]
        query = {"bool": {"filter": [hard_query, {"terms": {"land_num": ids}}]}}
        response = es.search(
            index=ES_INDEX_NAME, query=query, size=len(ids), _source=FIELDS
        )
        found = {
            str(hit["_source"]["land_num"]): hit for hit in response["hits"]["hits"]
        }
        hits.extend(found[num] for num in ids if num in found)
        if len(hits) >= WINDOW:
            break
    return hits[:WINDOW]


def description_hits(es, hard_query, styles):
    """BM25 on the original Korean text, independently of generated metadata."""
    clauses = []
    for style in styles:
        aliases = [{"match_phrase": {"description": term}} for term in terms(style)]
        clauses.append({"dis_max": {"queries": aliases}})
    return es.search(
        index=ES_INDEX_NAME,
        size=WINDOW,
        _source=FIELDS,
        query={
            "bool": {
                "filter": [hard_query],
                "should": clauses,
                "minimum_should_match": 1,
            }
        },
        sort=[{"_score": "desc"}, {"land_num": "asc"}],
    )["hits"]["hits"]


def search(es, hard_query, tags, phrases, spatial=None, order=None, priority="style"):
    preferences = list(dict.fromkeys([*tags, *phrases]))
    geo = geographic_hits(es, hard_query, spatial) if spatial else []
    prices = (
        keyword_candidates(es, hard_query, [], [], order)
        if priority == "price" and order
        else []
    )
    keywords = descriptions = vectors = []
    if preferences:
        keywords = keyword_candidates(es, hard_query, tags, phrases)
        descriptions = description_hits(es, hard_query, preferences)
        vectors = _vector_hits(es, hard_query, preferences)
    relaxed = bool(preferences and not (keywords or descriptions or vectors))
    if (preferences and not relaxed) or spatial:
        # Keep the union until PostgreSQL has verified the original description.
        weights = (1, 1.5, 1, GEO_WEIGHT if priority == "distance" else 1, 2)
        results = reciprocal_rank_fusion(
            keywords, descriptions, vectors, geo, prices, weights=weights, limit=None
        )
        if spatial:
            nearby = {str(item["id"]): item["nearby"] for item in spatial}
            for item in results:
                item["nearby"] = nearby[item["id"]]
        return results, relaxed
    keywords = prices or keyword_candidates(es, hard_query, [], [], order)
    source = "es_keyword_fallback" if relaxed else "es_keyword"
    return [
        {
            **hit["_source"],
            "id": str(hit["_source"]["land_num"]),
            "total_score": hit["_score"] or 0,
            "source": source,
        }
        for hit in keywords
    ], relaxed


def similar(es, query, source_id, spatial):
    base = es.search(
        index=ES_INDEX_NAME,
        query={"term": {"land_num": source_id}},
        size=1,
        _source=["embedding"],
    )["hits"]["hits"]
    if not base or not base[0]["_source"].get("embedding"):
        return None
    hits = es.search(
        index=ES_INDEX_NAME,
        size=WINDOW,
        _source=FIELDS,
        knn={
            "field": "embedding",
            "query_vector": base[0]["_source"]["embedding"],
            "filter": {
                "bool": {
                    "filter": [query],
                    "must_not": [{"term": {"land_num": source_id}}],
                }
            },
            "k": WINDOW,
            "num_candidates": WINDOW * 3,
        },
    )["hits"]["hits"]
    nearby = {str(r["id"]): r["nearby"] for r in spatial}
    return [
        {
            **hit["_source"],
            "id": str(hit["_source"]["land_num"]),
            "nearby": nearby.get(str(hit["_source"]["land_num"]), {}),
            "source": "similar",
            "total_score": hit["_score"],
        }
        for hit in hits
    ]
