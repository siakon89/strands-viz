from typing import Annotated

from fastapi import Depends, Request

from ..models.settings import ServeSettings
from ..repository.run_repository import RunRepository
from ..services.run_detail_service import RunDetailService
from ..services.run_list_service import RunListService
from ..services.run_stream_service import RunStreamService
from ..services.run_summarizer import RunSummarizer


def get_repository(request: Request) -> RunRepository:
    """The repository the app was created with."""
    return request.app.state.repository


def get_settings(request: Request) -> ServeSettings:
    """The settings the app was created with."""
    return request.app.state.settings


RepositoryDep = Annotated[RunRepository, Depends(get_repository)]
SettingsDep = Annotated[ServeSettings, Depends(get_settings)]


def get_run_list_service(repository: RepositoryDep, settings: SettingsDep) -> RunListService:
    return RunListService(repository, RunSummarizer(settings.stale_after))


def get_run_detail_service(repository: RepositoryDep, settings: SettingsDep) -> RunDetailService:
    return RunDetailService(repository, RunSummarizer(settings.stale_after))


def get_run_stream_service(repository: RepositoryDep, settings: SettingsDep) -> RunStreamService:
    return RunStreamService(repository, settings)


RunListServiceDep = Annotated[RunListService, Depends(get_run_list_service)]
RunDetailServiceDep = Annotated[RunDetailService, Depends(get_run_detail_service)]
RunStreamServiceDep = Annotated[RunStreamService, Depends(get_run_stream_service)]
