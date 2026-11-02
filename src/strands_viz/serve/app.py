from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from .api import health, runs, stream
from .api.errors import ERROR_HANDLERS
from .models.settings import ServeSettings
from .repository.run_repository import RunRepository

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]


def create_app(
    repository: RunRepository, settings: ServeSettings | None = None, cors_origins: list[str] | None = None
) -> FastAPI:
    """Build the API that serves the runs in `repository`. It serves the API only, not the web UI.

    Only requests whose `Host` header is `localhost` or `127.0.0.1` are accepted. The API has no
    authentication, and a web page could otherwise reach it from the browser through DNS rebinding
    (a name that first resolves to the page's server, then to 127.0.0.1).

    The interactive documentation is at `/api/docs` and the OpenAPI schema at `/api/openapi.json`,
    under `/api` so that a reverse proxy that forwards `/api/` serves them too.

    Args:
        repository: Where the runs come from.
        settings: When a run counts as abandoned, and how often a stream signals and looks. None means the defaults.
        cors_origins: Browser origins allowed to call the API from another origin. None allows none.

    Returns:
        The FastAPI app.
    """
    app = FastAPI(
        title="strands-viz",
        description="Recorded runs of Strands Graph and Swarm workflows.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        exception_handlers=ERROR_HANDLERS,
    )
    app.state.repository = repository
    app.state.settings = settings or ServeSettings()
    if cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET"], allow_headers=["*"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)  # added last: it runs first
    app.include_router(health.router)
    app.include_router(runs.router)
    app.include_router(stream.router)
    return app
