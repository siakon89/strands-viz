import logging

from ..errors import CorruptRunError, RunNotFoundError
from ..models.runs import RunSummary
from ..repository.run_repository import RunRepository
from .run_summarizer import RunSummarizer

logger = logging.getLogger(__name__)


class RunListService:
    """The run list: one summary per run, newest first.

    Args:
        repository: Where the runs come from.
        summarizer: Describes each run.
    """

    def __init__(self, repository: RunRepository, summarizer: RunSummarizer) -> None:
        self._repository = repository
        self._summarizer = summarizer

    def list_runs(self) -> list[RunSummary]:
        """The summaries of the runs, newest first (by start time, then run id).

        A run that cannot be read (corrupt, unreadable, or gone since it was listed) is left out
        and logged as a warning, so one bad run does not hide the others. A run with nothing
        written to it yet is left out silently: it is just starting.
        """
        summaries = []
        for run_id in self._repository.run_ids():
            try:
                first = self._repository.first_event(run_id)
                last = self._repository.last_event(run_id)
                if first is None or last is None:
                    continue
                summaries.append(
                    self._summarizer.summarize(run_id, first, last, self._repository.modified_at(run_id))
                )
            except (CorruptRunError, RunNotFoundError, OSError) as error:
                logger.warning("strands-viz: skipping a run that cannot be read: %s", error)
        return sorted(summaries, key=lambda s: (s.started_at, s.run_id), reverse=True)
