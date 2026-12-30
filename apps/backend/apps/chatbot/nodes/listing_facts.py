"""Normalize the two listing feeds once for both candidate selection and final checks."""

import json
import re
from decimal import Decimal

from django.db import close_old_connections, connection

DIRECTIONS = dict(
    zip(
        ("N", "NE", "E", "SE", "S", "SW", "W", "NW"),
        ("북", "북동", "동", "남동", "남", "남서", "서", "북서"),
        strict=True,
    )
)


def direction(raw):
    value = str(raw or "").split("/")[-1].strip().upper().removesuffix("향")
    return DIRECTIONS.get(value, value) + "향" if value not in ("", "-") else ""


def area(info):
    raw = str(info.get("전용/공급면적", ""))
    metric = re.match(r"\s*([\d.]+)\s*(?:m2|m²|㎡)", raw)
    if not metric:
        return None
    size = Decimal(metric[1])
    return float(size) if size > 0 else None


def floor_labels(info):
    floor, _, total = str(info.get("해당층/전체층", "")).partition("/")
    floor = floor.strip()
    if floor in ("", "-", "미상"):
        return set()
    labels = {floor}
    if floor.startswith(("반지", "지하", "B", "-")):
        labels.add("반지하")
    elif floor == total.strip() and re.fullmatch(r"\d+층", floor):
        labels.add("탑층")
    if floor in ("1층", "2층", "3층"):
        labels.add("저층")
    return labels


def amenities(info, extras):
    fields = [
        info.get(k) or "" for k in ("생활시설", "냉방시설", "기타시설", "보안시설")
    ]
    return [
        s.strip()
        for s in re.split(r"[,|/]", ",".join(map(str, [*fields, *(extras or [])])))
        if s.strip()
        and s.strip() != "-"
        and not any(w in s for w in ("없음", "불가", "미설치"))
    ]


def matches(info, extras, filters):
    if isinstance(info, str):
        info = json.loads(info)
    info = info or {}
    if filters.get("direction") and direction(info.get("주실기준/방향")) != direction(
        filters["direction"]
    ):
        return False
    if filters.get("max_size") is not None:
        size = area(info)
        if size is None or round(size * 0.3025, 2) > filters["max_size"]:
            return False
    excluded = filters.get("excluded_floors")
    if excluded:
        labels = floor_labels(info)
        if not labels or labels.intersection(excluded):
            return False
        if (
            "1층" in excluded
            and "저층" in labels
            and "저층" == str(info.get("해당층/전체층")).split("/")[0]
        ):
            return False
        if "탑층" in excluded and (
            "고층" in labels or "/" not in info["해당층/전체층"]
        ):
            return False
    options = filters.get("options") or []
    if options:
        values = amenities(info, extras)
        if not all(any(opt in v for v in values) for opt in options):
            return False
    return True


def restrict(filters, area_name, scope):
    """Check fields absent from ES before either top-k cutoff."""
    if not any(
        filters.get(k) for k in ("direction", "excluded_floors", "options", "max_size")
    ):
        return None
    clauses, args = [], []
    if scope:
        clauses.append("land_num = ANY(%s::text[])")
        args.append(scope)
    if area_name:
        clauses.append("string_to_array(address,' ') @> %s::text[]")
        args.append(area_name.split())
    if filters.get("deal_type"):
        clauses.append("deal_type = %s")
        args.append(filters["deal_type"])
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT land_num,listing_info,additional_options FROM land WHERE "
                + (" AND ".join(clauses) or "TRUE"),
                args,
            )
            return [
                str(num)
                for num, info, extras in cursor
                if matches(info, extras, filters)
            ]
    finally:
        close_old_connections()
