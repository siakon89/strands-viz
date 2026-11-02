import logging
import time

from serve_fakes import InMemoryRepository, node_started, run_events

from strands_viz.serve.errors import CorruptRunError
from strands_viz.serve.services.run_list_service import RunListService
from strands_viz.serve.services.run_summarizer import RunSummarizer


def service_over(repository, stale_after=300.0):
    return RunListService(repository, RunSummarizer(stale_after))


def test_runs_are_listed_newest_first():
    repository = InMemoryRepository()
    repository.add("old", run_events("old", ts=1.0))
    repository.add("new", run_events("new", ts=3.0))
    repository.add("middle", run_events("middle", ts=2.0))

    assert [r.run_id for r in service_over(repository).list_runs()] == ["new", "middle", "old"]


def test_runs_that_started_together_are_ordered_by_id_newest_first():
    repository = InMemoryRepository()
    for run_id in ("a", "c", "b"):
        repository.add(run_id, run_events(run_id, ts=1.0))

    assert [r.run_id for r in service_over(repository).list_runs()] == ["c", "b", "a"]


def test_a_summary_is_made_for_each_run():
    repository = InMemoryRepository()
    repository.add("done", run_events("done", ts=1.0))
    repository.add("going", run_events("going", ts=2.0, finish=False))

    going, done = service_over(repository).list_runs()

    assert (going.run_id, going.status) == ("going", "running")
    assert (done.run_id, done.status, done.total_tokens) == ("done", "completed", 42)


def test_the_stale_after_setting_decides_when_an_unfinished_run_is_incomplete():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1", finish=False), modified_at=time.time() - 10)

    assert service_over(repository, stale_after=300).list_runs()[0].status == "running"
    assert service_over(repository, stale_after=5).list_runs()[0].status == "incomplete"


def test_no_runs():
    assert service_over(InMemoryRepository()).list_runs() == []


def test_a_run_that_cannot_be_read_is_left_out_and_logged_and_the_rest_is_listed(caplog):
    repository = InMemoryRepository()
    repository.add("good", run_events("good"))
    repository.add("corrupt", [CorruptRunError("Run corrupt, line 1: bad")])
    repository.add("not-started", [node_started("not-started", "a", 0)])
    repository.add("private", run_events("private"))
    repository.unreadable.add("private")
    repository.ghosts.append("gone")

    with caplog.at_level(logging.WARNING):
        listed = service_over(repository).list_runs()

    assert [r.run_id for r in listed] == ["good"]
    for expected in ("Run corrupt, line 1: bad", "expected run_started", "Permission denied", "Run not found: gone"):
        assert expected in caplog.text
    assert len(caplog.records) == 4


def test_a_run_nothing_was_written_to_yet_is_left_out_silently(caplog):
    repository = InMemoryRepository()
    repository.add("starting", [])

    with caplog.at_level(logging.WARNING):
        assert service_over(repository).list_runs() == []

    assert caplog.text == ""
