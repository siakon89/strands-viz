from pathlib import Path

from run_files import write_run

from strands_viz.serve.repository.json_run_repository import JsonRunRepository
from strands_viz.storage import runs_dir


def test_default_is_strands_viz_in_the_working_folder(monkeypatch):
    monkeypatch.delenv("STRANDS_VIZ_DIR", raising=False)
    assert runs_dir() == Path(".strands-viz/runs")


def test_project_folder_gets_a_strands_viz_folder(tmp_path):
    assert runs_dir(tmp_path) == tmp_path / ".strands-viz" / "runs"


def test_project_folder_is_used_even_before_strands_viz_exists(tmp_path):
    # No guessing from what is on disk: an empty project is never written to directly.
    assert not (tmp_path / ".strands-viz").exists()
    assert runs_dir(tmp_path) == tmp_path / ".strands-viz" / "runs"


def test_strands_viz_folder_itself(tmp_path):
    assert runs_dir(tmp_path / ".strands-viz") == tmp_path / ".strands-viz" / "runs"


def test_home_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert runs_dir("~/proj") == tmp_path / "proj" / ".strands-viz" / "runs"
    assert runs_dir("~/proj/.strands-viz") == tmp_path / "proj" / ".strands-viz" / "runs"


def test_env_var_follows_the_same_rule(tmp_path, monkeypatch):
    monkeypatch.setenv("STRANDS_VIZ_DIR", str(tmp_path))
    assert runs_dir() == tmp_path / ".strands-viz" / "runs"
    monkeypatch.setenv("STRANDS_VIZ_DIR", str(tmp_path / ".strands-viz"))
    assert runs_dir() == tmp_path / ".strands-viz" / "runs"


def test_argument_wins_over_env_var(tmp_path, monkeypatch):
    monkeypatch.setenv("STRANDS_VIZ_DIR", str(tmp_path / "other"))
    assert runs_dir(tmp_path) == tmp_path / ".strands-viz" / "runs"


def test_writer_and_reader_agree(tmp_path):
    path = write_run(tmp_path, "20260101-000000-abc123")

    assert path == tmp_path / ".strands-viz" / "runs" / "20260101-000000-abc123.jsonl"
    assert JsonRunRepository(tmp_path).run_ids() == ["20260101-000000-abc123"]


def test_relative_path_stays_relative():
    assert runs_dir("proj") == Path("proj/.strands-viz/runs")
    assert runs_dir(".strands-viz") == Path(".strands-viz/runs")


def test_home_in_env_var_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("STRANDS_VIZ_DIR", "~/proj")
    assert runs_dir() == tmp_path / "proj" / ".strands-viz" / "runs"


def test_empty_env_var_means_the_default(monkeypatch):
    monkeypatch.setenv("STRANDS_VIZ_DIR", "")
    assert runs_dir() == Path(".strands-viz/runs")


def test_trailing_slash_is_ignored(tmp_path):
    assert runs_dir(f"{tmp_path}/.strands-viz/") == tmp_path / ".strands-viz" / "runs"
    assert runs_dir(f"{tmp_path}/") == tmp_path / ".strands-viz" / "runs"
