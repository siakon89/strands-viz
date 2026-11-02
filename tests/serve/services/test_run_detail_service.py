import time

import pytest
from serve_fakes import InMemoryRepository, run_events

from strands_viz.serve.errors import CorruptRunError, RunNotFoundError
from strands_viz.serve.services.run_detail_service import RunDetailService
from strands_viz.serve.services.run_summarizer import RunSummarizer


def service_over(repository, stale_after=300.0):
    return RunDetailService(repository, RunSummarizer(stale_after))


def test_a_run_is_its_summary_and_all_its_events():
    repository = InMemoryRepository()
    events = run_events("r1", ts=100.0)
    repository.add("r1", events)

    detail = service_over(repository).get_run("r1")

    assert detail.events == events
    assert (detail.summary.run_id, detail.summary.status, detail.summary.started_at) == ("r1", "completed", 100.0)
    assert detail.summary.total_tokens == 42


def test_an_unfinished_run_is_running_or_incomplete():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1", finish=False), modified_at=time.time() - 10)

    assert service_over(repository, stale_after=300).get_run("r1").summary.status == "running"
    assert service_over(repository, stale_after=5).get_run("r1").summary.status == "incomplete"


def test_a_run_that_does_not_exist_is_not_found():
    with pytest.raises(RunNotFoundError, match="Run not found: missing"):
        service_over(InMemoryRepository()).get_run("missing")


def test_a_run_nothing_was_written_to_yet_is_not_found():
    repository = InMemoryRepository()
    repository.add("r1", [])

    with pytest.raises(RunNotFoundError):
        service_over(repository).get_run("r1")


def test_an_invalid_event_is_an_error_not_a_shorter_run():
    repository = InMemoryRepository()
    repository.add("r1", [*run_events("r1", finish=False), CorruptRunError("Run r1, line 6: bad")])

    with pytest.raises(CorruptRunError, match="Run r1, line 6"):
        service_over(repository).get_run("r1")
