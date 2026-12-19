from pathlib import Path

import httpx
import pytest
from alembic import command
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import ROOT, Settings
from app.db.engine import connect, migration_config


def test_health_tracks_migrations(settings: Settings, server: str) -> None:
    cfg = migration_config()
    cfg.attributes["settings"] = settings
    with httpx.Client(base_url=server, trust_env=False) as browser:
        assert browser.get("/health/live").json() == {"status": "alive"}
        assert browser.get("/health/ready").status_code == 503
        assert browser.get("/").status_code == 503
        command.upgrade(cfg, "head")
        command.upgrade(cfg, "head")
        command.check(cfg)
        assert browser.get("/health/ready").json() == {"status": "ready"}
        command.downgrade(cfg, "base")
        assert browser.get("/health/ready").status_code == 503


def test_sqlite_policy(migrated: Settings) -> None:
    engine = connect(migrated)
    with engine.begin() as conn:
        assert conn.scalar(text("PRAGMA journal_mode")) == "wal"
        assert conn.scalar(text("PRAGMA foreign_keys")) == 1
        assert conn.scalar(text("PRAGMA busy_timeout")) == 5000
        with pytest.raises(IntegrityError):
            conn.execute(
                text("INSERT INTO shops(id,name,timezone,closed) VALUES (2,'Other','UTC',1)")
            )
    engine.dispose()


def test_boundaries(client: httpx.Client) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert "Shop closed" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert client.get("/", headers={"host": "untrusted.invalid"}).status_code == 400
    for path in ("/admin", "/openapi.json", "/static/paperkavi.sqlite3", "/static/%2e%2e/main.py"):
        assert client.get(path).status_code == 404


@pytest.mark.parametrize("folder", [ROOT, ROOT / "app/static", Path("data")])
def test_private_storage(folder: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(data_dir=folder)


def test_timezone() -> None:
    with pytest.raises(ValidationError):
        Settings(timezone="Invalid/Zone")
