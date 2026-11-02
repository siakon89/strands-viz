import time

from ..errors import CorruptRunError
from ..models.events import RunEvent, RunFinished, RunStarted
from ..models.runs import RunStatus, RunSummary


class RunSummarizer:
    """Turns the first and last event of a run into the line the run list shows.

    Args:
        stale_after: Seconds without a write after which an unfinished run is `incomplete`.
    """

    def __init__(self, stale_after: float) -> None:
        self._stale_after = stale_after

    def summarize(self, run_id: str, first: RunEvent, last: RunEvent, modified_at: float) -> RunSummary:
        """Describe a run.

        A run that has a `run_finished` has its status. One that has not is `running`, or
        `incomplete` once its file has not been written to for `stale_after` seconds.

        Args:
            run_id: The run's id. It is the run's file name, whatever its events say.
            first: The first event of the run. It must be `run_started`.
            last: The last event of the run.
            modified_at: When the run was last written to, in unix seconds.

        Returns:
            The summary.

        Raises:
            CorruptRunError: `first` is not a `run_started`.
        """
        if not isinstance(first, RunStarted):
            raise CorruptRunError(f"Run {run_id}, line 1: expected run_started, found {first.type}")
        status: RunStatus
        if isinstance(last, RunFinished):
            status, ended_at, duration_ms, total_tokens = last.status, last.ts, last.duration_ms, last.usage.totalTokens
        else:
            stale = time.time() - modified_at > self._stale_after
            status, ended_at, duration_ms, total_tokens = "incomplete" if stale else "running", None, None, None
        return RunSummary(
            run_id=run_id,
            pattern=first.pattern,
            status=status,
            started_at=first.ts,
            ended_at=ended_at,
            duration_ms=duration_ms,
            node_count=len(first.topology.nodes),
            total_tokens=total_tokens,
        )
