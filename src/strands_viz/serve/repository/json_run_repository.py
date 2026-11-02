import os

from ..models.events import RunEvent
from .event_cursor import EventCursor
from .event_decoder import decode_event
from .jsonl_file import JsonlFile
from .run_files import RunFiles
from .run_repository import RunRepository


class JsonRunRepository(RunRepository):
    """The `RunRepository` over the JSONL run files that `RunWriter` writes.

    Args:
        root: The project folder, or its `.strands-viz` folder. None means $STRANDS_VIZ_DIR, else
            ./.strands-viz. Resolved by `RunFiles`.
    """

    def __init__(self, root: str | os.PathLike | None = None) -> None:
        self._files = RunFiles(root)
        self.location = self._files.location

    def run_ids(self) -> list[str]:
        return self._files.run_ids()

    def first_event(self, run_id: str) -> RunEvent | None:
        line = JsonlFile(self._files.path(run_id)).first_line()
        return decode_event(line, run_id, "line 1") if line else None

    def last_event(self, run_id: str) -> RunEvent | None:
        line = JsonlFile(self._files.path(run_id)).last_line()
        return decode_event(line, run_id, "last line") if line else None

    def events(self, run_id: str) -> list[RunEvent]:
        cursor = self.cursor(run_id)
        events: list[RunEvent] = []
        while batch := cursor.poll():  # the poll after a bad line raises
            events.extend(batch)
        return events

    def modified_at(self, run_id: str) -> float:
        return self._files.modified_at(run_id)

    def cursor(self, run_id: str) -> EventCursor:
        return EventCursor(JsonlFile(self._files.path(run_id)), run_id)
