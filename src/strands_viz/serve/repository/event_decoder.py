from pydantic import TypeAdapter, ValidationError

from ..errors import CorruptRunError
from ..models.events import RunEvent

EVENT = TypeAdapter(RunEvent)


def decode_event(line: bytes, run_id: str, where: str) -> RunEvent:
    """Turn one line of a run file into the event model its `type` names.

    Args:
        line: The JSON line.
        run_id: The run whose file it is, for the error message.
        where: Which line it is, for the error message, e.g. "line 3" or "last line".

    Returns:
        The event.

    Raises:
        CorruptRunError: The line is not valid JSON, or not a valid event.
    """
    try:
        return EVENT.validate_json(line)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        reason = f"{location}: {first['msg']}" if location else first["msg"]
        raise CorruptRunError(f"Run {run_id}, {where}: {reason}") from error
