from fastapi import APIRouter

from ..models.runs import RunDetail, RunSummary
from .dependencies import RunDetailServiceDep, RunListServiceDep
from .responses import INVALID_RUN, NOT_FOUND

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("")
def list_runs(service: RunListServiceDep) -> list[RunSummary]:
    """The runs in the folder, newest first. A run file that cannot be read is left out and logged."""
    return service.list_runs()


@router.get("/{run_id}", responses={**NOT_FOUND, **INVALID_RUN})
def get_run(run_id: str, service: RunDetailServiceDep) -> RunDetail:
    """A run's summary and all its events. The error names an invalid line, e.g. `Run r1, line 6: ...`."""
    return service.get_run(run_id)
