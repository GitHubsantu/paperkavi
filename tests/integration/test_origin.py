import asyncio
import secrets

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session
from test_orders import PREFS, field, png

from app.core.config import Settings
from app.db.engine import connect
from app.main import create_origin
from app.services import shop


def test_origin_requires_explicit_config(settings: Settings) -> None:
    with pytest.raises(ValueError):
        create_origin(settings.model_copy(update={"public_host": None}))


def test_origin(migrated: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shop, "is_open", lambda _: True)
    engine = connect(migrated)
    with Session(engine) as db, db.begin():
        shop.configure(db, migrated, shop.Preferences.model_validate(PREFS), "unused")
    engine.dispose()
    key = secrets.token_hex(32)
    config = migrated.model_copy(
        update={
            "public_host": "print.example.com",
            "tunnel_host": "origin.example.com",
            "origin_secret": SecretStr(key),
        }
    )
    asyncio.run(check_listener(config, key))


async def check_listener(config: Settings, key: str) -> None:
    app = create_origin(config)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://origin.example.com",
            follow_redirects=False,
        ) as c,
    ):
        assert (
            await c.get("/", headers={"x-forwarded-host": "print.example.com"})
        ).status_code == 403
        assert (await c.get("/", headers={"x-pk-origin": "spoof"})).status_code == 403
        c.headers["x-pk-origin"] = key
        assert (await c.get("/", headers={"host": "localhost"})).status_code in (400, 403)
        for path in ("/admin", "/admin/printers", "/setup", "/login", "/agent"):
            assert (await c.get(path)).status_code == 404
        assert (await c.get("/health/ready")).status_code == 200
        page = await c.get("/order")
        assert "Secure" in page.headers["set-cookie"]
        assert "__Host-pk_guest" in c.cookies
        form = {"csrf": field(page)}
        assert (
            await c.post("/uploads", data=form, headers={"origin": "https://origin.example.com"})
        ).status_code == 403
        res = await c.post(
            "/uploads",
            data=form,
            headers={"origin": "https://print.example.com"},
            files={"file": ("test.png", png())},
        )
        assert res.status_code == 303 and res.headers["location"] == "/order"
