from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import ROOT, Settings
from app.db.engine import connect, current_schema, ready
from app.portal import mount_portal

templates = Jinja2Templates(directory=ROOT / "app/templates")


def create_owner(settings: Settings | None = None) -> FastAPI:
    return create_app(settings, owner=True)


def create_app(settings: Settings | None = None, *, owner: bool = False) -> FastAPI:
    config = settings or Settings()
    engine = connect(config)
    head = current_schema()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="PaperKavi", lifespan=lifespan, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

    mount_portal(app, engine, config, owner, head, templates)

    @app.middleware("http")
    async def headers(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        allow_payu = (
            " https://test.payu.in"
            if config.sandbox and not owner and request.url.path.endswith("/payments")
            else ""
        )
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "strict-origin",
                "Content-Security-Policy": (
                    "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
                    "base-uri 'none'; form-action 'self'" + allow_payu
                ),
            }
        )
        return response

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def readiness() -> JSONResponse:
        if not ready(engine, head):
            return JSONResponse({"status": "unavailable"}, 503)
        return JSONResponse({"status": "ready"})

    return app
