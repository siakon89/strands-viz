import functools

import pytest
from builders import agent, graph, swarm
from fake_model import FakeModel
from strands.multiagent import MultiAgentBase, Swarm
from strands.multiagent.graph import Graph

from strands_viz.models.topology import (
    EdgeCondition,
    Topology,
    TopologyEdge,
    TopologyNode,
)
from strands_viz.topology import extract_topology


def is_long(state) -> bool:
    """Only continue when the draft is long."""
    return True


def nodes_by_id(topology: Topology) -> dict[str, TopologyNode]:
    return {n.id: n for n in topology.nodes}


# -- Graph ---------------------------------------------------------------------


def test_graph_nodes_edges_and_entry():
    topology = extract_topology(graph("research", "write", edges=[("research", "write")], entry=["research"]))

    assert topology == Topology(
        nodes=[
            TopologyNode(id="research", type="agent", model="fake-model", entry=True),
            TopologyNode(id="write", type="agent", model="fake-model", entry=False),
        ],
        edges=[TopologyEdge(source="research", target="write", condition=None)],
        dynamic_edges=False,
    )


def test_graph_node_order_follows_declaration():
    topology = extract_topology(graph("c", "a", "b", entry=["c"]))

    assert [n.id for n in topology.nodes] == ["c", "a", "b"]


def test_graph_several_entry_points():
    topology = extract_topology(graph("a", "b", "c", edges=[("a", "c"), ("b", "c")], entry=["a", "b"]))

    assert {n.id: n.entry for n in topology.nodes} == {"a": True, "b": True, "c": False}


def test_graph_without_explicit_entry_uses_nodes_without_dependencies():
    topology = extract_topology(graph("a", "b", "c", edges=[("a", "b"), ("b", "c")]))

    assert {n.id: n.entry for n in topology.nodes} == {"a": True, "b": False, "c": False}


def test_graph_edges_are_sorted_by_source_then_target():
    # Strands keeps edges in a set; the sort makes the recorded order stable.
    edges = [("c", "d"), ("a", "d"), ("a", "b"), ("b", "c")]
    topology = extract_topology(graph("a", "b", "c", "d", edges=edges, entry=["a"]))

    assert [(e.source, e.target) for e in topology.edges] == [("a", "b"), ("a", "d"), ("b", "c"), ("c", "d")]


def test_graph_subclass_is_read_as_graph():
    class MyGraph(Graph):
        pass

    built = graph("a", "b", edges=[("a", "b")], entry=["a"])
    topology = extract_topology(MyGraph(nodes=built.nodes, edges=built.edges, entry_points=built.entry_points))

    assert topology.dynamic_edges is False
    assert [(e.source, e.target) for e in topology.edges] == [("a", "b")]
    assert nodes_by_id(topology)["a"].entry is True


# -- Swarm ---------------------------------------------------------------------


def test_swarm_has_no_fixed_edges():
    topology = extract_topology(swarm("a", "b"))

    assert topology == Topology(
        nodes=[
            TopologyNode(id="a", type="agent", model="fake-model", entry=True),
            TopologyNode(id="b", type="agent", model="fake-model", entry=False),
        ],
        edges=[],
        dynamic_edges=True,
    )


def test_swarm_explicit_entry_point():
    topology = extract_topology(swarm("a", "b", entry="b"))

    assert {n.id: n.entry for n in topology.nodes} == {"a": False, "b": True}


def test_swarm_subclass_is_read_as_swarm():
    class MySwarm(Swarm):
        pass

    topology = extract_topology(MySwarm([agent("a"), agent("b")]))

    assert topology.dynamic_edges is True
    assert topology.edges == []
    assert nodes_by_id(topology)["a"].entry is True


# -- Nodes ---------------------------------------------------------------------


def test_nested_graph_and_swarm_nodes():
    class MySwarm(Swarm):
        pass

    outer = graph(
        "start",
        ("team", swarm("s1", "s2")),
        ("custom_team", MySwarm([agent("m1"), agent("m2")])),
        ("pipeline", graph("g1", "g2", edges=[("g1", "g2")])),
        entry=["start"],
    )

    nodes = nodes_by_id(extract_topology(outer))

    assert (nodes["start"].type, nodes["start"].model) == ("agent", "fake-model")
    assert (nodes["team"].type, nodes["team"].model) == ("swarm", None)
    assert (nodes["custom_team"].type, nodes["custom_team"].model) == ("swarm", None)
    assert (nodes["pipeline"].type, nodes["pipeline"].model) == ("graph", None)


def test_model_without_model_id():
    class NoIdModel(FakeModel):
        def get_config(self):
            return {}

    topology = extract_topology(swarm(agent("a", model=NoIdModel("ok"))))

    assert topology.nodes[0].model is None


# -- Edge conditions -----------------------------------------------------------


def condition_of(cond) -> EdgeCondition | None:
    (edge,) = extract_topology(graph("a", "b", edges=[("a", "b", cond)], entry=["a"])).edges
    return edge.condition


def test_function_condition_records_name_doc_and_source():
    condition = condition_of(is_long)

    assert condition.name == "is_long"
    assert condition.doc == "Only continue when the draft is long."
    assert condition.source.startswith("def is_long(state) -> bool:")
    assert condition.source.endswith("return True")


def test_lambda_condition():
    condition = condition_of(lambda state: True)

    assert condition.name == "<lambda>"
    assert condition.doc is None
    assert "lambda state: True" in condition.source


def above(state, limit: int) -> bool:
    """More than `limit` nodes have run."""
    return len(state.execution_order) > limit


def test_partial_condition_is_recorded_as_the_function_it_wraps():
    condition = condition_of(functools.partial(functools.partial(above), limit=2))

    assert condition.name == "above"
    assert condition.doc == "More than `limit` nodes have run."
    assert "def above(state, limit: int)" in condition.source


def test_callable_object_condition_is_named_by_its_class():
    class Above:
        def __call__(self, state) -> bool:
            return True

    condition = condition_of(Above())

    assert condition.name == "Above"
    assert condition.doc is None
    assert condition.source is None


def test_condition_without_readable_source():
    namespace: dict = {}
    exec("def dynamic(state):\n    'Made at run time.'\n    return True", namespace)  # noqa: S102 -- a function with no source file is the case under test

    condition = condition_of(namespace["dynamic"])

    assert condition == EdgeCondition(name="dynamic", doc="Made at run time.", source=None)


def test_callable_object_condition_has_no_class_doc():
    class Threshold:
        """Docstring of the class, not of the condition."""

        def __call__(self, state) -> bool:
            return True

    condition = condition_of(Threshold())

    assert condition.doc is None


# -- Unsupported ---------------------------------------------------------------


def test_custom_orchestrator_is_not_implemented():
    class Pipeline(MultiAgentBase):
        async def invoke_async(self, task, invocation_state=None, **kwargs):
            raise NotImplementedError

    with pytest.raises(NotImplementedError, match="Graph and Swarm only, not Pipeline"):
        extract_topology(Pipeline())


@pytest.mark.parametrize("orchestrator", [object(), "graph", None])
def test_unsupported_orchestrator_raises(orchestrator):
    with pytest.raises(NotImplementedError, match="Graph and Swarm only"):
        extract_topology(orchestrator)


def test_agent_is_not_an_orchestrator():
    with pytest.raises(NotImplementedError, match="not Agent"):
        extract_topology(agent("a"))
