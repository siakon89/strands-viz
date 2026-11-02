from bedrock_model import MODEL
from strands import Agent
from strands.multiagent import GraphBuilder

from strands_viz import VizPlugin


def needs_changes(state) -> bool:
    """Send the draft back to the writer until the reviewer answers APPROVED."""
    return "APPROVED" not in str(state.results["reviewer"].result)


writer = Agent(
    name="writer",
    model=MODEL,
    system_prompt="Write a two-sentence product blurb. If you are given feedback, apply it.",
    callback_handler=None,
)
reviewer = Agent(
    name="reviewer",
    model=MODEL,
    system_prompt="Reply with the single word APPROVED if the blurb is clear and specific. Otherwise give one fix.",
    callback_handler=None,
)

builder = GraphBuilder()
builder.add_node(writer, "writer")
builder.add_node(reviewer, "reviewer")
builder.add_edge("writer", "reviewer")
builder.add_edge("reviewer", "writer", condition=needs_changes)  # a cycle: nodes run more than once
builder.set_entry_point("writer")
builder.reset_on_revisit(True)
builder.set_max_node_executions(8)  # the safety stop, in case the reviewer never approves
builder.set_plugins([VizPlugin()])
graph = builder.build()

if __name__ == "__main__":
    print(graph("A water bottle that tracks how much you drink"))
