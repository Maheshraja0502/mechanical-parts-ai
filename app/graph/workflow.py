# Compiled LangGraph pipeline

from langgraph.graph import END, START, StateGraph
from graph.nodes import extract_invoice_node, match_line_items_node
from graph.state import InvoiceWorkflowState


def build_specmatch_graph():
    builder = StateGraph(InvoiceWorkflowState)

    builder.add_node("extract_invoice", extract_invoice_node)
    builder.add_node("match_line_items", match_line_items_node)

    builder.add_edge(START, "extract_invoice")
    builder.add_edge("extract_invoice", "match_line_items")
    builder.add_edge("match_line_items", END)

    return builder.compile()


specmatch_graph = build_specmatch_graph()