"""Local maintenance commands. Never send private data off this machine."""

import argparse
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from shutil import copyfile

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect, current_schema, ready
from app.db.models import Attempt, Line, Login, Order, PrintJob, Quote, Revision, Shop
from app.printing.artifact import checksum, directory
from app.services import orders, shop, storage

DB = "paperkavi.sqlite3"
DOC = re.compile(r"documents/[0-9a-f]{32}/(?:original|preview\.jpg|source\.(?:docx|xlsx|pptx))")
PRINT = re.compile(r"print/[0-9a-f]{32}/\d+\.png")


def validate(path: Path) -> None:
    if path.is_symlink() or path.is_junction() or path.resolve() != path:
        raise ValueError("Unsafe storage link")


def contents(root: Path) -> dict[str, Path]:
    paths = {}
    for area in ("documents", "print"):
        parent = root / area
        validate(parent)
        if not parent.exists():
            continue
        for folder in parent.iterdir():
            validate(folder)
            if not folder.is_dir() or not re.fullmatch("[a-f0-9]{32}", folder.name):
                raise ValueError("Unexpected storage path")
            for path in folder.iterdir():
                validate(path)
                key = path.relative_to(root).as_posix()
                if not path.is_file() or not (DOC.fullmatch(key) or PRINT.fullmatch(key)):
                    raise ValueError("Unexpected file in private storage")
                paths[key] = path
    return paths


def check(root: Path) -> None:
    path = root / DB
    validate(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if (
            db.execute("pragma integrity_check").fetchall() != [("ok",)]
            or db.execute("pragma foreign_key_check").fetchone()
        ):
            raise ValueError("Database integrity check failed")
        if db.execute("select version_num from alembic_version").fetchone() != (current_schema(),):
            raise ValueError("Use the matching application version")
        files = contents(root)
        for (key,) in db.execute("select id from revisions where size>0"):
            if any(f"documents/{key}/{part}" not in files for part in ("original", "preview.jpg")):
                raise ValueError("A document is incomplete")


def snapshot(settings: Settings, dest: Path, *, restore: bool = False) -> None:
    source = settings.data_dir
    validate(dest)
    target = Settings(data_dir=dest).data_dir
    if source == target or source in target.parents or target in source.parents or target.exists():
        raise ValueError("Choose a fresh directory separate from the source")
    if restore:
        validate(source / "manifest.json")
        expected = json.loads((source / "manifest.json").read_text(encoding="utf8"))
        actual = {key: checksum(path) for key, path in contents(source).items()}
        actual[DB] = checksum(source / DB)
        if expected != actual or any(
            (source / (DB + suffix)).exists() for suffix in ("-wal", "-journal")
        ):
            raise ValueError("Snapshot validation failed")
    check(source)
    target.mkdir(mode=0o700, parents=True)
    with (
        closing(sqlite3.connect((source / DB).as_uri() + "?mode=ro", uri=True)) as original,
        closing(sqlite3.connect(target / DB)) as new,
    ):
        original.backup(new)
        new.execute("PRAGMA journal_mode=DELETE")
        if restore:
            new.execute("UPDATE sessions SET expires=0")
            new.execute("UPDATE shops SET closed=1, paused=1")
            new.execute(
                "UPDATE print_jobs SET state='cancelled' WHERE state IN ('queued','preparing')"
            )
            new.execute("UPDATE print_jobs SET state='uncertain' WHERE state='dispatching'")
            new.commit()
    for key, path in contents(source).items():
        output = target / key
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        copyfile(path, output)
        if checksum(path) != checksum(output):
            raise ValueError("Copy verification failed")
    check(target)
    if not restore:
        manifest = {key: checksum(path) for key, path in contents(target).items()}
        manifest[DB] = checksum(target / DB)
        (target / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf8")


def discard(path: Path, root: Path) -> None:
    validate(path)
    if path.exists():
        for child in path.iterdir():
            validate(child)
            key = child.relative_to(root).as_posix()
            if not child.is_file() or not (DOC.fullmatch(key) or PRINT.fullmatch(key)):
                raise ValueError("Review unexpected file before cleanup")
            child.unlink()
        path.rmdir()


def cleanup(settings: Settings, apply: bool = False) -> int:
    engine = connect(settings)
    count = 0
    try:
        if not ready(engine, current_schema()):
            raise ValueError("Check migration level")
        with Session(engine.execution_options(write=True)) as db, db.begin():
            current = db.get(Shop, 1)
            if not current:
                return 0
            cutoff = shop.now() - 3600 * current.retention
            due = db.scalars(
                select(Order)
                .where(
                    (Order.collected <= cutoff) | (Order.resolved <= cutoff),
                    Order.quote_id.in_(
                        select(Line.quote_id).join(Revision).where(Revision.size > 0)
                    ),
                )
                .order_by(Order.collected)
            )
            for order in due:
                lines = orders.lines_for(db, order.quote_id)
                revisions = [db.get_one(Revision, line.revision_id) for line in lines]
                revisions.extend(
                    db.get_one(Revision, orders.output(db, line))
                    for line in lines
                    if orders.output(db, line) != line.revision_id
                )
                if order.resolution:
                    if db.scalar(
                        select(PrintJob.id).join(Line).where(Line.quote_id == order.quote_id)
                    ):
                        continue
                elif not orders.ready_for_pickup(db, order):
                    continue
                count += 1
                if apply:
                    for attempt in db.scalars(
                        select(Attempt)
                        .join(PrintJob)
                        .join(Line)
                        .where(Line.quote_id == order.quote_id)
                    ):
                        discard(directory(settings, attempt.id), settings.data_dir)
                    for item in revisions:
                        for part in [item, *orders.lineage(db, item)]:
                            discard(storage.folder(settings, part.id), settings.data_dir)
                            part.size = 0
                            part.transformation = "{}"
                    order.note = ""
                    shop.audit(db, "purge-order", order.id)
                if count >= 50:
                    break
            expired = select(Login.digest).where(Login.expires <= shop.now())
            drafts = list(
                db.scalars(
                    select(Revision)
                    .where(Revision.holder.in_(expired), ~Revision.submitted)
                    .limit(100)
                )
            )
            count += len(drafts)
            if apply:
                for holder in {item.holder for item in drafts}:
                    orders.invalidate(db, holder)
                for draft in drafts:
                    discard(storage.folder(settings, draft.id), settings.data_dir)
                    db.delete(draft)
                db.execute(
                    delete(Quote).where(
                        Quote.expires <= shop.now(), ~Quote.id.in_(select(Order.quote_id))
                    )
                )
                db.flush()
                db.execute(
                    delete(Login).where(
                        Login.expires <= shop.now(),
                        ~Login.digest.in_(select(Revision.holder)),
                        ~Login.digest.in_(select(Quote.holder)),
                    )
                )
        return count
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["backup", "restore", "check", "cleanup"])
    parser.add_argument("directory", nargs="?", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    settings = Settings()
    if args.action == "cleanup":
        print("Eligible records in batch", cleanup(settings, args.apply))
    elif args.action == "check":
        check(settings.data_dir)
    elif not args.directory:
        parser.error("Provide an absolute snapshot directory")
    elif args.action == "backup":
        snapshot(settings, args.directory)
    else:
        snapshot(Settings(data_dir=args.directory), settings.data_dir, restore=True)
    print("Maintenance completed")


if __name__ == "__main__":
    main()
