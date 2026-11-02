from typing import Any

from ..models.api import ErrorResponse

Responses = dict[int | str, dict[str, Any]]
NOT_FOUND: Responses = {404: {"model": ErrorResponse, "description": "There is no such run."}}
INVALID_RUN: Responses = {
    422: {"model": ErrorResponse, "description": "The run file has a line that is not a valid event."}
}
EVENT_STREAM: Responses = {200: {"description": "Server-Sent Events.", "content": {"text/event-stream": {}}}}
