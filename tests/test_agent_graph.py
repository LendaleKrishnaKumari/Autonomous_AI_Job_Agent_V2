
from agent.graph import build_agent_graph


def test_agent_graph_compiles():
    """Verify the LangGraph workflow compiles."""

    graph = build_agent_graph()

    assert graph is not None


def test_agent_graph_contains_memory_nodes():
    """Verify both memory nodes are registered."""

    graph = build_agent_graph()

    node_names = set(graph.nodes.keys())

    assert "load_memory" in node_names
    assert "save_memory" in node_names



def test_agent_graph_has_start_and_end():
    """Verify graph entry and exit connections."""

    graph = build_agent_graph()

    node_names = set(graph.nodes.keys())

    assert "__start__" in node_names

    # Check the actual graph edges for the END marker.
    graph_structure = graph.get_graph()

    assert any(
        edge.target == "__end__"
        for edge in graph_structure.edges
    )



def test_agent_graph_executes_memory_workflow(monkeypatch):
    """Verify the complete memory workflow executes."""

    saved_values = {}

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.init_db",
        lambda: None,
    )

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.get_all_memory",
        lambda: [
            {
                "memory_key": "previous_run",
                "memory_value": "Successfully completed",
            }
        ],
    )

    monkeypatch.setattr(
        "agent.nodes.memory_nodes.db_manager.set_memory",
        lambda key, value: saved_values.update({key: value}),
    )

    graph = build_agent_graph()

    initial_state = {
        "run_id": 101,
        "run_status": "completed",
        "memory_summary": "LangGraph execution test",
        "dry_run": True,
        "errors": [],
    }

    result = graph.invoke(initial_state)

    # Verify memory was loaded.
    assert result["memory"]["previous_run"] == "Successfully completed"

    # Verify memory was saved.
    assert saved_values["memory_summary"] == "LangGraph execution test"
    assert "last_run_information" in saved_values

    # Verify workflow information.
    assert result["run_id"] == 101
