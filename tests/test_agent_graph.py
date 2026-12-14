from agent.graph import build_agent_graph


def test_agent_graph_compiles():
    graph = build_agent_graph()
    assert graph is not None


def test_agent_graph_contains_memory_nodes():
    graph = build_agent_graph()
    node_names = set(graph.nodes.keys())

    assert "load_memory" in node_names
    assert "save_memory" in node_names


def test_agent_graph_has_start_and_end():
    graph = build_agent_graph()
    graph_structure = graph.get_graph()

    assert any(edge.source == "__start__" for edge in graph_structure.edges)
    assert any(edge.target == "__end__" for edge in graph_structure.edges)


def test_agent_graph_executes_memory_workflow_safely(monkeypatch):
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

    import agent.graph as graph_module

    monkeypatch.setattr(graph_module, "load_profile_node", lambda state: {})
    monkeypatch.setattr(graph_module, "scrape_jobs_node", lambda state: {})
    monkeypatch.setattr(
        graph_module,
        "pre_filter_jobs_node",
        lambda state: {"pre_filtered_jobs": []},
    )

    def unexpected_node(state):
        raise AssertionError("A job-processing node ran despite an empty pre-filter result.")

    monkeypatch.setattr(graph_module, "score_jobs_node", unexpected_node)
    monkeypatch.setattr(graph_module, "filter_jobs_node", unexpected_node)
    monkeypatch.setattr(graph_module, "apply_jobs_node", unexpected_node)
    monkeypatch.setattr(graph_module, "draft_application_emails_node", unexpected_node)

    monkeypatch.setattr(graph_module, "hr_drip_node", lambda state: {})
    monkeypatch.setattr(graph_module, "report_node", lambda state: {})

    graph = build_agent_graph()

    initial_state = {
        "run_id": 101,
        "run_status": "completed",
        "memory_summary": "LangGraph execution test",
        "dry_run": True,
        "errors": [],
    }

    result = graph.invoke(initial_state)

    assert result["memory"]["previous_run"] == "Successfully completed"
    assert saved_values["memory_summary"] == "LangGraph execution test"
    assert "last_run_information" in saved_values
    assert result["run_id"] == 101
