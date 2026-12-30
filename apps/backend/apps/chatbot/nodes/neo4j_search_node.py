import re

from neo4j.exceptions import DriverError, Neo4jError

from apps.chatbot.state import RAGState
from apps.listings.neo4j_client import Neo4jClient, Neo4jConnectionError

GRAPH_ERRORS = (Neo4jConnectionError, DriverError, Neo4jError)


def _query(query, params):
    with Neo4jClient.get_driver().session() as session:
        return session.run(query, params).data()


def enrich_properties_with_stations(property_ids: list[str]) -> list[dict]:
    """
    주어진 매물 ID들에 대해 가장 가까운 지하철역 정보를 Neo4j에서 조회하여 보강합니다.
    Elasticsearch 검색 결과 등에 역 정보가 없을 때 사용합니다.
    """
    if not property_ids:
        return []

    query = """
    UNWIND $ids as prop_id
    MATCH (p:Property {id: prop_id})
    OPTIONAL MATCH (p)-[r:NEAR_SUBWAY]->(s:SubwayStation)
    WITH p, s, r ORDER BY r.distance
    WITH p, head(collect(s)) as closest_sub, head(collect(r)) as closest_r
    RETURN p.id as id,
           CASE WHEN closest_sub IS NOT NULL 
                THEN [{name: closest_sub.name, dist: toInteger(closest_r.distance), time: toInteger(closest_r.walking_time)}]
                ELSE [] 
           END as poi_details
    """

    try:
        results = _query(query, params={"ids": property_ids})
        print(
            f"[Neo4j Enrichment] ✅ Enriched {len(results)} properties with station info"
        )
        return results
    except GRAPH_ERRORS as e:
        print(f"[Neo4j Enrichment] ❌ Error: {e}")
        return []


def generate_search_steps(location: str, facilities: list[str]) -> list[str]:
    """검색 의도에 따른 사용자 친화적 진행 메시지 생성"""
    steps = []

    # 1. 위치 검색 메시지
    if location:
        steps.append(f"{location} 근처 매물 찾는 중...")

    # 2. 시설별 검색 메시지
    facility_msg_map = {
        "safety": "안전한 방(CCTV/치안) 찾는 중...",
        "convenience": "가까운 편의점 찾는 중...",
        "hospital": "가까운 병원 확인하는 중...",
        "general_hospital": "종합병원 접근성 확인 중...",
        "pharmacy": "근처 약국 찾는 중...",
        "park": "산책하기 좋은 공원 찾는 중...",
        "university": "대학교 통학 거리 계산 중...",
        "subway": "역세권 매물 스캔 중...",
    }

    for fac in facilities:
        if fac in facility_msg_map:
            steps.append(facility_msg_map[fac])
        elif fac == "subway" and not location:  # location이 없는데 subway만 있으면
            steps.append("역세권 매물 스캔 중...")

    return steps


# Only constants from this table become Cypher identifiers.
RELATIONS = {
    "subway": "NEAR_SUBWAY",
    "park": "NEAR_PARK",
    "university": "NEAR_COLLEGE",
    "safety": "NEAR_CCTV|NEAR_BELL|NEAR_POLICE|NEAR_FIRE",
    "convenience": "NEAR_CONVENIENCE",
    "hospital": "NEAR_HOSPITAL|NEAR_GENERAL_HOSPITAL",
    "general_hospital": "NEAR_GENERAL_HOSPITAL",
    "pharmacy": "NEAR_PHARMACY",
}
LABELS = {
    "subway": "지하철역",
    "park": "공원",
    "safety": "안전시설",
    "convenience": "편의점",
    "hospital": "병원",
    "general_hospital": "종합병원",
    "pharmacy": "약국",
    "university": "대학교",
}
UNITS = re.compile(r"(\d+(?:\.\d+)?)\s*(킬로미터|km|미터|m(?![²2])|분)", re.IGNORECASE)
TARGET = re.compile(
    r"대학교|대학|공원|역|편의점|종합병원|병원|약국|지하철|치안|안전시설"
)
ALIASES = {
    "역": "subway",
    "지하철": "subway",
    "대학": "university",
    "치안": "safety",
    **{label: key for key, label in LABELS.items()},
}


def region(location):
    return bool(
        location
        and location.endswith(("구", "동", "시", "가"))
        and not location.endswith("입구")
    )


def administrative_area(filters):
    location = filters.get("location") or ""
    if region(location):
        return location
    return filters.get("district") or ""


def anchor_type(location):
    if not location or region(location):
        return None
    if location.endswith("공원"):
        return "park"
    if location.endswith(("대학", "대학교", "대")) and location not in (
        "홍대",
        "건대",
        "이대",
        "교대",
        "숙대",
    ):
        return "university"
    return "subway"


