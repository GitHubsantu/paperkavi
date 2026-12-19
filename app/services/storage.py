import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from threading import BoundedSemaphore
from typing import BinaryIO

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.config import ROOT, Settings
from app.db.models import Revision
from app.services.conversion import OFFICE, convert
from app.services.orders import check_cart, draft, invalidate
from app.services.shop import Problem, require, require_open

PARSER = ROOT / "app/processing/inspect_media.py"
SLOT = BoundedSemaphore(1)
ALLOWED = {"pdf": {".pdf"}, "jpeg": {".jpeg", ".jpg"}, "png": {".png"}, "webp": {".webp"}}


def folder(settings: Settings, key: str) -> Path:
    directory = settings.data_dir / "documents" / key
    if (
        not re.fullmatch("[a-f0-9]{32}", key)
        or directory.resolve() != directory
        or directory.is_symlink()
        or directory.is_junction()
        or directory.parent.is_junction()
    ):
        raise Problem()
    return directory


def media(settings: Settings, key: str, original: bool = False) -> Path:
    path = folder(settings, key) / ("original" if original else "preview.jpg")
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise Problem()
    return path


def inspect_file(
    settings: Settings, holder: str, source: BinaryIO, suffix: str, key: str
) -> Revision:
    directory = folder(settings, key)
    size = 0
    with (directory / "original").open("xb") as target:
        while data := source.read(1024 * 256):
            size += len(data)
            if size > 50_000_000:
                raise Problem("Each file must be 50 MB or smaller.", 413)
            target.write(data)
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(PARSER)],
            cwd=directory,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL"}
            },
            timeout=15,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
        kind, pages, width, height = json.loads(result.stdout)
        if (
            suffix not in ALLOWED.get(kind, set())
            or not 1 <= pages <= 200
            or not 1 <= width <= 24_000_000
            or not 1 <= height <= 24_000_000
        ):
            raise ValueError
        media(settings, key)
    except (ValueError, subprocess.SubprocessError) as exc:
        raise Problem(
            "Cannot preview this file. Use a matching extension and an unprotected PDF or a still image within the limits.",
            422,
        ) from exc
    return Revision(
        id=key,
        holder=holder,
        kind=kind,
        pages=pages,
        size=size,
        width=width,
        height=height,
        created=time.time_ns(),
    )


def store(
    engine: Engine, settings: Settings, holder: str, owner: bool, files: list[tuple[BinaryIO, str]]
) -> None:
    if not files:
        raise Problem("Choose a file.", 422)
    if not SLOT.acquire(blocking=False):
        raise Problem("Another document is being checked. Please retry shortly.", 429)
    pending: list[Path] = []
    try:
        items = []
        for source, suffix in files:
            key = secrets.token_hex(16)
            directory = folder(settings, key)
            directory.mkdir(mode=0o700, parents=True)
            pending.append(directory)
            if suffix in OFFICE:
                pdf = convert(settings, directory, source, suffix)
                with pdf.open("rb") as converted:
                    office = inspect_file(settings, holder, converted, ".pdf", key)
                pdf.unlink()
                office.transformation = json.dumps({"office": suffix})
                office.size += (directory / ("source" + suffix)).stat().st_size
                items.append(office)
            else:
                items.append(inspect_file(settings, holder, source, suffix, key))
        with Session(engine.execution_options(write=True)) as db, db.begin():
            require(db, holder, owner)
            require_open(db, owner)
            check_cart(draft(db, holder) + items)
            used = db.scalar(select(func.sum(Revision.size))) or 0
            if used + sum(item.size for item in items) > settings.quota_bytes:
                raise Problem("Shop storage is full. Please ask the operator for help.", 507)
            invalidate(db, holder)
            db.add_all(items)
        pending.clear()
    finally:
        for path in pending:
            shutil.rmtree(path, ignore_errors=True)
        SLOT.release()
