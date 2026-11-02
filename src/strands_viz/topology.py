import functools
import inspect

from strands.multiagent import MultiAgentBase, Swarm
from strands.multiagent.graph import Graph

from .models.topology import EdgeCondition, Topology, TopologyEdge, TopologyNode


def extract_topology(orchestrator: MultiAgentBase) -> Topology:
    """Read the structure of a Graph or Swarm, without running it.

    `VizPlugin` calls this once per run, at run start, and records the result as the `topology`
    field of `run_started`. The viewer draws the workflow from it before any node has run.

    Args:
        orchestrator: The orchestrator whose run is starting. Graph and Swarm, subclasses included,
            are supported.

    Returns:
        The topology:

        - `nodes`: every node, in declaration order. `type` is "agent", or "graph"/"swarm" for a
          nested orchestrator. `model` is the agent's `model_id`, or None for a nested orchestrator
          or a model config without one. `entry` marks where the run starts: a Graph's entry
          points (set explicitly, or by Strands the nodes without incoming edges); a Swarm's
          `entry_point`, or its first node when none is set.
        - `edges`: a Graph's edges, sorted by (source, target) so the order is the same on every
          run. A condition is recorded as written: its `name`, its docstring (`doc`, functions and
          methods only) and its `source` (None when Python cannot read it, e.g. a function
          defined in a REPL). A `functools.partial` is recorded as the function it wraps; a
          callable object by its class name. Empty for a Swarm.
        - `dynamic_edges`: True for a Swarm, whose edges only appear at run time as `handoff`
          events.

    Raises:
        NotImplementedError: `orchestrator` is another kind of orchestrator.
    """
    edges: list[TopologyEdge] = []
    if isinstance(orchestrator, Swarm):
        # Swarm has no fixed edges: they appear as `handoff` events. Without an entry point it starts at the first node.
        entry = orchestrator.entry_point
        entry_ids = {nid for nid, node in orchestrator.nodes.items() if node.executor is entry} or set(list(orchestrator.nodes)[:1])
    elif isinstance(orchestrator, Graph):
        entry_ids = {node.node_id for node in orchestrator.entry_points}
        for edge in orchestrator.edges:
            condition = None
            if edge.condition is not None:
                func = edge.condition
                while isinstance(func, functools.partial):
                    func = func.func
                try:
                    source = inspect.getsource(func).strip()
                except (OSError, TypeError):
                    source = None
                condition = EdgeCondition(
                    name=getattr(func, "__name__", type(func).__name__),
                    doc=inspect.getdoc(func) if inspect.isroutine(func) else None,
                    source=source,
                )
            edges.append(TopologyEdge(source=edge.from_node.node_id, target=edge.to_node.node_id, condition=condition))
    else:
        raise NotImplementedError(f"strands-viz records Graph and Swarm only, not {type(orchestrator).__name__}")

    nodes = []
    for nid, node in orchestrator.nodes.items():
        executor = node.executor
        model = getattr(executor, "model", None)  # nested Graph/Swarm nodes have no model
        nodes.append(
            TopologyNode(
                id=nid,
                type="swarm" if isinstance(executor, Swarm) else "graph" if isinstance(executor, Graph) else "agent",
                model=model.get_config().get("model_id") if model else None,
                entry=nid in entry_ids,
            )
        )
    return Topology(
        nodes=nodes,
        edges=sorted(edges, key=lambda e: (e.source, e.target)),
        dynamic_edges=isinstance(orchestrator, Swarm),
    )
