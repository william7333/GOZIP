"""Shared listing categories for PostgreSQL and Elasticsearch."""

FILE_TYPE_MAPPING = {
    f"{prefix}_통합_{category}.json": category
    for prefix in ("00", "01")
    for category in ("빌라주택", "아파트", "오피스텔", "원투룸")
}


def resolve_building_type(item, file_category=None):
    """Peterpan splits by category. Zigbang mixes categories in each deal file."""
    if file_category:
        return file_category
    kind = (item.get("매물_정보") or {}).get("건물형태")
    return {"원룸": "원투룸", "오피스텔": "오피스텔"}.get(kind, "기타")
