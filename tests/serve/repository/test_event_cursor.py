import pytest
from run_files import node_finished, run_finished, write_run

from strands_viz.models.events import NodeStarted
from strands_viz.serve.errors import CorruptRunError
from strands_viz.serve.repository.event_cursor import EventCursor
from strands_viz.serve.repository.jsonl_file import JsonlFile


def cursor_for(path) -> EventCursor:
    return EventCursor(JsonlFile(path), path.stem)


def append(path, *lines: str) -> None:
    with open(path, "a") as f:
        f.write("".join(lines))


def types(events):
    return [e.type for e in events]


def test_the_first_poll_returns_everything_and_the_next_returns_nothing(tmp_path):
    path = write_run(tmp_path, "r1")
    cursor = cursor_for(path)

    first = cursor.poll()

    assert [e.seq for e in first] == list(range(len(first)))
    assert types(first)[0] == "run_started" and types(first)[-1] == "run_finished"
    assert cursor.poll() == []


def test_an_empty_file_has_no_events(tmp_path):
    path = tmp_path / "r1.jsonl"
    path.write_text("")

    assert cursor_for(path).poll() == []


def test_each_poll_returns_only_what_was_written_since_the_last(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    cursor = cursor_for(path)
    seen = len(cursor.poll())

    append(path, NodeStarted(run_id="r1", seq=seen, node_id="c", input=None).model_dump_json() + "\n")
    append(path, run_finished("r1", seq=seen + 1).model_dump_json() + "\n")

    assert [e.seq for e in cursor.poll()] == [seen, seen + 1]
    assert cursor.poll() == []


def test_a_line_still_being_written_waits_for_the_next_poll(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    cursor = cursor_for(path)
    seen = len(cursor.poll())
    line = run_finished("r1", seq=seen).model_dump_json() + "\n"

    append(path, line[:20])
    assert cursor.poll() == []
    append(path, line[20:])

    assert types(cursor.poll()) == ["run_finished"]


def test_valid_events_before_a_bad_line_come_first_and_the_next_poll_raises_naming_the_line(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    append(path, "{broken}\n", node_finished("r1", "z").model_dump_json() + "\n")
    cursor = cursor_for(path)

    assert len(cursor.poll()) == 5
    with pytest.raises(CorruptRunError, match="Run r1, line 6"):
        cursor.poll()
    with pytest.raises(CorruptRunError, match="Run r1, line 6"):  # it stays on the bad line
        cursor.poll()


def test_a_bad_first_line_raises_at_once(tmp_path):
    path = tmp_path / "r1.jsonl"
    path.write_text("{broken}\n")

    with pytest.raises(CorruptRunError, match="Run r1, line 1"):
        cursor_for(path).poll()


def test_line_numbers_continue_across_polls(tmp_path):
    path = write_run(tmp_path, "r1", finish=False)
    cursor = cursor_for(path)
    cursor.poll()
    append(path, "{broken}\n")

    with pytest.raises(CorruptRunError, match="Run r1, line 6"):
        cursor.poll()
