from bedrock_model import MODEL
from strands import Agent
from strands.multiagent import GraphBuilder, Swarm

from strands_viz import VizPlugin

plugin = VizPlugin()  # one plugin on the graph and on the swarm inside it: each gets its own run file

team = Swarm(
    [
        Agent(
            name="copywriter",
            model=MODEL,
            system_prompt="Write a one-line slogan for the outline, then hand off to the editor.",
            callback_handler=None,
        ),
        Agent(
            name="editor",
            model=MODEL,
            system_prompt="Tighten the slogan to at most 6 words. Give it as the final answer.",
            callback_handler=None,
        ),
    ],
    max_handoffs=4,
    plugins=[plugin],
)
outline = Agent(
    name="outline",
    model=MODEL,
    system_prompt="List three selling points for the product, one line each.",
    callback_handler=None,
)

builder = GraphBuilder()
builder.add_node(outline, "outline")
builder.add_node(team, "team")  # a Swarm as a node of a Graph
builder.add_edge("outline", "team")
builder.set_entry_point("outline")
builder.set_execution_timeout(300)  # seconds; without a limit Strands warns that the graph is unbounded
builder.set_plugins([plugin])
graph = builder.build()

if __name__ == "__main__":
    print(graph("A reusable coffee cup that keeps drinks hot for 12 hours"))
