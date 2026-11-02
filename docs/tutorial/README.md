# How the strands-viz plugin works

`mini_plugin.py` is the whole idea in 20 lines. The real plugin (`src/strands_viz/plugin.py`) is the same thing with more hooks.

Run it (no AWS needed, a scripted model stands in):

```
uv run python docs/tutorial/demo.py
```

## The three ideas

**1. A plugin is a class with hook methods.**
Subclass `MultiAgentPlugin` and mark methods with `@hook`. The event type in the method's annotation decides which event it receives. Pass the plugin to the orchestrator: `GraphBuilder.set_plugins([...])` or `Swarm(..., plugins=[...])`.

```python
@hook
def on_node_end(self, event: AfterNodeCallEvent): ...
```

**2. Events carry the orchestrator.**
`event.source` is the Graph or Swarm. Its `nodes` give the topology, and `state.results[node_id]` gives status, output and usage once a node finishes.

| Event | Fires | Used for |
| --- | --- | --- |
| `BeforeMultiAgentInvocationEvent` | run begins | `run_started` |
| `BeforeNodeCallEvent` | a node is about to run | `node_started`, Swarm handoffs (the real plugin; `MiniViz` skips it) |
| `AfterNodeCallEvent` | a node finished | `node_finished` |
| `AfterMultiAgentInvocationEvent` | run ends | `run_finished` |

**3. Recording is append-only JSONL.**
Each hook writes one JSON line and flushes. A viewer can tail the file while the run is live. That is all the viewer's API reads: `<root>/runs/<run_id>.jsonl`, one file per run.

## Output of `demo.py`

```
{"type": "run_started", "nodes": ["research", "write"], ...}
{"type": "node_finished", "node_id": "research", "status": "completed", "output": "Owls hunt at night.\n", ...}
{"type": "node_finished", "node_id": "write", "status": "completed", "output": "Owls are nocturnal hunters.\n", ...}
{"type": "run_finished", ...}
```

## What the real plugin adds

| Mini | Real (`plugin.py`) |
| --- | --- |
| One file, fixed path | `RunWriter` (`writer.py`): one file per run id, thread-safe, numbers each event with `seq`, private `0600` files |
| One plugin, one file | `RunSession` (`session.py`) is one run of one orchestrator, so a plugin on several orchestrators, or the same graph run twice, gets a file per run |
| Node events only | `NodeAgentHooks` (`node_hooks.py`) also hooks each node's agent for node input, tool calls and model calls, at run start because Swarm creates its nodes late |
| No error handling | `@safe` (`guard.py`) wraps every handler: a recorder bug is logged with the hook and event named, and never breaks the workflow |
| Node ids only | `topology.py` records nodes, edges and conditions for the graph view |
| None | Swarm `handoff` event, detected as a change of node in `BeforeNodeCallEvent` |
| Ad hoc fields | Versioned schema in `models/events.py` |
