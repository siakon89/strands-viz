from collections.abc import Callable, Sequence
from typing import Any

from fake_model import FakeModel
from strands import Agent
from strands.multiagent import GraphBuilder, Swarm
from strands.multiagent.base import MultiAgentBase
from strands.multiagent.graph import Graph
from strands.plugins import MultiAgentPlugin

Node = str | tuple[str, Agent | MultiAgentBase]  # "id" (a default agent) or ("id", executor)
Edge = tuple[str, str] | tuple[str, str, Callable[..., bool]]  # (source, target[, condition])


def agent(name: str, *script: Any, model: FakeModel | None = None, tools: Sequence[Any] = ()) -> Agent:
    """An agent whose model replays `script` (see `FakeModel`). Without a script it answers "ok"."""
    return Agent(name=name, model=model or FakeModel(*(script or ("ok",))), tools=list(tools), callback_handler=None)


def graph(
    *nodes: Node,
    edges: Sequence[Edge] = (),
    entry: Sequence[str] = (),
    plugins: Sequence[MultiAgentPlugin] = (),
) -> Graph:
    """A Graph. Without `entry`, Strands uses the nodes that have no incoming edge."""
    b = GraphBuilder()
    for node in nodes:
        node_id, executor = (node, agent(node)) if isinstance(node, str) else node
        b.add_node(executor, node_id)
    for source, target, *condition in edges:
        b.add_edge(source, target, condition=condition[0] if condition else None)
    for node_id in entry:
        b.set_entry_point(node_id)
    if plugins:
        b.set_plugins(list(plugins))
    return b.build()


def swarm(*nodes: str | Agent, entry: str | None = None, plugins: Sequence[MultiAgentPlugin] = ()) -> Swarm:
    """A Swarm. Without `entry`, Strands starts at the first agent."""
    agents = [agent(n) if isinstance(n, str) else n for n in nodes]
    entry_point = next(a for a in agents if a.name == entry) if entry else None
    return Swarm(agents, entry_point=entry_point, plugins=list(plugins))
