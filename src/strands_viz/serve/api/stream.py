from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Header, Query
from fastapi.responses import StreamingResponse

from ..models.stream import StreamEnd
from .dependencies import RunStreamServiceDep
from .responses import EVENT_STREAM, NOT_FOUND

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("/{run_id}/stream", response_class=StreamingResponse, responses={**EVENT_STREAM, **NOT_FOUND})
async def stream_run(
    run_id: str,
    service: RunStreamServiceDep,
    from_seq: Annotated[int, Query(ge=0, description="The first event `seq` to send.")] = 0,
    last_event_id: Annotated[str | None, Header(description="Set by the browser when it reconnects.")] = None,
) -> StreamingResponse:
    """Replay a run, then follow it live, as Server-Sent Events.

    Each event message has `id` = its `seq`, so a client that reconnects with `Last-Event-ID`
    resumes after it. A final `end` message (`reason`: finished, stale or corrupt) tells the client
    to stop reconnecting. A comment line (`: keep-alive`) is sent when nothing has happened for a
    while, so that a proxy does not cut the idle connection.
    """
    if last_event_id is not None and last_event_id.isdigit():
        from_seq = max(from_seq, int(last_event_id) + 1)

    events = service.follow(run_id, from_seq)  # not found is raised here, before the response starts

    async def messages() -> AsyncIterator[str]:
        async for item in events:
            if item is None:
                yield ": keep-alive\n\n"
            elif isinstance(item, StreamEnd):
                yield f"event: end\ndata: {item.model_dump_json(exclude_none=True)}\n\n"
            else:
                yield f"id: {item.seq}\ndata: {item.model_dump_json()}\n\n"

    return StreamingResponse(
        messages(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
