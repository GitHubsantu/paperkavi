import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.core.config import ROOT, Settings
from app.db.models import Revision
from app.processing.edit import Edit
from app.services import orders, shop, storage
from app.services.shop import Problem


def current(db: Session, holder: str, key: str) -> Revision:
    item = db.get(Revision, key)
    if not item or item.holder != holder or item.archived or item.submitted:
        raise Problem()
    return item


def run(directory: Path, request: dict[str, Any]) -> bytes:
    entry = "import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_module('app.processing.edit',run_name='__main__')"
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-c", entry, str(ROOT)],
            input=json.dumps(request).encode(),
            cwd=directory,
            check=True,
            timeout=30,
            env={
                **{
                    k: v
                    for k, v in os.environ.items()
                    if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL"}
                },
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        output = directory / "result"
        if (
            output.is_symlink()
            or not output.is_file()
            or not 0 < output.stat().st_size <= 50_000_000
        ):
            raise ValueError
        return result.stdout
    except (ValueError, subprocess.SubprocessError) as exc:
        raise Problem(
            "Could not process the file. Check page numbers, crop bounds or layout. For scans, try manual corners.",
            422,
        ) from exc


def page(settings: Settings, item: Revision, number: int) -> bytes:
    if not 1 <= number <= item.pages:
        raise Problem()
    if not storage.SLOT.acquire(timeout=10):
        raise Problem("Another file is processing. Please try again.", 429)
    try:
        with TemporaryDirectory(dir=settings.data_dir) as tmp:
            run(
                Path(tmp),
                {
                    "paths": [str(storage.media(settings, item.id, True))],
                    "preview": number,
                    "kind": item.kind,
                },
            )
            return (Path(tmp) / "result").read_bytes()
    finally:
        storage.SLOT.release()


def apply(
    engine: Engine, settings: Settings, holder: str, owner: bool, key: str, opts: Edit
) -> str:
    if opts.action == "photo" and not opts.studio:
        raise Problem("Use Photo studio to select a sheet.", 422)
    if opts.secondary and (opts.action not in ("pdf", "card") or opts.secondary == key):
        raise Problem("Select a different file for the second side or merge.", 422)
    keys = [key] + ([opts.secondary] if opts.secondary else [])
    with Session(engine) as db:
        shop.require(db, holder, owner)
        shop.require_open(db, owner)
        inputs = [current(db, holder, k) for k in keys]
        if any((item.kind == "pdf") != (opts.action == "pdf") for item in inputs):
            raise Problem("This edit requires matching document types.", 422)
        if sum(len(orders.lineage(db, item)) + 1 for item in inputs) > 20:
            raise Problem("Too many revisions. Undo a change first.", 409)
    if not storage.SLOT.acquire(timeout=10):
        raise Problem("Another file is processing. Please try again.", 429)
    result = secrets.token_hex(16)
    pending: Path | None = None
    try:
        with TemporaryDirectory(dir=settings.data_dir) as tmp:
            params = opts.model_dump(mode="json")
            paths = [str(storage.media(settings, k, True)) for k in keys]
            stats = json.loads(run(Path(tmp), {"paths": paths, "options": params}))
            suffix = ".pdf" if opts.action in ("pdf", "export", "card", "photo") else ".png"
            dest = storage.folder(settings, result)
            dest.mkdir(mode=0o700)
            pending = dest
            with (Path(tmp) / "result").open("rb") as source:
                revision = storage.inspect_file(settings, holder, source, suffix, result)
            revision.sources = json.dumps(keys)
            revision.transformation = json.dumps({**params, **stats})
        with Session(engine.execution_options(write=True)) as db, db.begin():
            shop.require(db, holder, owner)
            shop.require_open(db, owner)
            for source_key in keys:
                current(db, holder, source_key).archived = True
            orders.invalidate(db, holder)
            orders.check_cart(orders.draft(db, holder) + [revision])
            if (
                db.scalar(select(func.sum(Revision.size))) or 0
            ) + revision.size > settings.quota_bytes:
                raise Problem("Insufficient storage for this edit.", 507)
            db.add(revision)
        pending = None
        return result
    finally:
        if pending is not None:
            shutil.rmtree(pending, ignore_errors=True)
        storage.SLOT.release()


def undo(db: Session, holder: str, key: str) -> str:
    item = current(db, holder, key)
    parents: list[str] = json.loads(item.sources)
    if not parents:
        raise Problem("Already at the uploaded file.", 409)
    for identity in parents:
        parent = db.get(Revision, identity)
        if not parent or parent.holder != holder or not parent.archived:
            raise Problem()
        parent.archived = False
    orders.invalidate(db, holder)
    db.delete(item)
    orders.check_cart(orders.draft(db, holder))
    return parents[0]
