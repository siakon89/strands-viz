import json

import pytest
from run_files import node_finished

from strands_viz.serve.errors import CorruptRunError
from strands_viz.serve.models.events import NodeFinished
from strands_viz.serve.repository.event_decoder import decode_event


def line(**changes) -> bytes:
    event = json.loads(node_finished("r1", "a").model_dump_json()) | changes
    return json.dumps({k: v for k, v in event.items() if v is not ...}).encode()


def test_a_line_is_decoded_as_the_event_its_type_names():
    event = decode_event(line(), "r1", "line 1")

    assert isinstance(event, NodeFinished)
    assert (event.run_id, event.node_id, event.output) == ("r1", "a", "done")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"not json", "Invalid JSON"),
        (b"[]", "Input should be"),
        (line(status="done"), "status: Input should be"),
        (line(type="node_cancelled"), "Input tag 'node_cancelled' found using 'type'"),
        (line(unknown=1), "unknown: Extra inputs are not permitted"),
        (line(run_id=""), "run_id: String should have at least 1 character"),
        (line(usage={"totalTokens": "many"}), "usage.totalTokens: Input should be a valid integer"),
    ],
)
def test_an_invalid_line_names_the_run_the_place_and_the_problem(content, reason):
    with pytest.raises(CorruptRunError) as error:
        decode_event(content, "r1", "line 4")

    assert str(error.value).startswith("Run r1, line 4: ")
    assert reason in str(error.value)


def test_a_missing_field_is_named():
    event = json.loads(line())
    del event["node_id"]

    with pytest.raises(CorruptRunError, match="node_id: Field required"):
        decode_event(json.dumps(event).encode(), "r1", "line 1")
