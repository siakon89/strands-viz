import logging
import sys
from pathlib import Path

# The fake model lives with the tests.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from fake_model import FakeModel  # noqa: E402
from strands import Agent, tool  # noqa: E402
from strands.hooks import BeforeNodeCallEvent  # noqa: E402
from strands.multiagent import GraphBuilder, Swarm  # noqa: E402
from strands.plugins import MultiAgentPlugin, hook  # noqa: E402

from strands_viz import VizPlugin  # noqa: E402
from strands_viz.storage import runs_dir  # noqa: E402

logging.getLogger("strands").setLevel(logging.CRITICAL)  # Strands logs a traceback for the failures below, which are on purpose

root = sys.argv[1] if len(sys.argv) > 1 else None
before = set(runs_dir(root).glob("*.jsonl"))


class BlockNode(MultiAgentPlugin):
    """Cancels a node before it runs, as a guardrail would."""

    name = "block-node"

    def __init__(self, node_id: str) -> None:
        super().__init__()
        self.node_id = node_id

    @hook
    def before(self, event: BeforeNodeCallEvent) -> None:
        if event.node_id == self.node_id:
            event.cancel_node = "blocked by policy"


class AskApproval(MultiAgentPlugin):
    """Interrupts the run before a node runs, to ask a human for approval."""

    name = "ask-approval"

    def __init__(self, node_id: str) -> None:
        super().__init__()
        self.node_id = node_id

    @hook
    def before(self, event: BeforeNodeCallEvent) -> None:
        if event.node_id == self.node_id:
            event.interrupt("approve", reason="needs approval")


def agent(name: str, *script, tools=None) -> Agent:
    return Agent(name=name, model=FakeModel(*script), tools=tools or [], callback_handler=None)


@tool
def lookup(topic: str) -> str:
    """Look up a topic."""
    return f"facts about {topic}"


def found_something(state) -> bool:
    """Continue only if research found something."""
    return True


def graph(nodes: dict[str, Agent], edges: list, entry: str, *plugins):
    builder = GraphBuilder()
    for node_id, node in nodes.items():
        builder.add_node(node, node_id)
    for source, target, *condition in edges:
        builder.add_edge(source, target, condition=condition[0] if condition else None)
    builder.set_entry_point(entry)
    builder.set_execution_timeout(60)
    builder.set_plugins([VizPlugin(root), *plugins])
    return builder.build()


# 1. Graph with a tool call and a conditional edge.
graph(
    {
        "research": agent("research", ("tool", "lookup", {"topic": "owls"}), "Owls are birds of prey.", tools=[lookup]),
        "write": agent("write", "Owls hunt at night."),
        "review": agent("review", "Looks good."),
    },
    [("research", "write", found_something), ("write", "review")],
    "research",
)("Tell me about owls")

# 2. Graph whose second node fails.
try:
    graph(
        {"ok": agent("ok", "Fine."), "boom": agent("boom", RuntimeError("model exploded"))},
        [("ok", "boom")],
        "ok",
    )("go")
except Exception as error:
    print(f"Run 2 failed, as intended: {error}")  # recorded in the run file

# 3. Swarm with a handoff back to the first agent.
Swarm(
    [
        agent("a", ("tool", "handoff_to_agent", {"agent_name": "b", "message": "Your turn."}), "Handed off.", "Final answer."),
        agent("b", ("tool", "handoff_to_agent", {"agent_name": "a", "message": "Back to you."}), "Back to a."),
    ],
    plugins=[VizPlugin(root)],
)("ping pong")

# 4. Graph whose second node is cancelled by a hook before it runs.
try:
    graph(
        {"draft": agent("draft", "A draft."), "publish": agent("publish", "Published.")},
        [("draft", "publish")],
        "draft",
        BlockNode("publish"),
    )("go")
except Exception as error:
    print(f"Run 4 failed, as intended: {error}")  # a cancelled node fails the run; recorded in the run file

# 5. Graph interrupted to ask for approval, then resumed: two run files.
approval = graph(
    {"draft": agent("draft", "A draft."), "send": agent("send", "Sent.")},
    [("draft", "send")],
    "draft",
    AskApproval("send"),
)
paused = approval("go")
approval([{"interruptResponse": {"interruptId": i.id, "response": "yes"}} for i in paused.interrupts])

# 6. Text longer than max_chars is cut and marked.
Swarm([agent("long", "word " * 200)], plugins=[VizPlugin(root, max_chars=60)])("go")

print(f"Wrote {len(set(runs_dir(root).glob('*.jsonl')) - before)} runs to {runs_dir(root)}")
