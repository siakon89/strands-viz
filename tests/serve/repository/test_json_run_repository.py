import os

import pytest
from run_files import write_run

from strands_viz.serve.errors import CorruptRunError, RunNotFoundError
from strands_viz.serve.models.events import RunFinished, RunStarted
from strands_viz.serve.repository.json_run_repository import JsonRunRepository
from strands_viz.storage import runs_dir


def test_location_is_the_runs_folder(tmp_path):
    assert JsonRunRepository(tmp_path).location == str(runs_dir(tmp_path).resolve())


def test_run_ids(tmp_path):
    write_run(tmp_path, "b")
    write_run(tmp_path, "a")

    assert JsonRunRepository(tmp_path).run_ids() == ["a", "b"]


def test_first_and_last_event(tmp_path):
    write_run(tmp_path, "r1")
    repository = JsonRunRepository(tmp_path)

    assert isinstance(repository.first_event("r1"), RunStarted)
    assert isinstance(repository.last_event("r1"), RunFinished)


def test_first_and_last_event_of_a_run_nothing_was_written_to(tmp_path):
    runs_dir(tmp_path).mkdir(parents=True)
    (runs_dir(tmp_path) / "r1.jsonl").write_text("")
    repository = JsonRunRepository(tmp_path)

    assert repository.first_event("r1") is None
    assert repository.last_event("r1") is None


def test_last_event_ignores_a_line_still_being_written(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    with open(path, "a") as f:
        f.write('{"type":"node_start')

    assert JsonRunRepository(tmp_path).last_event("r1").type == "node_finished"


def test_events_are_all_the_complete_events_in_order(tmp_path):
    path = write_run(tmp_path, "r1")
    with open(path, "a") as f:
        f.write('{"type":"node_start')

    events = JsonRunRepository(tmp_path).events("r1")

    assert [e.seq for e in events] == list(range(len(events)))
    assert len(events) == 6


def test_events_raise_at_the_bad_line_instead_of_returning_the_ones_before_it(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    with open(path, "a") as f:
        f.write("{broken}\n")

    with pytest.raises(CorruptRunError, match="Run r1, line 6"):
        JsonRunRepository(tmp_path).events("r1")


def test_a_bad_first_or_last_line_names_where(tmp_path):
    runs_dir(tmp_path).mkdir(parents=True)
    (runs_dir(tmp_path) / "r1.jsonl").write_text("{broken}\n")
    repository = JsonRunRepository(tmp_path)

    with pytest.raises(CorruptRunError, match="Run r1, line 1"):
        repository.first_event("r1")
    with pytest.raises(CorruptRunError, match="Run r1, last line"):
        repository.last_event("r1")


def test_modified_at(tmp_path):
    path = write_run(tmp_path, "r1")
    os.utime(path, (1_000_000, 1_000_000))

    assert JsonRunRepository(tmp_path).modified_at("r1") == 1_000_000


def test_the_cursor_follows_the_run(tmp_path):
    write_run(tmp_path, "r1")

    cursor = JsonRunRepository(tmp_path).cursor("r1")

    assert [e.seq for e in cursor.poll()] == list(range(6))
    assert cursor.poll() == []


@pytest.mark.parametrize("method", ["first_event", "last_event", "events", "modified_at", "cursor"])
@pytest.mark.parametrize("run_id", ["missing", "../secret", ".."])
def test_every_method_raises_not_found_for_a_run_that_does_not_exist(tmp_path, method, run_id):
    with pytest.raises(RunNotFoundError):
        getattr(JsonRunRepository(tmp_path), method)(run_id)  # a cursor raises when it is made, not when polled
