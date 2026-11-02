import json
import time

from strands.hooks import AfterNodeCallEvent, BeforeMultiAgentInvocationEvent, AfterMultiAgentInvocationEvent
from strands.plugins import MultiAgentPlugin, hook


class MiniViz(MultiAgentPlugin):
    name = "mini-viz"

    def __init__(self, path="mini-run.jsonl"):
        super().__init__()
        self.file = open(path, "w")

    def emit(self, type_, **fields):
        self.file.write(json.dumps({"type": type_, "ts": time.time(), **fields}, default=str) + "\n")
        self.file.flush()

    @hook
    def on_start(self, event: BeforeMultiAgentInvocationEvent):
        self.emit("run_started", nodes=list(event.source.nodes))

    @hook
    def on_node_end(self, event: AfterNodeCallEvent):
        result = event.source.state.results[event.node_id]
        self.emit("node_finished", node_id=event.node_id, status=result.status.value, output=str(result.result))

    @hook
    def on_end(self, event: AfterMultiAgentInvocationEvent):
        self.emit("run_finished")
