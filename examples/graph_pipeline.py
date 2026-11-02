from bedrock_model import MODEL
from strands import Agent, tool
from strands.multiagent import GraphBuilder

from strands_viz import VizPlugin


@tool
def search_notes(topic: str) -> str:
    """Look up the notes we have on a topic."""
    notes = {"octopuses": "Octopuses have three hearts. They have no bones. Each arm has its own neurons."}
    return notes.get(topic.lower(), f"No notes on {topic}.")


def found_notes(state) -> bool:
    """Continue to the writer only if the researcher found notes."""
    return "No notes" not in str(state.results["research"].result)


research = Agent(
    name="research",
    model=MODEL,
    tools=[search_notes],
    system_prompt="Call search_notes once for the topic, then list the facts it returned.",
    callback_handler=None,
)
write = Agent(
    name="write",
    model=MODEL,
    system_prompt="Write a short paragraph from the facts you are given.",
    callback_handler=None,
)
review = Agent(
    name="review",
    model=MODEL,
    system_prompt="Check the paragraph against the facts. Say what is good and what to fix, in two lines.",
    callback_handler=None,
)

builder = GraphBuilder()
builder.add_node(research, "research")
builder.add_node(write, "write")
builder.add_node(review, "review")
builder.add_edge("research", "write", condition=found_notes)  # a conditional edge
builder.add_edge("write", "review")
builder.set_entry_point("research")
builder.set_execution_timeout(300)  # seconds; without a limit Strands warns that the graph is unbounded
builder.set_plugins([VizPlugin()])
graph = builder.build()

if __name__ == "__main__":
    print(graph("octopuses"))
