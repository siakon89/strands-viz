from fastapi import APIRouter

from ..models.api import Health
from .dependencies import RepositoryDep

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def get_health(repository: RepositoryDep) -> Health:
    """Say that the server is up, and which folder it reads runs from."""
    return Health(ok=True, runs_dir=repository.location)
