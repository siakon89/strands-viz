from ..errors import CorruptRunError
from ..models.events import RunEvent
from .event_decoder import decode_event
from .jsonl_file import JsonlFile
from .run_repository import RunCursor


class EventCursor(RunCursor):
    """The events of a run file that were written since the last time it was asked.

    Starts at the first line. A line that is still being written waits for the next poll.

    Args:
        file: The run file.
        run_id: The run whose file it is, for error messages.
    """

    def __init__(self, file: JsonlFile, run_id: str) -> None:
        self._file = file
        self._run_id = run_id
        self._offset = 0
        self._line_no = 0

    def poll(self) -> list[RunEvent]:
        """The complete events written since the last poll, in order. Empty when there are none.

        If a line is not valid, the valid events before it are returned first and the cursor stays
        on the bad line, so the error is raised by the next poll.

        Raises:
            CorruptRunError: The next line is not a valid event; the error names it.
            OSError: The file cannot be read.
        """
        *lines, _unfinished = self._file.read_from(self._offset).split(b"\n")
        events: list[RunEvent] = []
        for line in lines:
            try:
                event = decode_event(line, self._run_id, f"line {self._line_no + 1}")
            except CorruptRunError:
                if events:
                    break
                raise
            events.append(event)
            self._offset += len(line) + 1
            self._line_no += 1
        return events
