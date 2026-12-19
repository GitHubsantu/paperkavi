import secrets
import shutil
from collections import deque
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData, UploadFile
from starlette.middleware.base import RequestResponseEndpoint

from app.core.config import Settings
from app.db.engine import ready
from app.db.models import Order, Quote, Revision, Shop
from app.services import orders, shop, storage
from app.services.i18n import translate
from app.services.shop import Problem


def go(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


def fields(form: FormData) -> dict[str, str]:
    return {key: value for key, value in form.items() if isinstance(value, str) and key != "csrf"}


def mount_portal(
    app: FastAPI,
    engine: Engine,
    settings: Settings,
    owner: bool,
    head: str | None,
    templates: Jinja2Templates,
    origin: bool,
) -> None:
    from app.payments import providers
    from app.payments import routes as payment_routes

    adapters = providers.providers(settings)
    write = engine.execution_options(write=True)
    cookie = "__Host-pk_guest" if origin else "pk_owner" if owner else "pk_guest"
    cart = "/admin/walk-in" if owner else "/order"
    templates.env.filters["money"] = orders.money
    attempts: deque[int] = deque()
    active_uploads = 0

    def authorize_upload(key: str) -> None:
        with Session(engine) as db:
            shop.require(db, key, owner)
            shop.require_open(db, owner)

    def token(request: Request) -> str:
        return request.cookies.get(cookie, "")

    def holder(request: Request) -> str:
        return shop.digest(token(request))

    def set_cookie(response: Response, secret: str) -> Response:
        response.set_cookie(
            cookie,
            secret,
            secure=origin,
            httponly=True,
            samesite="strict",
            max_age=28800 if owner else 3600,
        )
        return response

    def view(
        request: Request, name: str, status: int = 200, secret: str | None = None, **context: Any
    ) -> Response:
        language = request.query_params.get("lang", request.cookies.get("pk_language", "en"))
        if owner or language not in {"en", "hi", "bn"}:
            language = "en"
        allowed = set()
        if owner and context.get("shop"):
            with Session(engine) as auth_db:
                allowed = shop.permissions(auth_db, holder(request))
        csrf = shop.digest("csrf:" + (secret or token(request)))
        result = templates.TemplateResponse(
            request=request,
            name=name + ".html",
            status_code=status,
            context={
                "language": language,
                "tr": lambda text: translate(text, language),
                "owner": owner,
                "allowed": allowed,
                "csrf": csrf,
                "cart": cart,
                "labels": shop.SERVICES,
                **context,
            },
        )

        if not owner and "lang" in request.query_params:
            result.set_cookie(
                "pk_language", language, secure=origin, samesite="strict", httponly=True
            )
        return result

    @app.exception_handler(Problem)
    async def problem(request: Request, exc: Problem) -> Response:
        return view(request, "error", exc.status, message=exc.message)

    @app.exception_handler(SQLAlchemyError)
    @app.exception_handler(OSError)
    async def unavailable(request: Request, exc: Exception) -> Response:
        return view(
            request,
            "error",
            503,
            message="Storage is unavailable. Check the shop PC before retrying.",
        )

    @app.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        nonlocal active_uploads
        hostname = "localhost" if owner else "127.0.0.1"
        host = request.headers.get("host", "")
        if origin:
            shared = settings.origin_secret
            if (
                not shared
                or request.headers.getlist("host") != [settings.tunnel_host]
                or len(request.headers.getlist("x-pk-origin")) != 1
                or not secrets.compare_digest(
                    request.headers["x-pk-origin"].encode(), shared.get_secret_value().encode()
                )
            ):
                return Response(status_code=403)
            expected = "https://" + str(settings.public_host)
        elif host not in {hostname, f"{hostname}:{request.scope['server'][1]}"}:
            return Response(status_code=400)
        else:
            expected = "http://" + host
        if request.method == "POST":
            if not owner and request.url.path in (
                "/api/v1/webhooks/payu",
                "/api/v1/webhooks/razorpay",
            ):
                length = request.headers.get("content-length", "")
                if (
                    not length.isascii()
                    or not length.isdigit()
                    or len(length) > 6
                    or int(length) > 65536
                    or "transfer-encoding" in request.headers
                ):
                    return JSONResponse({"error": "invalid_size"}, 413)
                return await call_next(request)
            if request.headers.getlist("origin") != [expected]:
                return Response(status_code=403)
            upload = request.url.path == "/uploads"
            length = request.headers.get("content-length", "")
            if (
                not length.isascii()
                or not length.isdigit()
                or len(length) > 10
                or "transfer-encoding" in request.headers
            ):
                return Response(status_code=411)
            if int(length) > (100_100_000 if upload else 16384):
                return view(request, "error", 413, message="Request too large.")
            if upload:
                if active_uploads >= 2:
                    return view(
                        request,
                        "error",
                        429,
                        message="Please retry after the current uploads finish.",
                    )
                active_uploads += 1
                try:
                    return await call_next(request)
                finally:
                    active_uploads -= 1
            if request.url.path in ("/login", "/setup"):
                while attempts and attempts[0] <= shop.now() - 60:
                    attempts.popleft()
                if len(attempts) >= 6:
                    return view(
                        request, "error", 429, message="Please wait one minute before trying again."
                    )
                attempts.append(shop.now())
        return await call_next(request)

    async def posted(request: Request) -> AsyncIterator[FormData]:
        if not token(request):
            raise Problem("Session missing. Please start again.", 403)
        upload = request.url.path == "/uploads"
        if upload:
            await run_in_threadpool(authorize_upload, holder(request))
        async with request.form(
            max_files=10 if upload else 0, max_fields=32, max_part_size=16384
        ) as form:
            if not secrets.compare_digest(
                str(form.get("csrf", "")).encode(), shop.digest("csrf:" + token(request)).encode()
            ):
                raise Problem("Refresh the form and try again.", 403)
            if any(len(form.getlist(key)) != 1 for key in form if key != "file"):
                raise Problem("Duplicate form fields.", 422)
            yield form

    Form = Annotated[FormData, Depends(posted)]
    from app.editor import mount_editor

    mount_editor(app, engine, settings, owner, view, holder, posted)
    payment_routes.mount(app, engine, settings, owner, view, holder, posted, adapters)

    @app.get("/")
    def home(request: Request) -> Response:
        if not ready(engine, head):
            return view(request, "closed", 503, available=False)
        with Session(engine) as db:
            current = db.get(Shop, 1)
            if owner:
                if current is None:
                    return go("/setup")
                return go("/admin" if shop.valid(db, holder(request), True) else "/login")
            if not shop.is_open(current):
                return view(request, "closed", available=True, shop=current)
            return view(request, "store", shop=current, rates=shop.rates(db))

    @app.get(cart)
    def basket(request: Request) -> Response:
        with Session(write) as db, db.begin():
            current = shop.require_open(db, owner)
            secret = token(request)
            if not shop.valid(db, holder(request), owner):
                if owner:
                    raise Problem("Sign in to enter a walk-in order.", 401)
                secret = shop.create_login(db, False)
            if owner:
                shop.require(db, holder(request), True)
            response = view(
                request,
                "cart",
                secret=secret,
                shop=current,
                rates=shop.rates(db),
                office=settings.soffice is not None and settings.soffice.is_file(),
                items=orders.draft(db, shop.digest(secret)),
            )
            return set_cookie(response, secret)

    @app.post("/uploads")
    def upload(request: Request, form: Form) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            shop.require_open(db, owner)
        if set(form) != {"file", "csrf"}:
            raise Problem("Select one or more files.", 422)
        sources = [
            (value.file, Path(value.filename or "").suffix.lower())
            for value in form.getlist("file")
            if isinstance(value, UploadFile)
        ]
        storage.store(engine, settings, holder(request), owner, sources)
        return go(cart)

    @app.post("/remove")
    def remove(request: Request, form: Form) -> Response:
        key = fields(form).get("revision", "")
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), owner)
            item = db.get(Revision, key)
            if not item or item.holder != holder(request) or item.submitted or item.archived:
                raise Problem()
            orders.invalidate(db, holder(request))
            revisions = [item, *orders.lineage(db, item)]
            keys = [r.id for r in revisions]
            for revision in revisions:
                db.delete(revision)
        for identity in keys:
            shutil.rmtree(storage.folder(settings, identity), ignore_errors=True)
        return go(cart)

    @app.get("/preview/{key}")
    def preview(request: Request, key: str) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = db.get(Revision, key)
            if not item or item.holder != holder(request) or item.submitted or item.archived:
                raise Problem()
            return FileResponse(storage.media(settings, key), media_type="image/jpeg")

    @app.post("/quote")
    def calculate(request: Request, form: Form) -> Response:
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), owner)
            quote, lines = orders.quote(db, holder(request), owner, fields(form))
            return view(request, "quote", quote=quote, lines=lines, shop=db.get(Shop, 1))

    @app.post("/orders")
    def place(request: Request, form: Form) -> Response:
        data = fields(form)
        if set(data) != {"quote", "method"}:
            raise Problem("Review the price and payment method.", 422)
        with Session(write) as db, db.begin():
            shop.require(db, holder(request), owner)
            order, tracking = orders.submit(
                db, holder(request), owner, data["quote"], data["method"]
            )
            return go("/admin/orders/" + order.id if owner else "/track/" + tracking)

    if owner:
        from app.admin import mount_admin

        mount_admin(app, engine, settings, view, holder, set_cookie, posted)
    else:

        @app.get("/api/v1/shop")
        def availability() -> dict[str, Any]:
            with Session(engine) as db:
                current = db.get(Shop, 1)
                return {
                    "open": shop.is_open(current),
                    "name": current.name if current else None,
                    "hours": [current.opens, current.closes] if current else [],
                    "rates_paise": {key: s.rate for key, s in shop.rates(db).items()},
                }

        @app.get("/track/{tracking}")
        def track(request: Request, tracking: str) -> Response:
            with Session(engine) as db:
                order = db.scalar(
                    select(Order).where(
                        Order.tracking == shop.digest(tracking), Order.expires > shop.now()
                    )
                )
                if not order or order.walk_in:
                    raise Problem()
                return view(
                    request,
                    "detail",
                    order=order,
                    tracking=tracking,
                    adapters=list(adapters)
                    if shop.valid(db, holder(request), False)
                    and db.get_one(Quote, order.quote_id).holder == holder(request)
                    else [],
                    qr_enabled=bool(settings.upi_address),
                    **payment_routes.context(db, order),
                    collected_ready=orders.ready_for_pickup(db, order),
                    quote=db.get(Quote, order.quote_id),
                    lines=orders.lines_for(db, order.quote_id),
                    shop=db.get(Shop, 1),
                )
