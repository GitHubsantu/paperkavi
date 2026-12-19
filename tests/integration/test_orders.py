import io
import re
import secrets
from collections.abc import Iterator

import httpx
import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Audit, Order, Owner, Quote
from app.services import shop
from app.services.orders import money

PREFS = {
    "name": "Synthetic Shop",
    "opens": "00:00",
    "closes": "23:59",
    "mono": "199",
    "colour": "500",
    "enable_mono": "on",
}


def field(response: httpx.Response, name: str = "csrf") -> str:
    return str(re.findall(f'name="{name}" value="([^"]+)"', response.text)[0])


@pytest.fixture
def owner(admin: str, migrated: Settings) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=admin, headers={"origin": admin}, trust_env=False) as browser:
        csrf = field(browser.get("/setup"))
        initial = browser.cookies["pk_owner"]
        password = secrets.token_urlsafe(18)
        data = dict(PREFS, csrf=csrf, code=shop.code_path(migrated).read_text(), password=password)
        assert browser.post("/setup", data={**data, "code": "invalid"}).status_code == 403
        assert browser.post("/setup", data=data).status_code == 303
        assert initial != browser.cookies["pk_owner"]
        engine = connect(migrated)
        with Session(engine) as db:
            stored = db.get(Owner, 1)
            assert (
                stored
                and stored.password.startswith("$argon2id$")
                and password not in stored.password
            )
        engine.dispose()
        yield browser


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), "red").save(buf, format="PNG")
    return buf.getvalue()


def cart(client: httpx.Client) -> tuple[str, str]:
    client.headers["origin"] = str(client.base_url).rstrip("/")
    csrf = field(client.get("/order"))
    response = client.post(
        "/uploads", data={"csrf": csrf}, files={"file": ("../../secret.png", png())}
    )
    assert response.status_code == 303, response.text
    return csrf, field(client.get("/order"), "revision")


def test_guards(owner: httpx.Client, client: httpx.Client, server: str, admin: str) -> None:
    assert client.get("/admin").status_code == 404
    assert client.get("/login").status_code == 404
    assert client.get("/admin", headers={"X-Forwarded-Host": "localhost"}).status_code == 404
    csrf, key = cart(client)
    assert client.get("/preview/" + key).content.startswith(b"\xff\xd8")
    with httpx.Client(base_url=server, trust_env=False) as other:
        other.get("/order")
        assert other.get("/preview/" + key).status_code == 404
        assert (
            other.post(
                "/remove", data={"csrf": csrf, "revision": key}, headers={"origin": server}
            ).status_code
            == 403
        )
    assert (
        client.post(
            "/remove", data={"csrf": csrf, "revision": key}, headers={"origin": admin}
        ).status_code
        == 403
    )
    assert client.get("/admin/download/" + key).status_code == 404
    assert owner.get("/admin/download/" + key).status_code == 404
    assert client.post("/remove", data={"csrf": csrf, "revision": key}).status_code == 303
    assert client.get("/preview/" + key).status_code == 404
    old = owner.cookies["pk_owner"]
    assert owner.post("/logout", data={"csrf": field(owner.get("/admin"))}).status_code == 303
    owner.cookies.set("pk_owner", old)
    assert owner.get("/admin").status_code == 401


def test_checkout(owner: httpx.Client, client: httpx.Client, migrated: Settings) -> None:
    csrf, key = cart(client)
    data = {"csrf": csrf, "service_" + key: "mono", "copies_" + key: "3"}
    for change in [
        {"price": "0"},
        {"copies_" + key: "101"},
        {"copies_" + key: "0"},
        {"service_" + key: "colour"},
    ]:
        assert client.post("/quote", data={**data, **change}).status_code in [409, 422]
    quote = client.post("/quote", data=data)
    assert "₹5.97" in quote.text
    confirm = {"csrf": csrf, "quote": field(quote, "quote"), "method": "cash"}
    assert client.post("/orders", data={**confirm, "method": "upi"}).status_code == 422
    assert (
        owner.post(
            "/admin/settings",
            data={**PREFS, "csrf": field(owner.get("/admin/settings")), "mono": "201"},
        ).status_code
        == 303
    )
    assert client.post("/orders", data=confirm).status_code == 409
    confirm["quote"] = field(client.post("/quote", data=data), "quote")
    engine = connect(migrated)
    with Session(engine) as db, db.begin():
        q = db.get(Quote, confirm["quote"])
        assert q and q.total == 603
        q.expires = 0
    assert client.post("/orders", data=confirm).status_code == 409
    confirm["quote"] = field(client.post("/quote", data=data), "quote")
    location = client.post("/orders", data=confirm).headers["location"]
    assert client.post("/orders", data=confirm).status_code == 409
    assert client.get(location).status_code == 200
    assert client.get("/preview/" + key).status_code == 404
    assert client.get("/admin/download/" + key).status_code == 404
    downloaded = owner.get("/admin/download/" + key)
    assert downloaded.content == png()
    assert "attachment" in downloaded.headers["content-disposition"]
    assert "secret" not in downloaded.headers["content-disposition"]
    with Session(engine) as db, db.begin():
        order = db.scalars(select(Order)).one()
        assert order.tracking not in location and order.pickup not in location
        assert not order.confirmed and not order.approved
        assert db.scalar(select(Audit).where(Audit.action == "download"))
        assert client.get("/track/" + order.pickup).status_code == 404
        order.expires = 0
    assert client.get(location).status_code == 404
    engine.dispose()


