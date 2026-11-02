from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from ..errors import CorruptRunError, RunNotFoundError
from ..models.api import ErrorResponse


async def run_not_found(request: Request, error: Exception) -> JSONResponse:
    """Answer 404 with the error's message."""
    return JSONResponse(status_code=404, content=ErrorResponse(detail=str(error)).model_dump())


async def corrupt_run(request: Request, error: Exception) -> JSONResponse:
    """Answer 422 with the error's message, which names the invalid line."""
    return JSONResponse(status_code=422, content=ErrorResponse(detail=str(error)).model_dump())


ERROR_HANDLERS: dict[int | type[Exception], Callable[[Request, Any], Coroutine[Any, Any, Response]]] = {RunNotFoundError: run_not_found, CorruptRunError: corrupt_run}
