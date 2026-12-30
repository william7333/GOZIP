import json
import re

from django.db import close_old_connections, connection

from . import listing_facts
from .neo4j_search_node import requirements

_PRICE_ORDER = re.compile(
    r"(?:(?:가격|월세|보증금|매매가|전세가)(?:이|가)?)?"
    r"(?:(?:가장|제일)(?:저렴한?|싼|비싼|저가|고가|낮은가격|높은가격)"
    r"|(?:저렴한?|싼|저가|낮은가격|비싼|고가|높은가격)(?:순|것부터|곳부터|매물부터)"
    r"|최저가|최고가)"
    r"|(?:가격|월세|보증금|매매가|전세가)(?:이|가)?(?:낮은순|높은순|오름차순|내림차순|순)"
)


def is_sort_followup(question):
    """새 검색 조건 없이 직전 결과의 가격 정렬만 요청했는지 확인한다."""
    text = re.sub(r"[\s,.!?]", "", question)
    match = _PRICE_ORDER.search(text)
    if not match:
        return False
    prefix = text[: match.start()]
    suffix = text[match.end() :]
    return prefix in (
        "",
        "같은조건에서",
        "같은조건으로",
        "그중",
        "그중에서",
        "이중에서",
        "그대로",
    ) and bool(
        re.fullmatch(
            r"(?:순)?(?:으로)?(?:매물|집|것)?(?:을|부터)?"
            r"(?:정렬해줘|보여줘|추천해줘|알려줘|찾아줘|보여주세요)?",
            suffix,
        )
    )


def order_results(rows, land_nums, question, *, prefer_price=False):
    """SQL 반환 순서에 관계없이 후보 순위를 복원하고 명시적인 가격 정렬만 적용한다."""
    ranks = {str(num): rank for rank, num in enumerate(land_nums)}
    rows.sort(key=lambda row: ranks[str(row["land_num"])])
    match = _PRICE_ORDER.search(re.sub(r"\s", "", question))
    if not match and not prefer_price:
        return False

    order = match.group() if match else ""
    descending = any(
        word in order for word in ("비싼", "높은", "고가", "내림차", "최고가")
    )
    by_deposit = "보증금" in order

    def price(row):
        if row["deal_type"] in ("월세", "단기임대") and not by_deposit:
            return row["monthly_rent"], (row["sale_price"] or row["deposit"])
        return (row["sale_price"] or row["deposit"]), row["monthly_rent"]

    rows.sort(key=price, reverse=descending)
    return True


def eligible(row, filters, details, required):
    from .neo4j_search_node import administrative_area, matches

    location = administrative_area(filters)
    address = (row.get("address") or "").split()
    if location and not set(location.split()).issubset(address):
        return False
    if any(area in address for area in filters.get("excluded_locations") or []):
        return False
    for field in ("deal_type", "building_type"):
        if filters.get(field) and filters[field] != row.get(field):
            return False
    for key, column in (
        ("min_rent", "monthly_rent"),
        ("max_rent", "monthly_rent"),
        ("max_deposit", "deposit"),
        ("min_deposit", "deposit"),
    ):
        bound = filters.get(key)
        if bound is None:
            continue
        value = row.get(
            "sale_price"
            if column == "deposit" and row["deal_type"] == "매매"
            else column
        )
        if value is None or (column == "monthly_rent" and value <= 0):
            return False
        if value < bound if key.startswith("min") else value > bound:
            return False
    return matches(details, required) and listing_facts.matches(
        row["listing_info"], row["additional_options"], filters
    )


def search(state):
    items = {str(r["id"]): r for r in state.get("graph_results", [])}
    if not items or state.get("error_type"):
        return {"sql_results": [], "graph_results": []}
    try:
        query = """
            SELECT 
                l.land_id,
                l.land_num,
                l.building_type,
                l.address,
                l.deal_type,
                l.deposit,
                l.monthly_rent,
                l.jeonse_price,
                l.sale_price,
                l.url,
                l.trade_info,
                l.listing_info,
                l.additional_options,
                l.description,
                l.like_count,
                l.view_count,
                'm' as distance_unit,
                COALESCE(array_agg(li.img_url) FILTER (WHERE li.img_url IS NOT NULL), ARRAY[]::varchar[]) as images
            FROM land l
            LEFT JOIN land_image li ON l.land_id = li.land_id
            WHERE l.land_num = ANY(%s::text[])
            GROUP BY l.land_id, l.land_num, l.building_type, l.address, l.deal_type,
                     l.deposit, l.monthly_rent, l.jeonse_price, l.sale_price, l.url,
                     l.trade_info, l.listing_info, l.additional_options, l.description,
                     l.like_count, l.view_count
        """

        with connection.cursor() as cur:
            cur.execute(query, (list(items),))
            columns = [col[0] for col in cur.description]
            rows = [dict(zip(columns, row, strict=True)) for row in cur.fetchall()]
    finally:
        close_old_connections()
    filters = state["hard_filters"]
    required = requirements(filters)
    for row in rows:
        for key in ("listing_info", "trade_info"):
            if isinstance(row[key], str):
                row[key] = json.loads(row[key])
            row[key] = row[key] or {}
    rows = [
        r
        for r in rows
        if eligible(r, filters, items[str(r["land_num"])].get("nearby", {}), required)
    ]
    if state.get("reference_ids") and len(rows) != len(state["reference_ids"]):
        return {
            "error_type": "stale_reference",
            "answer": "해당 매물 정보를 다시 확인할 수 없어요. 목록을 새로 검색해 주세요.",
            "graph_results": [],
            "sql_results": [],
        }
    question = (
        state["question"]
        if state["intent"] not in ("compare", "detail", "similar")
        else ""
    )
    priority = state.get("ranking_priority")
    explicit = order_results(
        rows,
        items,
        question,
        prefer_price=bool(
            priority == "price" and question and not state.get("reference_ids")
        ),
    )
    if (
        priority == "distance"
        and not explicit
        and not state.get("reference_ids")
        and not state.get("similar_id")
        and required
    ):
        rows.sort(
            key=lambda row: sum(
                p["dist"] for p in items[str(row["land_num"])]["nearby"].values()
            )
        )
        explicit = True
    if state["intent"] == "sort" and re.search("거리|가까", state["question"]):
        rows.sort(
            key=lambda row: min(
                (p["dist"] for p in items[str(row["land_num"])].get("poi_details", [])),
                default=float("inf"),
            )
        )
    return {
        "explicit_order": explicit,
        "sql_results": rows,
        "graph_results": [items[str(r["land_num"])] for r in rows],
    }
