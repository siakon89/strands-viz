import asyncio
import time
from collections.abc import AsyncIterator

from ..errors import CorruptRunError
from ..models.events import RunEvent, RunFinished
from ..models.settings import ServeSettings
from ..models.stream import StreamEnd
from ..repository.run_repository import RunCursor, RunRepository


class RunStreamService:
    """Replays a run and follows it while it is still being written.

    Args:
        repository: Where the runs come from.
        settings: When a run counts as abandoned, and how often to signal and to look.
    """

    def __init__(self, repository: RunRepository, settings: ServeSettings) -> None:
        self._repository = repository
        self._settings = settings

    def follow(self, run_id: str, from_seq: int = 0) -> AsyncIterator[RunEvent | StreamEnd | None]:
        """Yield the run's events with `seq >= from_seq`, then the ones written later.

        Yields `None` whenever `keepalive_s` passed with nothing to send. Always ends with a
        `StreamEnd`: `finished` after `run_finished`, `stale` when the run's file has not been
        written to for `stale_after` seconds (a run abandoned long ago ends right after the
        replay), or `corrupt` at an event that is not valid.

        Args:
            run_id: The run to follow.
            from_seq: The first `seq` to yield.

        Raises:
            RunNotFoundError: There is no such run. Raised by this call, not when iterating.
        """
        return self._stream(run_id, self._repository.cursor(run_id), from_seq)

    async def _stream(self, run_id: str, cursor: RunCursor, from_seq: int) -> AsyncIterator[RunEvent | StreamEnd | None]:
        last_sent = time.monotonic()
        while True:
            try:
                events = await asyncio.to_thread(cursor.poll)
            except CorruptRunError as error:
                yield StreamEnd(reason="corrupt", detail=str(error))
                return
            for event in events:
                if event.seq >= from_seq:
                    last_sent = time.monotonic()
                    yield event
                if isinstance(event, RunFinished):
                    yield StreamEnd(reason="finished")
                    return
            if events:
                continue
            modified_at = await asyncio.to_thread(self._repository.modified_at, run_id)
            if time.time() - modified_at > self._settings.stale_after:
                yield StreamEnd(reason="stale")
                return
            if time.monotonic() - last_sent > self._settings.keepalive_s:
                last_sent = time.monotonic()
                yield None
            await asyncio.sleep(self._settings.poll_s)
