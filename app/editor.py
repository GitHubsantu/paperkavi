import importlib.util
import json
import shutil
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from tempfile import TemporaryDirectory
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
from app.processing.photo import Photo, layout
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

    def studio_form(request: Request, key: str, data: dict[str, str] | None = None) -> Response:
        with Session(engine) as db:
            shop.require(db, holder(request), owner)
            item = editing.current(db, holder(request), key)
            if item.kind == "pdf":
                raise Problem()
            db.expunge(item)
        task = data.pop("task", "check") if data else "check"
        try:
            spec = Photo.model_validate(data or {})
        except ValidationError as exc:
            raise Problem("Check photo size, sheet dimensions, count and DPI.", 422) from exc
        warning = ""
        sheet = None
        try:
            sheet = layout(spec)
            if spec.guides and (spec.margin == 0 or spec.gap == 0):
                raise ValueError("Add spacing and margins to draw the guides.")
            if task == "render":
                result = editing.apply(
                    engine, settings, holder(request), owner, key, Edit(action="photo", studio=spec)
                )
                return go("/edit/" + result)
            if task == "detect":
                if not storage.SLOT.acquire(timeout=10):
                    raise Problem("Photo processing is busy. Please retry.", 429)
                try:
                    with TemporaryDirectory(dir=settings.data_dir) as tmp:
                        editing.run(
                            Path(tmp),
                            {
                                "paths": [str(storage.media(settings, key, True))],
                                "detect": spec.model_dump(mode="json"),
                            },
                        )
                        info = json.loads((Path(tmp) / "result").read_text(encoding="utf8"))
                        if "warning" in info:
                            warning = info["warning"]
                        else:
                            spec = Photo.model_validate(info)
                            warning = (
                                "Suggested framing applied. Check the blue box before rendering."
                            )
                except Problem:
                    warning = "Detection unavailable. Use manual framing."
                finally:
                    storage.SLOT.release()
            if not warning:
                from app.processing.photo import crop_box

                left, top, right, bottom = crop_box((item.width, item.height), spec)
                if right - left < sheet.pixels[0] or bottom - top < sheet.pixels[1]:
                    warning = "The crop has fewer pixels than the requested resolution. A larger source may print more clearly."
        except ValueError as exc:
            warning = str(exc)
        return view(
            request,
            "studio",
            item=item,
            spec=spec,
            layout=sheet,
            warning=warning,
            scan=importlib.util.find_spec("cv2") is not None,
        )

    @app.get("/studio/{key}")
    def studio(request: Request, key: str) -> Response:
        return studio_form(request, key)

    @app.post("/studio/{key}")
    def studio_action(request: Request, key: str, form: Form) -> Response:
        return studio_form(request, key, fields(form))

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
