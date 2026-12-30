"""Route each message through extraction, state update, validation and retrieval."""

from langgraph.graph import END, StateGraph

from .nodes import (
    dialogue,
    es_search_node,
    generate_node,
    neo4j_search_node,
    preference_evidence,
    query_analyzer_node,
    sql_search_node,
)
from .state import RAGState


def route(state):
    if state.get("error_type"):
        return END
    if state.get("pending_question"):
        return "preview" if state.get("missing_conditions") == ["deal_type"] else END
    if state.get("reference_ids"):
        return "references"
    return (
        "spatial"
        if neo4j_search_node.requirements(state["hard_filters"])
        else "retrieve"
    )


def references(state):
    snapshot = state.get("accumulated_results") or {}
    return {
        "graph_results": [
            snapshot.get(key, {"id": key}) for key in state["reference_ids"]
        ]
    }


def preview(state):
    if neo4j_search_node.requirements(state["hard_filters"]):
        state = {**state, **neo4j_search_node.search(state)}
        if state.get("error_type"):
            return {"graph_results": []}
    state = {**state, **es_search_node.search(state)}
    if preference_evidence.preferences(state) and state.get("graph_results"):
        state.update(sql_search_node.search(state))
        state.update(preference_evidence.verify(state))
    return {"graph_results": state.get("graph_results", [])[:20]}


def create_rag_graph():
    graph = StateGraph(RAGState)
    for name, node in (
        ("extract", query_analyzer_node.analyze),
        ("update", dialogue.update),
        ("validate", dialogue.validate),
        ("preview", preview),
        ("references", references),
        ("spatial", neo4j_search_node.search),
        ("retrieve", es_search_node.search),
        ("verify", sql_search_node.search),
        ("evidence", preference_evidence.verify),
        ("plan", dialogue.plan),
        ("respond", generate_node.generate),
    ):
        graph.add_node(name, node)
    graph.set_entry_point("extract")
    graph.add_edge("extract", "update")
    graph.add_edge("update", "validate")
    graph.add_conditional_edges("validate", route)
    graph.add_edge("preview", END)
    graph.add_conditional_edges(
        "spatial", lambda state: "plan" if state.get("error_type") else "retrieve"
    )
    graph.add_edge("references", "verify")
    graph.add_edge("retrieve", "verify")
    graph.add_edge("verify", "evidence")
    graph.add_edge("evidence", "plan")
    graph.add_conditional_edges(
        "plan", lambda state: "respond" if state.get("sql_results") else END
    )
    graph.add_edge("respond", END)
    return graph.compile()
