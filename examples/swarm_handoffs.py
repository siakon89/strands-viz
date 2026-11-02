from bedrock_model import MODEL
from strands import Agent
from strands.multiagent import Swarm

from strands_viz import VizPlugin

researcher = Agent(
    name="researcher",
    model=MODEL,
    system_prompt="Give 2 short facts about the topic, then hand off to the writer.",
    callback_handler=None,
)
writer = Agent(
    name="writer",
    model=MODEL,
    system_prompt="Write one sentence from the facts, then hand off to the reviewer.",
    callback_handler=None,
)
reviewer = Agent(
    name="reviewer",
    model=MODEL,
    system_prompt=(
        "Check the sentence against the facts. If it is wrong, hand back to the writer with the fix. "
        "If it is right, give it as the final answer and do not hand off."
    ),
    callback_handler=None,
)

swarm = Swarm([researcher, writer, reviewer], max_handoffs=6, plugins=[VizPlugin()])

if __name__ == "__main__":
    print(swarm("octopuses"))
