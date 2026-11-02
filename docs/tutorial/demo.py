import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

from fake_model import FakeModel  # noqa: E402
from strands import Agent  # noqa: E402
from strands.multiagent import GraphBuilder  # noqa: E402

from mini_plugin import MiniViz  # noqa: E402


OUT = Path(__file__).resolve().parent / "mini-run.jsonl"


def agent(name, reply):
    return Agent(name=name, model=FakeModel(reply), callback_handler=None)


builder = GraphBuilder()
builder.add_node(agent("research", "Owls hunt at night."), "research")
builder.add_node(agent("write", "Owls are nocturnal hunters."), "write")
builder.add_edge("research", "write")
builder.set_entry_point("research")
builder.set_execution_timeout(60)
builder.set_plugins([MiniViz(OUT)])
builder.build()("Tell me about owls")

print(OUT.read_text())
