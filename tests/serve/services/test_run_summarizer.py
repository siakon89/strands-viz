import time

import pytest
from serve_fakes import node_started, run_events, run_finished

from strands_viz.serve.errors import CorruptRunError
from strands_viz.serve.models.runs import RunSummary
from strands_viz.serve.services.run_summarizer import RunSummarizer


def summarize(events, stale_after=300.0, modified_at=None, run_id="r1"):
    modified_at = time.time() if modified_at is None else modified_at
    return RunSummarizer(stale_after).summarize(run_id, events[0], events[-1], modified_at)


def test_a_finished_run_has_the_totals_of_its_run_finished():
    summary = summarize(run_events("r1", ts=100.0))

    assert summary == RunSummary(
        run_id="r1", pattern="graph", status="completed", started_at=100.0, ended_at=105.0,
        duration_ms=5000, node_count=2, total_tokens=42,
    )  # fmt: skip


@pytest.mark.parametrize("status", ["completed", "failed", "interrupted"])
def test_a_finished_run_has_the_status_of_its_run_finished(status):
    events = run_events("r1", finish=False)
    events.append(run_finished("r1", len(events), status=status))

    assert summarize(events).status == status


def test_an_unfinished_run_that_was_written_to_recently_is_running():
    summary = summarize(run_events("r1", finish=False))

    assert (summary.status, summary.ended_at, summary.duration_ms, summary.total_tokens) == ("running", None, None, None)


def test_an_unfinished_run_that_was_not_written_to_for_stale_after_is_incomplete():
    events = run_events("r1", finish=False)

    assert summarize(events, stale_after=300, modified_at=time.time() - 301).status == "incomplete"
    assert summarize(events, stale_after=300, modified_at=time.time() - 299).status == "running"


def test_a_finished_run_is_never_incomplete():
    assert summarize(run_events("r1"), stale_after=300, modified_at=0).status == "completed"


def test_the_pattern_and_the_node_count_come_from_run_started():
    summary = summarize(run_events("r1", nodes=("a", "b", "c"), pattern="swarm"))

    assert (summary.pattern, summary.node_count) == ("swarm", 3)


def test_the_run_id_is_the_one_given_not_the_one_in_the_events():
    assert summarize(run_events("original"), run_id="renamed").run_id == "renamed"


def test_a_run_that_does_not_start_with_run_started_is_corrupt():
    events = [node_started("r1", "a", 0)]

    with pytest.raises(CorruptRunError, match="Run r1, line 1: expected run_started, found node_started"):
        summarize(events)
