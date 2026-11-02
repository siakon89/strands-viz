import logging
import os

import pytest
from run_files import write_run

from strands_viz.serve.errors import RunNotFoundError
from strands_viz.serve.repository.run_files import RunFiles
from strands_viz.storage import runs_dir


def test_the_folder_is_where_the_plugin_writes(tmp_path):
    files = RunFiles(tmp_path)

    assert files.directory == tmp_path / ".strands-viz" / "runs"
    assert files.location == str(files.directory.resolve())


@pytest.mark.parametrize("env", [None, "", "{tmp}/from-env", "{tmp}/from-env/.strands-viz", "~/from-env", "{tmp}/slash/"])
@pytest.mark.parametrize(
    "root",
    [None, "", "proj", ".strands-viz", "proj/.strands-viz", "{tmp}/proj", "{tmp}/proj/", "{tmp}/proj/.strands-viz/", "~/proj", "~/proj/.strands-viz"],
)
def test_the_viewer_and_the_plugin_resolve_the_same_folder(tmp_path, monkeypatch, root, env):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("STRANDS_VIZ_DIR", raising=False)
    if env is not None:
        monkeypatch.setenv("STRANDS_VIZ_DIR", env.format(tmp=tmp_path))
    root = root.format(tmp=tmp_path) if root else root

    assert RunFiles(root).directory == runs_dir(root)


def test_path_of_an_existing_run(tmp_path):
    written = write_run(tmp_path, "r1")

    assert RunFiles(tmp_path).path("r1") == written


@pytest.mark.parametrize("run_id", ["missing", "../secret", "..", "a/b", "", "r1\n", "r 1"])
def test_path_of_a_run_that_does_not_exist_or_escapes_the_folder_is_not_found(tmp_path, run_id):
    write_run(tmp_path, "r1")
    (runs_dir(tmp_path).parent / "secret.jsonl").write_text("{}\n")  # what "../secret" would reach

    with pytest.raises(RunNotFoundError, match="Run not found"):
        RunFiles(tmp_path).path(run_id)


def test_run_ids_are_listed_by_name(tmp_path):
    for run_id in ("b", "a", "c"):
        write_run(tmp_path, run_id)
    (runs_dir(tmp_path) / "notes.txt").write_text("not a run file")

    assert RunFiles(tmp_path).run_ids() == ["a", "b", "c"]


def test_run_ids_without_a_folder(tmp_path):
    assert RunFiles(tmp_path / "nothing").run_ids() == []


def test_a_file_whose_name_is_not_a_run_id_is_left_out_and_logged(tmp_path, caplog):
    write_run(tmp_path, "good")
    (runs_dir(tmp_path) / "my run.jsonl").write_text("")

    with caplog.at_level(logging.WARNING):
        ids = RunFiles(tmp_path).run_ids()

    assert ids == ["good"]
    assert "skipping run file my run.jsonl: the file name is not a valid run id" in caplog.text


def test_modified_at_is_the_files_mtime(tmp_path):
    path = write_run(tmp_path, "r1")
    os.utime(path, (1_000_000, 1_000_000))

    assert RunFiles(tmp_path).modified_at("r1") == 1_000_000


def test_modified_at_of_a_run_that_does_not_exist_is_not_found(tmp_path):
    with pytest.raises(RunNotFoundError):
        RunFiles(tmp_path).modified_at("missing")
