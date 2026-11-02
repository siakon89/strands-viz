from ..errors import RunNotFoundError
from ..models.runs import RunDetail
from ..repository.run_repository import RunRepository
from .run_summarizer import RunSummarizer


class RunDetailService:
    """One run, whole: its summary and all its events.

    Args:
        repository: Where the runs come from.
        summarizer: Describes the run.
    """

    def __init__(self, repository: RunRepository, summarizer: RunSummarizer) -> None:
        self._repository = repository
        self._summarizer = summarizer

    def get_run(self, run_id: str) -> RunDetail:
        """A run's summary and all its events.

        Args:
            run_id: The run to get.

        Returns:
            The run.

        Raises:
            RunNotFoundError: There is no such run, or nothing has been written to it yet.
            CorruptRunError: An event of the run is not valid; the error names it.
        """
        events = self._repository.events(run_id)
        if not events:
            raise RunNotFoundError(f"Run not found: {run_id}")
        summary = self._summarizer.summarize(run_id, events[0], events[-1], self._repository.modified_at(run_id))
        return RunDetail(summary=summary, events=events)
