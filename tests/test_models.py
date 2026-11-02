import pytest
from pydantic import TypeAdapter, ValidationError

from strands_viz.models.events import NodeFinished, RunEvent, ToolFinished, Usage
from strands_viz.models.topology import TopologyNode

RUN_EVENT = TypeAdapter(RunEvent)
FINISHED = {"type": "node_finished", "run_id": "r", "node_id": "a", "status": "completed", "duration_ms": 5, "usage": {}, "output": "x", "error": None}


def test_a_line_is_parsed_as_the_event_its_type_names():
    event = RUN_EVENT.validate_python(FINISHED)

    assert isinstance(event, NodeFinished)
    assert event.usage == Usage()


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"type": "node_cancelled"}, "type"),
        ({"status": "done"}, "status"),
        ({"duration_ms": "fast"}, "duration_ms"),
        ({"usage": {"totalTokens": "many"}}, "totalTokens"),
    ],
)
def test_invalid_values_are_rejected(change, field):
    with pytest.raises(ValidationError, match=field):
        RUN_EVENT.validate_python(FINISHED | change)


def test_missing_fields_are_rejected():
    with pytest.raises(ValidationError, match="node_id"):
        RUN_EVENT.validate_python({k: v for k, v in FINISHED.items() if k != "node_id"})


def test_a_line_without_type_is_rejected():
    with pytest.raises(ValidationError, match="type"):
        RUN_EVENT.validate_python({k: v for k, v in FINISHED.items() if k != "type"})


def test_tool_status_is_success_or_error_only():
    with pytest.raises(ValidationError, match="status"):
        ToolFinished(node_id="a", tool_use_id="t", tool_name="x", status="cancelled", duration_s=None, error=None)


def test_topology_node_type_is_agent_graph_or_swarm_only():
    with pytest.raises(ValidationError, match="type"):
        TopologyNode(id="a", type="workflow", model=None, entry=True)


@pytest.mark.parametrize(
    "change",
    [
        {"outptu": "x"},
        {"usage": {"totalTokens": 1, "cacheReadInputTokens": 0}},
    ],
    ids=["event", "usage"],
)
def test_unknown_fields_are_rejected(change):
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RUN_EVENT.validate_python(FINISHED | change)


def test_unknown_topology_fields_are_rejected():
    started = {
        "type": "run_started",
        "run_id": "r",
        "pattern": "graph",
        "orchestrator_id": None,
        "topology": {"nodes": [{"id": "a", "type": "agent", "model": None, "entry": True, "x": 1}], "edges": [], "dynamic_edges": False},
    }

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RUN_EVENT.validate_python(started)


@pytest.mark.parametrize(("change", "field"), [({"run_id": ""}, "run_id"), ({"seq": -1}, "seq")])
def test_a_line_outside_a_run_is_rejected(change, field):
    with pytest.raises(ValidationError, match=field):
        RUN_EVENT.validate_python(FINISHED | change)
