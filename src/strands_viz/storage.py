import os
from pathlib import Path

DEFAULT_DIR = ".strands-viz"
ENV_VAR = "STRANDS_VIZ_DIR"


def runs_dir(root: str | os.PathLike | None = None) -> Path:
    """The folder that holds the run files, `<run_id>.jsonl`.

    `root` (else $STRANDS_VIZ_DIR, else ./.strands-viz) is either the `.strands-viz` folder itself or
    the project folder that holds it. A path named `.strands-viz` is the former; any other path is a
    project, and its runs live in `<path>/.strands-viz/runs`. `~` is expanded. The folder may not exist yet.

        runs_dir()                         -> ./.strands-viz/runs
        runs_dir("~/proj")                 -> ~/proj/.strands-viz/runs
        runs_dir("~/proj/.strands-viz")    -> ~/proj/.strands-viz/runs
    """
    base = Path(root or os.environ.get(ENV_VAR) or DEFAULT_DIR).expanduser()
    if base.name != DEFAULT_DIR:
        base = base / DEFAULT_DIR
    return base / "runs"

