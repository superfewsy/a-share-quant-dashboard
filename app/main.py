from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette import status

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.services.bootstrap import ensure_initial_admin
from app.web.router import router as web_router


logger = structlog.get_logger(__name__)


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        debug=settings.app_debug,
        version="0.1.0",
        docs_url="/docs" if settings.app_debug else None,
        redoc_url="/redoc" if settings.app_debug else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Admin-Secret"],
    )

    @app.on_event("startup")
    def startup() -> None:
        ensure_initial_admin()

    @app.exception_handler(Exception)
    async def friendly_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_request_exception",
            request_path=request.url.path,
            method=request.method,
            exception_class=exc.__class__.__name__,
            exception_message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "数据暂时不可用，请稍后再试"},
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    app.include_router(web_router)
    app.mount("/static", StaticFiles(directory="app/web/static"), name="static")
    return app


app = create_app()
