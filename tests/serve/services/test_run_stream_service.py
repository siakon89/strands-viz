import asyncio
import time

import pytest
from serve_fakes import InMemoryRepository, run_events, run_finished

from strands_viz.serve.errors import CorruptRunError, RunNotFoundError
from strands_viz.serve.models.settings import ServeSettings
from strands_viz.serve.models.stream import StreamEnd
from strands_viz.serve.services.run_stream_service import RunStreamService


def service_over(repository, **settings):
    return RunStreamService(repository, ServeSettings(poll_s=0.01, **settings))


def collect(service, run_id, from_seq=0):
    async def run():
        return [item async for item in service.follow(run_id, from_seq)]

    return asyncio.run(asyncio.wait_for(run(), timeout=5))  # a stream that does not end fails by timeout


def test_a_finished_run_is_replayed_and_ends_as_finished():
    repository = InMemoryRepository()
    events = run_events("r1")
    repository.add("r1", events)

    items = collect(service_over(repository), "r1")

    assert items == [*events, StreamEnd(reason="finished")]


def test_the_replay_starts_at_from_seq():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1"))

    items = collect(service_over(repository), "r1", from_seq=4)

    assert [i.seq for i in items[:-1]] == [4, 5]
    assert items[-1] == StreamEnd(reason="finished")


def test_a_run_that_finished_before_from_seq_still_ends_as_finished():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1"))

    assert collect(service_over(repository), "r1", from_seq=100) == [StreamEnd(reason="finished")]


def test_events_written_while_following_are_picked_up():
    repository = InMemoryRepository()
    events = run_events("r1", finish=False)
    repository.add("r1", events)
    service = service_over(repository)

    async def scenario():
        async def finish_later():
            await asyncio.sleep(0.1)
            repository.runs["r1"].append(run_finished("r1", seq=len(events)))

        task = asyncio.create_task(finish_later())
        items = [item async for item in service.follow("r1")]
        await task
        return items

    items = asyncio.run(asyncio.wait_for(scenario(), timeout=5))

    assert [i.type for i in items[-2:-1]] == ["run_finished"]
    assert items[-1] == StreamEnd(reason="finished")
    assert len(items) == len(events) + 2


def test_a_run_that_stops_being_written_to_ends_as_stale():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1", finish=False))

    items = collect(service_over(repository, stale_after=0.2), "r1")

    assert items[-1] == StreamEnd(reason="stale")
    assert len(items) == 6


def test_a_run_abandoned_long_ago_ends_right_after_the_replay():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1", finish=False), modified_at=time.time() - 3600)
    started = time.monotonic()

    items = collect(service_over(repository, stale_after=300), "r1")

    assert items[-1] == StreamEnd(reason="stale")
    assert time.monotonic() - started < 2


def test_silence_is_signalled_with_none_but_only_after_keepalive_s():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1", finish=False))

    items = collect(service_over(repository, stale_after=0.6, keepalive_s=0.1), "r1")

    assert None in items
    assert items.index(None) == 5  # after the 5 replayed events, not before
    assert items[-1] == StreamEnd(reason="stale")


def test_a_replay_is_not_interrupted_by_signals():
    repository = InMemoryRepository()
    repository.add("r1", run_events("r1"))

    assert None not in collect(service_over(repository, keepalive_s=0), "r1")


def test_an_invalid_event_ends_the_stream_as_corrupt_after_the_valid_ones():
    repository = InMemoryRepository()
    events = run_events("r1", finish=False)
    repository.add("r1", [*events, CorruptRunError("Run r1, line 6: bad"), run_finished("r1", 6)])

    items = collect(service_over(repository), "r1")

    assert items[:-1] == events
    assert items[-1] == StreamEnd(reason="corrupt", detail="Run r1, line 6: bad")


def test_a_run_that_does_not_exist_is_not_found_when_following_is_asked_for_not_when_iterating():
    with pytest.raises(RunNotFoundError):
        service_over(InMemoryRepository()).follow("missing")
