import io
from pathlib import Path

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from test_orders import png
from test_queue import queued as queued

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Login, Order, PrintJob, Receipt, Revision, Shop
from app.maintenance import check, cleanup, snapshot
from app.printing import queue
from app.services import orders, shop, storage


def test_restore(queued: Engine, migrated: Settings, tmp_path: Path) -> None:
    backup = tmp_path / "snapshot"
    target = tmp_path / "restore"
    snapshot(migrated, backup)
    with pytest.raises(ValueError):
        snapshot(migrated, backup)
    snapshot(Settings(data_dir=backup), target, restore=True)
    check(target)
    restored = connect(Settings(data_dir=target))
    with Session(restored) as db:
        assert db.scalars(select(PrintJob)).one().state == "cancelled"
        assert db.get_one(Shop, 1).paused and db.get_one(Shop, 1).closed
        assert db.scalars(select(Login)).one().expires == 0
        assert db.scalars(select(Receipt)).one()
    assert queue.claim(restored) is None
    restored.dispose()
    with Session(queued) as db:
        assert not db.get_one(Shop, 1).paused
    next(backup.rglob("original")).write_bytes(b"altered")
    broken = tmp_path / "broken"
    with pytest.raises(ValueError):
        snapshot(Settings(data_dir=backup), broken, restore=True)
    assert not broken.exists()


def test_cleanup(queued: Engine, migrated: Settings) -> None:
    with Session(queued) as db, db.begin():
        holder = shop.digest(shop.create_login(db, True))
    storage.store(queued, migrated, holder, True, [(io.BytesIO(png()), ".png")])
    with Session(queued) as db, db.begin():
        draft = orders.draft(db, holder)[0].id
        db.get_one(Login, holder).expires = 0
        order = db.scalars(select(Order)).one()
        order.collected = 1
        key = db.scalars(select(Revision.id).where(Revision.submitted)).one()
    assert cleanup(migrated) == 1
    assert storage.media(migrated, draft).exists()
    assert cleanup(migrated, True) == 1
    assert not storage.folder(migrated, draft).exists()
    assert storage.media(migrated, key).exists()
    assert queue.run_one(queued, migrated)
    assert cleanup(migrated, True) == 0
    with Session(queued) as db, db.begin():
        job = db.scalars(select(PrintJob)).one()
        job.state = "ready"
        db.scalars(select(Order)).one().collected = shop.now()
    assert cleanup(migrated, True) == 0
    with Session(queued) as db, db.begin():
        db.scalars(select(Order)).one().collected = 1
    assert cleanup(migrated, True) == 1
    assert not storage.folder(migrated, key).exists()
    assert not list((migrated.data_dir / "print").glob("*/*.png"))
    assert cleanup(migrated, True) == 0
    with Session(queued) as db:
        assert db.scalars(select(Receipt)).one()
    check(migrated.data_dir)
