
import logging

from langgraph.graph import StateGraph, START, END

from agent.state import AgentState

from agent.nodes.memory_nodes import load_memory, save_memory
from agent.nodes.profile_nodes import load_profile_node
from agent.nodes.scraper_nodes import scrape_jobs_node
from agent.nodes.pre_filter_nodes import pre_filter_jobs_node
from agent.nodes.scoring_nodes import score_jobs_node
from agent.nodes.filter_nodes import filter_jobs_node
from agent.nodes.application_nodes import apply_jobs_node
from agent.nodes.email_nodes import draft_application_emails_node
from agent.nodes.hr_drip_nodes import hr_drip_node
from agent.nodes.report_nodes import report_node

logger = logging.getLogger(__name__)


def route_after_pre_filter(state: AgentState) -> str:
    """Skip scoring and application preparation when no jobs remain."""
    if state.get("pre_filtered_jobs"):
        return "continue"
    return "skip_to_hr_drip"


def build_agent_graph():
    workflow = StateGraph(AgentState)

    # Register all eleven workflow nodes.
    workflow.add_node("load_memory", load_memory)
    workflow.add_node("load_profile", load_profile_node)
    workflow.add_node("scrape", scrape_jobs_node)
    workflow.add_node("pre_filter", pre_filter_jobs_node)
    workflow.add_node("score", score_jobs_node)
    workflow.add_node("filter", filter_jobs_node)
    workflow.add_node("apply", apply_jobs_node)
    workflow.add_node("email", draft_application_emails_node)
    workflow.add_node("hr_drip", hr_drip_node)
    workflow.add_node("save_memory", save_memory)
    workflow.add_node("report", report_node)

    # Connect the workflow.
    workflow.add_edge(START, "load_memory")
    workflow.add_edge("load_memory", "load_profile")
    workflow.add_edge("load_profile", "scrape")
    workflow.add_edge("scrape", "pre_filter")
    workflow.add_conditional_edges(
        "pre_filter",
        route_after_pre_filter,
        {
            "continue": "score",
            "skip_to_hr_drip": "hr_drip",
        },
    )
    workflow.add_edge("score", "filter")
    workflow.add_edge("filter", "apply")
    workflow.add_edge("apply", "email")
    workflow.add_edge("email", "hr_drip")
    workflow.add_edge("hr_drip", "save_memory")
    workflow.add_edge("save_memory", "report")
    workflow.add_edge("report", END)

    compiled_graph = workflow.compile()

    logger.info("Eleven-node LangGraph workflow compiled successfully")

    return compiled_graph


agent_graph = build_agent_graph()
