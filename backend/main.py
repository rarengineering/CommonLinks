"""Application factory.

Start with:  uvicorn backend.main:create_app --factory
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from backend.api import v1
from backend.core.config import Settings
from backend.core.database import create_db_engine, init_db
from backend.core.link_store import LinkNotFoundError, LinkStore, LinkStoreError
from backend.core.logo_storage import LogoStorage

logger = logging.getLogger("commonlinks")


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        settings = Settings()  # values come from env / .env

    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(name)s: %(message)s")
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    engine = create_db_engine(settings)
    init_db(engine)

    # The Swagger UI loads its scripts from a CDN, which the production server
    # cannot reach. Production therefore sets API_DOCS=false.
    app = FastAPI(
        title="CommonLinks",
        version="1.0.0",
        docs_url="/api/docs" if settings.api_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.api_docs else None,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.link_store = LinkStore(settings.links_file)
    app.state.logo_storage = LogoStorage(settings.logos_dir)

    app.include_router(v1.router)
    app.add_exception_handler(LinkNotFoundError, _link_not_found)
    app.add_exception_handler(LinkStoreError, _link_store_error)
    return app


async def _link_not_found(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Link nicht gefunden"}
    )


async def _link_store_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("Cannot read links file: %s", error)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Links konnten nicht gelesen werden"},
    )
