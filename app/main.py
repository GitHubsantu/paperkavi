import re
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


def create_origin(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    for host in [config.public_host, config.tunnel_host]:
        if (
            not host
            or len(host) > 253
            or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", host)
        ):
            raise ValueError("Configure valid public and tunnel hostnames")
    if (
        config.public_host == config.tunnel_host
        or not config.origin_secret
        or not re.fullmatch("[a-f0-9]{64}", config.origin_secret.get_secret_value())
    ):
        raise ValueError("Configure distinct hosts and a private origin secret")
    return create_app(config, origin=True)


def create_app(
    settings: Settings | None = None, *, owner: bool = False, origin: bool = False
) -> FastAPI:
    config = settings or Settings()
    if origin and (
        owner or not config.tunnel_host or not config.origin_secret or not config.public_host
    ):
        raise ValueError("Invalid tunnel configuration")
    engine = connect(config)
    head = current_schema()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="PaperKavi", lifespan=lifespan, openapi_url=None)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[str(config.tunnel_host)] if origin else ["localhost", "127.0.0.1"],
    )
    app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

    mount_portal(app, engine, config, owner, head, templates, origin)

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
