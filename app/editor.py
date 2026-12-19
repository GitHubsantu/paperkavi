import importlib.util
import json
import shutil
from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, Response
from pydantic import ValidationError
from sqlalchemy import Engine
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from app.core.config import Settings
from app.portal import fields, go
from app.processing.edit import Edit
from app.services import editing, orders, shop, storage
from app.services.shop import Problem


def mount_editor(
    app: FastAPI,
    engine: Engine,
    settings: Settings,
    owner: bool,
    view: Callable[..., Response],
    holder: Callable[[Request], str],
    posted: Callable[[Request], AsyncIterator[FormData]],
) -> None:
    Form = Annotated[FormData, Depends(posted)]

    @app.get("/edit/{key}")
    def editor(request: Request, key: str, number: int = 1) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            if not 1 <= number <= item.pages:
                raise Problem()
            peers = [
                (index, peer)
                for index, peer in enumerate(orders.draft(db, holder(request)), 1)
                if peer.id != key and (peer.kind == "pdf") == (item.kind == "pdf")
            ]
            return view(
                request,
                "edit",
                item=item,
                number=number,
                peers=peers,
                scan=importlib.util.find_spec("cv2") is not None,
                ocr=settings.tesseract is not None and settings.tesseract.is_file(),
                history=json.loads(item.sources),
                operation=json.loads(item.transformation),
            )

    @app.get("/previous/{key}/{parent}")
    def previous(request: Request, key: str, parent: str) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            if parent not in json.loads(item.sources):
                raise Problem()
            return FileResponse(storage.media(settings, parent), media_type="image/jpeg")

    @app.get("/pages/{key}/{number}")
    def preview(request: Request, key: str, number: int) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            db.expunge(item)
        return Response(editing.page(settings, item, number), media_type="image/jpeg")

    @app.get("/export/{key}")
    def export(request: Request, key: str) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            return FileResponse(
                storage.media(settings, key, True),
                media_type="application/octet-stream",
                filename=f"draft-{key[:8]}.{item.kind}",
            )

    @app.post("/edit/{key}")
    def apply(request: Request, key: str, form: Form) -> Response:
        try:
            opts = Edit.model_validate(fields(form))
        except ValidationError as exc:
            raise Problem("Check the edit settings and try again.", 422) from exc
        result = editing.apply(engine, settings, holder(request), owner, key, opts)
        return go("/edit/" + result)

    @app.post("/undo/{key}")
    def undo(request: Request, key: str, form: Form) -> Response:
        with Session(engine.execution_options(write=True)) as db, db.begin():
            shop.require(db, holder(request), owner)
            previous = editing.undo(db, holder(request), key)
        shutil.rmtree(storage.folder(settings, key), ignore_errors=True)
        return go("/edit/" + previous)

    @app.post("/ocr/{key}")
    def ocr(request: Request, key: str, form: Form) -> Response:
        from app.services.conversion import recognize

        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            if item.kind == "pdf":
                raise Problem()
        text = recognize(
            settings, storage.media(settings, key, True), fields(form).get("language", "")
        )
        return view(request, "ocr", words=text, key=key)