def test_rejection(
    owner: httpx.Client, client: httpx.Client, server: str, migrated: Settings
) -> None:
    csrf = field(client.get("/order"))
    for name, content in [("a.pdf", b"%PDF-broken"), ("a.pdf", png()), ("test.jpg", b"bad")]:
        result = client.post(
            "/uploads",
            headers={"origin": server},
            data={"csrf": csrf},
            files={"file": (name, content)},
        )
        assert result.status_code == 422
    assert not list((migrated.data_dir / "documents").iterdir())
    assert money(1) == "₹0.01" and money(123456) == "₹1,234.56"


def test_recovery_and_throttle(owner: httpx.Client, migrated: Settings) -> None:
    from app.recover import reset

    password = secrets.token_urlsafe(20)
    reset(migrated, password)
    assert owner.get("/admin").status_code == 401
    csrf = field(owner.get("/login"))
    assert owner.post("/login", data={"csrf": csrf, "password": password}).status_code == 303
    assert owner.get("/admin").status_code == 200
    owner.post("/logout", data={"csrf": field(owner.get("/admin"))})
    csrf = field(owner.get("/login"))
    for _ in range(3):
        assert owner.post("/login", data={"csrf": csrf, "password": "wrong"}).status_code == 401
    assert owner.post("/login", data={"csrf": csrf, "password": "wrong"}).status_code == 429


def test_closed_and_host_boundaries(owner: httpx.Client, client: httpx.Client, server: str) -> None:
    assert client.get("/api/v1/shop").json()["rates_paise"] == {"mono": 199}
    assert client.get("/", headers={"host": "localhost"}).status_code == 400
    assert owner.get("/", headers={"host": "127.0.0.1"}).status_code == 400
    assert (
        client.post(
            "/uploads", headers={"origin": server}, files={"file": ("a.png", png())}
        ).status_code
        == 403
    )
    assert (
        owner.post(
            "/admin/settings",
            data={**PREFS, "csrf": field(owner.get("/admin/settings")), "closed": "on"},
        ).status_code
        == 303
    )
    assert client.get("/order").status_code == 409
    assert not client.get("/api/v1/shop").json()["open"]
    assert owner.get("/admin/walk-in").status_code == 200


def test_private_edits(owner: httpx.Client, client: httpx.Client, server: str) -> None:
    csrf, key = cart(client)
    quote = client.post(
        "/quote", data={"csrf": csrf, "service_" + key: "mono", "copies_" + key: "1"}
    )
    checkout = {"csrf": csrf, "quote": field(quote, "quote"), "method": "cash"}
    assert client.get("/pages/" + key + "/1").content.startswith(b"\xff\xd8")
    assert client.get("/pages/" + key + "/2").status_code == 404
    result = client.post(
        "/edit/" + key, data={"csrf": csrf, "action": "image", "rotate": "90", "left": "25"}
    )
    assert result.status_code == 303, result.text
    edited = result.headers["location"].split("/")[-1]
    assert client.get("/preview/" + key).status_code == 404
    assert client.get("/previous/" + edited + "/" + key).status_code == 200
    assert client.get("/export/" + key).status_code == 404
    assert client.post("/orders", data=checkout).status_code in (404, 409)
    with httpx.Client(base_url=server, trust_env=False) as other:
        other.get("/order")
        for path in [
            "/preview/" + edited,
            "/edit/" + edited,
            "/export/" + edited,
            "/previous/" + edited + "/" + key,
        ]:
            assert other.get(path).status_code == 404
    with Image.open(io.BytesIO(client.get("/export/" + edited).content)) as output:
        assert output.size == (16, 12)
    assert client.post("/undo/" + edited, data={"csrf": csrf}).status_code == 303
    assert client.get("/export/" + key).content == png()
    assert client.get("/edit/" + edited).status_code == 404
    pdf = client.post("/edit/" + key, data={"csrf": csrf, "action": "export"})
    assert pdf.status_code == 303
    selected = pdf.headers["location"].split("/")[-1]
    quote = client.post(
        "/quote", data={"csrf": csrf, "service_" + selected: "mono", "copies_" + selected: "1"}
    )
    checkout["quote"] = field(quote, "quote")
    assert client.post("/orders", data=checkout).status_code == 303
    assert owner.get("/admin/download/" + key).content == png()
    assert owner.get("/admin/download/" + selected).content.startswith(b"%PDF-")
    assert client.post("/undo/" + selected, data={"csrf": csrf}).status_code == 404


def test_webhooks_closed_by_default(client: httpx.Client) -> None:
    for provider in ["payu", "razorpay"]:
        response = client.post("/api/v1/webhooks/" + provider, content=b"event")
        assert response.status_code == 404 and response.json() == {"error": "disabled"}
        assert client.post("/api/v1/webhooks/" + provider, content=b"x" * 65537).status_code == 413
