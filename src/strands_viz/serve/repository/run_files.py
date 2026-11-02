import logging
import os
import re
from pathlib import Path

from ..errors import RunNotFoundError

logger = logging.getLogger(__name__)

RUN_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
DEFAULT_DIR = ".strands-viz"
ENV_VAR = "STRANDS_VIZ_DIR"


class RunFiles:
    """Where the run files are: one `<run_id>.jsonl` per run, in the runs folder.

    Args:
        root: The project folder, or its `.strands-viz` folder. None means $STRANDS_VIZ_DIR, else
            ./.strands-viz. A path named `.strands-viz` is that folder; any other path is a project,
            and its runs are in `<path>/.strands-viz/runs`. `~` is expanded. This is the rule the
            recording plugin writes with (`storage.runs_dir`); a contract test keeps the two equal.

    Attributes:
        directory: The runs folder. It may not exist yet.
        location: The runs folder as an absolute path, for humans.
    """

    def __init__(self, root: str | os.PathLike | None = None) -> None:
        base = Path(root or os.environ.get(ENV_VAR) or DEFAULT_DIR).expanduser()
        if base.name != DEFAULT_DIR:
            base = base / DEFAULT_DIR
        self.directory = base / "runs"
        self.location = str(self.directory.resolve())

    def path(self, run_id: str) -> Path:
        """The run's file. A malformed `run_id` has no file, which blocks path traversal.

        Args:
            run_id: The run's id, the file name without `.jsonl`.

        Returns:
            The path of the run file.

        Raises:
            RunNotFoundError: `run_id` is malformed, or there is no such file.
        """
        path = self.directory / f"{run_id}.jsonl"
        if not RUN_ID_RE.fullmatch(run_id) or not path.is_file():
            raise RunNotFoundError(f"Run not found: {run_id}")
        return path

    def run_ids(self) -> list[str]:
        """The ids of the runs in the folder, by name. A file whose name is not a run id is left out and logged."""
        if not self.directory.is_dir():
            return []
        ids = []
        for path in sorted(self.directory.glob("*.jsonl")):
            if RUN_ID_RE.fullmatch(path.stem):
                ids.append(path.stem)
            else:
                logger.warning("strands-viz: skipping run file %s: the file name is not a valid run id", path.name)
        return ids

    def modified_at(self, run_id: str) -> float:
        """When the run's file was last written to, in unix seconds.

        Raises:
            RunNotFoundError: There is no such run.
            OSError: The file cannot be read.
        """
        return self.path(run_id).stat().st_mtime
