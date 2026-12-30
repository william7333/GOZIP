from langgraph.graph import END, StateGraph

from .nodes import (
    es_search_node,
    generate_node,
    neo4j_search_node,
    query_analyzer_node,
    sql_search_node,
)
from .state import RAGState


def create_rag_graph():
    workflow = StateGraph(RAGState)
    workflow.add_node("query_analyzer", query_analyzer_node.analyze)
    workflow.add_node("interrupt_response", interrupt_response_node)
    workflow.add_node("neo4j_search", neo4j_search_node.search)
    workflow.add_node("es_search", es_search_node.search)
    workflow.add_node("sql_search", sql_search_node.search)
    workflow.add_node("generate", generate_node.generate)
    workflow.set_entry_point("query_analyzer")

    def route(state):
        if state.get("error_type") or not state.get("conversation_complete"):
            return "interrupt_response"
        return (
            "neo4j_search"
            if state["search_strategy"] in ("geo", "geo_hybrid")
            else "es_search"
        )

    workflow.add_conditional_edges(
        "query_analyzer", route, ["interrupt_response", "neo4j_search", "es_search"]
    )
    workflow.add_edge("interrupt_response", END)
    workflow.add_edge("neo4j_search", "es_search")
    workflow.add_edge("es_search", "sql_search")
    workflow.add_edge("sql_search", "generate")
    workflow.add_edge("generate", END)
    return workflow.compile()


def interrupt_response_node(state: RAGState) -> RAGState:
    """
    멀티턴 인터럽트 응답 노드

    조건이 미완성일 때 호출되어, pending_question을 answer로 설정하고 종료.
    프론트엔드에서 이를 받아 사용자에게 추가 질문을 표시.

    위치가 있으면 동일한 검색 경로로 미리보기를 제공한다.
    """
    # ★★★ 에러 타입이 있으면 이미 answer가 설정되어 있으므로 그대로 반환 ★★★
    error_type = state.get("error_type")
    if error_type:
        print(f"\n{'=' * 60}")
        print(f"[Interrupt] 🚫 에러 응답: {error_type}")
        print(f"[Interrupt] 💬 메시지: {state.get('answer', '')[:100]}...")
        print(f"{'=' * 60}\n")
        return state

    pending_question = state.get("pending_question", "")
    missing = state.get("missing_conditions", [])
    collected = state.get("collected_conditions", {})
    hard_filters = state.get("hard_filters", {})

    print(f"\n{'=' * 60}")
    print("[Interrupt] ❓ 조건 수집 인터럽트")
    print(f"[Interrupt] 📦 수집된 조건: {collected}")
    print(f"[Interrupt] ❌ 누락 조건: {missing}")
    print(f"{'=' * 60}\n")

    # 후속 질문을 answer로 설정
    state["answer"] = pending_question

    # The preview must use the same spatial and price filters as a completed search.
    state["graph_results"] = []
    if collected.get("location"):
        preview = dict(state, hard_filters=dict(hard_filters))
        query_analyzer_node._sync_collected_to_filters(preview, collected)
        if preview["search_strategy"] in ("geo", "geo_hybrid"):
            preview.update(neo4j_search_node.search(preview))
        state["graph_results"] = es_search_node.search(preview)["graph_results"][:20]
    state["sql_results"] = []

    return state