def set_limits(filters, question):
    """Keep metres and estimated walking minutes separate for each facility."""
    location = filters.get("location") or ""
    anchor = anchor_type(location)
    if anchor:
        district = re.search(r"(?:^|\s)([가-힣]{1,4}구)(?:\s|에서)", question)
        if district and not district[1].endswith("입구"):
            filters["district"] = district[1]
    facilities = list(filters.get("facilities") or [])
    limits = dict(filters.get("limits") or {})
    last = 0
    for match in UNITS.finditer(question):
        prefix = question[last : match.start()]
        last = match.end()
        targets = TARGET.findall(prefix)
        if not targets and not anchor and not facilities:
            targets = TARGET.findall(question[last : last + 12])
        kind = (
            ALIASES[targets[-1]]
            if targets
            else anchor or next(iter(facilities), "subway")
        )
        number, unit = match.groups()
        key = "time" if unit == "분" else "dist"
        value = float(number) * (1000 if unit.lower() in ("km", "킬로미터") else 1)
        limits.setdefault(kind, {})[key] = round(value, 3)
    if filters.get("max_distance") and not limits:
        limits[anchor or "subway"] = {"time": filters["max_distance"]}
    filters["limits"] = limits
    filters["facilities"] = list(dict.fromkeys([*facilities, *limits]))


def requirements(filters):
    location = filters.get("location") or ""
    anchor = anchor_type(location)
    kinds = ([anchor] if anchor else []) + (filters.get("facilities") or [])
    limits = filters.get("limits") or {}
    return {
        k: limits.get(k) or {"dist": {"subway": 800, "park": 500}.get(k)}
        for k in dict.fromkeys(kinds)
    }


def matches(details, required):
    return all(
        k in details
        and all(
            v is None or (details[k].get(key) is not None and details[k][key] <= v)
            for key, v in bound.items()
        )
        for k, bound in required.items()
    )


def nearby(filters):
    """Intersect nearest facilities before any rank cut. Preserve requested anchor identity."""
    location = filters.get("location") or ""
    required = requirements(filters)
    anchor = anchor_type(location)
    if not required or not required.keys() <= RELATIONS.keys():
        return []
    params = {}
    clauses = []
    area = administrative_area(filters)
    if area:
        from django.db import close_old_connections, connection

        close_old_connections()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT land_num FROM land WHERE string_to_array(address, ' ') @> %s::text[]",
                [area.split()],
            )
            params["ids"] = [str(row[0]) for row in cursor]
        close_old_connections()
        clauses.append("UNWIND $ids AS num MATCH (p:Property {id:num})")
    columns = ["p"]
    for i, (kind, bound) in enumerate(required.items()):
        clauses.append(f"MATCH (p:Property)-[r:{RELATIONS[kind]}]->(f)")
        where = ["r.distance IS NOT NULL"]
        if kind == anchor:
            name = location.split()[-1].split("(")[0]
            if kind == "subway":
                name = {
                    "홍대": "홍대입구",
                    "홍대역": "홍대입구",
                    "건대": "건대입구",
                    "숙대": "숙대입구",
                }.get(name, name).removesuffix("역")
                params["names"] = [name, name + "역"]
            elif kind == "university":
                params["names"] = [name, re.sub(r"(?:대학교|대학|대)$", "대학교", name)]
            else:
                params["names"] = [name]
            where.append("trim(split(f.name,'(')[0]) IN $names")
        for key, field in (("dist", "distance"), ("time", "walking_time")):
            if bound.get(key) is not None:
                params[f"{key}{i}"] = bound[key]
                where.append(f"r.{field} <= ${key}{i}")
        clauses.append("WHERE " + " AND ".join(where))
        keep = ", ".join(columns)
        clauses.append(f"WITH {keep},r,f ORDER BY r.distance,f.name")
        clauses.append(
            f"WITH {keep}, head(collect({{name:f.name,dist:r.distance,time:r.walking_time}})) AS d{i}"
        )
        columns.append(f"d{i}")
    clauses.append("RETURN p.id AS id, [" + ",".join(columns[1:]) + "] AS details")
    rows = _query("\n".join(clauses), params)
    results = []
    for row in rows:
        details = dict(zip(required, row["details"], strict=True))
        if matches(details, required):
            results.append({"id": str(row["id"]), "nearby": details})

    def cost(row):
        return sum(
            d["dist"] / (required[k].get("dist") or 1000)
            for k, d in row["nearby"].items()
        )

    return sorted(results, key=lambda r: (cost(r), r["id"]))


def search(state: RAGState) -> dict:
    filters = state["hard_filters"]
    facilities = filters.get("facilities") or []
    try:
        results = nearby(filters)
    except GRAPH_ERRORS:
        return {
            "error_type": "search_unavailable",
            "graph_results": [],
            "graph_summary": "공간 조회 실패",
        }
    return {
        "graph_results": results,
        "graph_summary": "거리 조건 적용",
        "search_steps": generate_search_steps(filters.get("location"), facilities),
        "requested_facilities": facilities,
    }
