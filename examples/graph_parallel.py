from bedrock_model import MODEL
from strands import Agent
from strands.multiagent import GraphBuilder

from strands_viz import VizPlugin

builder = GraphBuilder()
builder.add_node(
    Agent(
        name="verdict",
        model=MODEL,
        system_prompt="You are given three views. Give a one-line decision and the main reason.",
        callback_handler=None,
    ),
    "verdict",
)
for name, view in [
    ("optimist", "Argue the best case in two sentences."),
    ("skeptic", "Argue the strongest objection in two sentences."),
    ("pragmatist", "Say what it would cost and how long it would take, in two sentences."),
]:
    builder.add_node(Agent(name=name, model=MODEL, system_prompt=view, callback_handler=None), name)
    builder.add_edge(name, "verdict")  # all three run in parallel, then "verdict" waits for the three
builder.set_execution_timeout(300)  # seconds; without a limit Strands warns that the graph is unbounded
builder.set_plugins([VizPlugin()])
graph = builder.build()

if __name__ == "__main__":
    print(graph("Should a small team rewrite its backend in Rust?"))
