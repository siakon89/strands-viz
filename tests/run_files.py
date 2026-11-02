from strands_viz.models.events import (
    NodeFinished,
    NodeStarted,
    RunFinished,
    RunStarted,
    Usage,
)
from strands_viz.models.topology import Topology, TopologyNode
from strands_viz.writer import RunWriter


def write_run(root, run_id, *, finish=True, nodes=("a", "b")):
    """A run file with a node start and finish per node, and `run_finished` unless `finish` is False."""
    w = RunWriter(root, run_id)
    topology = Topology(
        nodes=[TopologyNode(id=n, type="agent", model=None, entry=i == 0) for i, n in enumerate(nodes)],
        edges=[],
        dynamic_edges=False,
    )
    w.write(RunStarted(run_id=run_id, pattern="graph", orchestrator_id=None, topology=topology))
    for n in nodes:
        w.write(NodeStarted(run_id=run_id, node_id=n, input=None))
        w.write(node_finished(run_id, n))
    if finish:
        w.write(run_finished(run_id, seq=0, tokens=42))
    w.close()
    return w.path


def node_finished(run_id, node_id):
    return NodeFinished(
        run_id=run_id, node_id=node_id, status="completed", duration_ms=1, usage=Usage(), output="done", error=None
    )


def run_finished(run_id, seq, tokens=0):
    return RunFinished(run_id=run_id, seq=seq, status="completed", duration_ms=5, usage=Usage(totalTokens=tokens))
