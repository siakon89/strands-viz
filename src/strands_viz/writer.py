import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from .models.events import Event
from .storage import runs_dir

# Temporary 
# The event fields that hold free text: node input and output, tool arguments, errors, handoff
# messages and edge conditions. Ids, types and statuses are never cut.
TEXT_FIELDS = {"input", "output", "error", "message", "condition"}


# This is temporary until we decide what to do with the long text
def _truncate(value: Any, max_chars: int, text: bool = False) -> Any:
    """`value` with each string inside a `TEXT_FIELDS` field, at any depth, cut to `max_chars` plus a marker."""
    if text and isinstance(value, str) and len(value) > max_chars:
        return f"{value[:max_chars]}... [truncated {len(value) - max_chars} chars]"
    if isinstance(value, dict):
        return {key: _truncate(item, max_chars, text or key in TEXT_FIELDS) for key, item in value.items()}
    if isinstance(value, list):
        return [_truncate(item, max_chars, text) for item in value]
    return value


class RunWriter:
    """Writes one run's events to `<run_id>.jsonl` in the runs folder, one JSON object per line.

    The file implementation of `session.EventSink`. Every line is flushed as soon as it is written,
    so the server can follow a run while it is still going. Safe to call from several threads:
    agent hooks and tools may emit events concurrently.

    Run files hold prompts, model output and tool arguments, so they are private to the user who
    records them: the `.strands-viz` and `runs` folders are `0700`, run files `0600`, and
    `.strands-viz/.gitignore` (`*`) keeps them out of git.

    Attributes:
        run_id: The run's id, also the file name without `.jsonl`.
        path: The run file.
    """

    def __init__(
        self, root: str | os.PathLike | None = None, run_id: str | None = None, max_chars: int | None = None
    ) -> None:
        """Create the runs folder if needed and create the run file.

        Args:
            root: The project folder, or its `.strands-viz` folder. None means $STRANDS_VIZ_DIR,
                else ./.strands-viz. Resolved by `storage.runs_dir`.
            run_id: The run's id. None generates one: the start time in UTC and a random suffix,
                e.g. `20261203-143335-9f2c1a`.
            max_chars: The longest a text value may be, anywhere in an event (a node's input or
                output, a tool argument, an error). Longer text is cut and ends with
                "... [truncated N chars]". None keeps everything.

        Raises:
            FileExistsError: A run file with this id already exists. It is never appended to, so
                `seq` numbers stay unique within a file.
            OSError: The folder cannot be created or the file cannot be opened.
        """
        self.run_id = run_id or f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        self.max_chars = max_chars
        directory = runs_dir(root)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        for folder in (directory.parent, directory):  # also when they existed, or the umask loosened them
            folder.chmod(0o700)
        gitignore = directory.parent / ".gitignore"
        if not gitignore.exists():  # never overwrite one the user edited
            gitignore.write_text("*\n", encoding="utf-8")
        self.path = directory / f"{self.run_id}.jsonl"
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self._file = open(descriptor, "w", encoding="utf-8")  # noqa: SIM115 -- stays open for the whole run; closed by close()
        self._lock = threading.Lock()
        self._seq = 0

    def write(self, event: Event) -> None:
        """Number and timestamp the event, and append it as one line.

        Sets `event.seq` (0, 1, 2, ... in write order) and `event.ts` (now) on the event it is given,
        together, so `ts` never disagrees with `seq`. Values that are not JSON types (e.g. in a
        tool's input) are written as `str(value)`, and text longer than `max_chars` is cut. An event
        that cannot be encoded takes no number.
        After `close`, events are dropped silently.

        Args:
            event: The event to record, stamped with this run's id by its `RunSession`.

        Raises:
            ValueError: The event was not stamped with this run's id (it did not go through the
                run's session), or it cannot be encoded as JSON (e.g. it contains itself).
            OSError: The line cannot be written.
        """
        if event.run_id != self.run_id:
            raise ValueError(f"event for run {event.run_id!r} cannot be written to run {self.run_id!r}")
        with self._lock:
            if self._file.closed:
                return
            event.seq = self._seq
            event.ts = time.time()
            if self.max_chars is None:
                line = event.model_dump_json(fallback=str)
            else:
                data = _truncate(event.model_dump(mode="json", fallback=str), self.max_chars)
                line = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            self._seq += 1
            self._file.write(line + "\n")
            self._file.flush()

    def close(self) -> None:
        """Close the run file. Later calls to `write` are ignored; calling `close` again is harmless."""
        with self._lock:
            self._file.close()
