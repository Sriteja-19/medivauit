from contextlib import asynccontextmanager
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException
from starlette.responses import Response

from app.api.v1.router import router
from app.core.config import Settings
from app.core.exceptions import error_response
from app.core.logging import log_request, request_logger
from app.database import build_engine
from app.schemas.health import Root


def create_app(settings: Settings) -> FastAPI:
    dev = settings.app_env == "development"

    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = build_engine(settings)
        try:
            yield
        finally:
            if app.state.engine is not None:
                app.state.engine.dispose()

    api = FastAPI(
        lifespan=lifespan,
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if dev else None,
        redoc_url="/redoc" if dev else None,
        openapi_url="/openapi.json" if dev else None,
        debug=False,  # Never serve a traceback, even during local debugging.
    )
    api.state.settings = settings
    logger = request_logger(settings.log_level)

    @api.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> Response:
        return error_response(request, exc.status_code, exc.headers)

    @api.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> Response:
        return error_response(request, 422)

    @api.middleware("http")
    async def contain_errors(request: Request, call_next) -> Response:
        try:
            return await call_next(request)
        except Exception:
            return error_response(request, 500)

    api.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["X-MediVault-CSRF", "Content-Type", "If-Match", "Idempotency-Key"],
        allow_credentials=True,
        expose_headers=["X-Request-ID"],
    )

    @api.middleware("http")
    async def correlate(request: Request, call_next) -> Response:
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        if request.url.path.startswith(
            (
                settings.api_v1_prefix + "/auth/",
                settings.api_v1_prefix + "/patients/",
                settings.api_v1_prefix + "/admin/",
                settings.api_v1_prefix + "/emergency/",
                settings.api_v1_prefix + "/subscriptions",
                settings.api_v1_prefix + "/insurance",
                settings.api_v1_prefix + "/notifications",
                settings.api_v1_prefix + "/donation-preference",
                settings.api_v1_prefix + "/records",
                settings.api_v1_prefix + "/consents",
                settings.api_v1_prefix + "/caregivers",
                settings.api_v1_prefix + "/hospitals",
            )
        ):
            response.headers["Cache-Control"] = "no-store"
        log_request(logger, request.state.request_id, response.status_code)
        return response

    @api.get("/")
    async def root() -> Root:
        return Root(application=settings.app_name, version=settings.app_version)

    api.include_router(router, prefix=settings.api_v1_prefix)
    return api


app = create_app(Settings())

if __name__ == "__main__":
    config = app.state.settings
    uvicorn.run(
        app,
        host=config.backend_host,
        port=config.backend_port,
        access_log=False,
        log_level=config.log_level.lower(),
    )
