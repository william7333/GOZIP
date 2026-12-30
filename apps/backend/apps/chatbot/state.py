from typing import TypedDict


class RAGState(TypedDict, total=False):
    question: str
    session_id: str
    previous_filters: dict | None
    cached_property_ids: list[str]
    accumulated_results: dict[str, dict]  # 직전 답변의 매물 번호와 근거
    collected_conditions: dict

    analysis: dict
    intent: str
    references: list[int]
    reference_ids: list[str]
    reference_ranks: list[int]
    similar_id: str
    reset_session: bool
    hard_filters: dict
    soft_filters: list[str]
    unmapped_styles: list[str]
    search_strategy: str
    ranking_priority: str
    explicit_order: bool

    graph_results: list[dict]
    graph_summary: str
    sql_results: list[dict]
    search_steps: list[str]
    requested_facilities: list[str]
    style_filter_removed: bool

    pending_question: str | None
    missing_conditions: list[str]
    conversation_complete: bool
    answer: str
    error_type: str
