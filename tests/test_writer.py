import json
import stat
import threading

import pytest

from strands_viz.models.events import NodeStarted, ToolFinished, ToolStarted
from strands_viz.writer import RunWriter


def lines(writer: RunWriter) -> list[dict]:
    return [json.loads(line) for line in writer.path.read_text().splitlines()]


def test_events_are_numbered_in_write_order(tmp_path):
    writer = RunWriter(tmp_path, run_id="r")
    first, second = (
        NodeStarted(run_id="r", node_id="a", input=None),
        NodeStarted(run_id="r", node_id="b", input=None),
    )

    writer.write(first)
    writer.write(second)

    assert (first.seq, second.seq) == (0, 1)
    assert [(e["seq"], e["node_id"]) for e in lines(writer)] == [(0, "a"), (1, "b")]


def test_events_after_close_are_dropped(tmp_path):
    writer = RunWriter(tmp_path, run_id="r")
    writer.write(NodeStarted(run_id="r", node_id="a", input=None))
    writer.close()

    writer.write(NodeStarted(run_id="r", node_id="b", input=None))
    writer.close()  # a second close is harmless

    assert [e["node_id"] for e in lines(writer)] == ["a"]


def test_values_that_are_not_json_are_written_as_their_str(tmp_path):
    class Odd:
        def __str__(self) -> str:
            return "odd-value"

    writer = RunWriter(tmp_path, run_id="r")
    writer.write(
        ToolStarted(
            run_id="r", node_id="a", tool_use_id="t", tool_name="x", input={"v": Odd()}
        )
    )

    assert lines(writer)[0]["input"] == {"v": "odd-value"}


def test_an_event_that_cannot_be_encoded_takes_no_number(tmp_path):
    circular: dict = {}
    circular["self"] = circular
    writer = RunWriter(tmp_path, run_id="r")

    with pytest.raises(ValueError, match="Circular reference"):
        writer.write(
            ToolStarted(
                run_id="r", node_id="a", tool_use_id="t", tool_name="x", input=circular
            )
        )
    writer.write(NodeStarted(run_id="r", node_id="b", input=None))

    assert [(e["seq"], e["node_id"]) for e in lines(writer)] == [(0, "b")]


def test_concurrent_writes_give_whole_lines_and_unique_numbers(tmp_path):
    writer = RunWriter(tmp_path, run_id="r")

    def write_many(thread: int) -> None:
        for i in range(200):
            writer.write(
                NodeStarted(run_id="r", node_id=f"{thread}-{i}", input="x" * 500)
            )

    threads = [threading.Thread(target=write_many, args=(t,)) for t in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    events = lines(writer)  # json.loads fails on an interleaved line
    assert [e["seq"] for e in events] == list(range(1600))
    assert len({e["node_id"] for e in events}) == 1600
    assert [e["ts"] for e in events] == sorted(
        e["ts"] for e in events
    )  # time order is write order


@pytest.mark.parametrize(
    "event",
    [
        NodeStarted(node_id="a", input=None),
        NodeStarted(run_id="another-run", node_id="a", input=None),
    ],
    ids=["no session", "another run"],
)
def test_an_event_from_outside_the_runs_session_is_refused(tmp_path, event):
    writer = RunWriter(tmp_path, run_id="r")

    with pytest.raises(ValueError, match="cannot be written to run 'r'"):
        writer.write(event)

    assert lines(writer) == []


def test_an_existing_run_file_is_never_appended_to(tmp_path):
    RunWriter(tmp_path, run_id="r").close()

    with pytest.raises(FileExistsError):
        RunWriter(tmp_path, run_id="r")


def test_folders_and_run_files_are_private_to_the_user(tmp_path):
    loose = tmp_path / ".strands-viz"
    loose.mkdir(mode=0o755)
    loose.chmod(0o755)

    writer = RunWriter(tmp_path, run_id="r")

    assert stat.S_IMODE(loose.stat().st_mode) == 0o700
    assert stat.S_IMODE(writer.path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(writer.path.stat().st_mode) == 0o600


def test_run_folder_is_kept_out_of_git(tmp_path):
    RunWriter(tmp_path, run_id="r")

    assert (tmp_path / ".strands-viz" / ".gitignore").read_text() == "*\n"


def test_an_existing_gitignore_is_left_alone(tmp_path):
    gitignore = tmp_path / ".strands-viz" / ".gitignore"
    gitignore.parent.mkdir()
    gitignore.write_text("runs/\n")

    RunWriter(tmp_path, run_id="r")

    assert gitignore.read_text() == "runs/\n"


def test_long_text_is_cut_at_any_depth(tmp_path):
    writer = RunWriter(tmp_path, run_id="r", max_chars=5)

    writer.write(
        ToolStarted(
            run_id="r",
            node_id="a",
            tool_use_id="t",
            tool_name="x",
            input={"q": ["abcdefgh", "ok"]},
        )
    )

    (event,) = lines(writer)
    assert event["input"] == {"q": ["abcde... [truncated 3 chars]", "ok"]}
    assert (event["node_id"], event["run_id"]) == ("a", "r")


def test_without_max_chars_nothing_is_cut(tmp_path):
    writer = RunWriter(tmp_path, run_id="r")

    writer.write(NodeStarted(run_id="r", node_id="a", input="x" * 100_000))

    assert lines(writer)[0]["input"] == "x" * 100_000


def test_cut_and_uncut_lines_have_the_same_format(tmp_path):
    cut, uncut = (
        RunWriter(tmp_path, run_id="cut", max_chars=1000),
        RunWriter(tmp_path, run_id="uncut"),
    )
    for writer in (cut, uncut):
        writer.write(
            ToolStarted(
                run_id=writer.run_id,
                node_id="a",
                tool_use_id="t",
                tool_name="x",
                input={"v": "é"},
            )
        )

    assert (
        cut.path.read_text().replace('"cut"', '"uncut"').split('"ts"')[0]
        == uncut.path.read_text().split('"ts"')[0]
    )


def test_ids_types_and_statuses_are_never_cut(tmp_path):
    writer = RunWriter(tmp_path, run_id="a-long-run-id", max_chars=3)

    writer.write(
        ToolFinished(
            run_id="a-long-run-id",
            node_id="researcher",
            tool_use_id="tooluse-123",
            tool_name="lookup",
            status="error",
            duration_s=None,
            error="no network",
        )
    )

    (event,) = lines(writer)
    assert (event["type"], event["run_id"], event["node_id"], event["status"]) == (
        "tool_finished",
        "a-long-run-id",
        "researcher",
        "error",
    )
    assert (event["tool_use_id"], event["tool_name"]) == ("tooluse-123", "lookup")
    assert event["error"] == "no ... [truncated 7 chars]"
