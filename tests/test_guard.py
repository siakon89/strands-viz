import logging

import pytest

from strands_viz.guard import safe


class AfterNodeCallEvent:
    pass


class Recorder:
    @safe
    def on_node_end(self, event: AfterNodeCallEvent) -> None:
        raise KeyError("write")


def test_failure_is_logged_with_callback_event_and_traceback(caplog):
    with caplog.at_level(logging.ERROR, logger="strands_viz"):
        result = Recorder().on_node_end(AfterNodeCallEvent())

    assert result is None
    (record,) = caplog.records
    assert record.getMessage() == (
        "strands-viz: Recorder.on_node_end failed on AfterNodeCallEvent; this event is not recorded"
    )
    assert record.exc_info[0] is KeyError


def test_wrapped_callback_keeps_name_and_type_hints():
    assert Recorder.on_node_end.__name__ == "on_node_end"
    assert Recorder.on_node_end.__annotations__["event"] is AfterNodeCallEvent


def test_non_exception_errors_propagate():
    @safe
    def stop(event: object) -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        stop(object())
