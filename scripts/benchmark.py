"""Repeatable local synthetic workload, with no external connections."""

import asyncio
import io
import platform
import re
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx
from alembic import command
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect, migration_config
from app.db.models import Line, Order, PrintJob
from app.main import create_app
from app.printing import queue
from app.processing.edit import Edit, transform
from app.services import orders, shop


def value(page: httpx.Response, name: str) -> str:
    page.raise_for_status()
    return str(re.findall(f'name="{name}" value="([^"]+)"', page.text)[0])


def ms(start: float) -> float:
    return round((perf_counter() - start) * 1000, 2)


async def measure(root: Path) -> None:
    config = Settings(data_dir=root)
    engine = connect(config)
    app = create_app(config)
    base = "http://127.0.0.1:8000"
    with Session(engine) as db, db.begin():
        shop.configure(
            db,
            config,
            shop.Preferences(
                name="Demo", opens="00:00", closes="23:59", mono=100, colour=300, enable_mono=True
            ),
            "disabled",
        )
    async with app.router.lifespan_context(app):
        for users, pages in ((1, 1), (5, 10), (10, 100)):
            buffer = io.BytesIO()
            pdf = PdfWriter()
            for _ in range(pages):
                pdf.add_blank_page(595, 842)
            pdf.write(buffer)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=base, headers={"origin": base}
            ) as client:
                if users == 1:
                    print(
                        "Home + CSS + logo bytes",
                        sum(
                            [
                                len((await client.get(p)).content)
                                for p in ("/", "/static/css/site.css", "/static/brand/logo.svg")
                            ]
                        ),
                    )
                sessions = []
                previews = []
                for _ in range(users):
                    client.cookies.clear()
                    csrf = value(await client.get("/order"), "csrf")
                    t = perf_counter()
                    response = await client.post(
                        "/uploads",
                        files={"file": ("sample.pdf", buffer.getvalue())},
                        data={"csrf": csrf},
                    )
                    assert response.status_code == 303
                    key = value(await client.get("/order"), "revision")
                    (await client.get("/preview/" + key)).raise_for_status()
                    previews.append(ms(t))
                    sessions.append((client.cookies["pk_guest"], csrf, key))

                async def submit(token: str, csrf: str, key: str) -> float:
                    headers = {"cookie": "pk_guest=" + token}
                    start = perf_counter()
                    quote = await client.post(
                        "/quote",
                        data={"csrf": csrf, "service_" + key: "mono", "copies_" + key: "1"},
                        headers=headers,
                    )
                    elapsed = ms(start)
                    response = await client.post(
                        "/orders",
                        data={"csrf": csrf, "method": "cash", "quote": value(quote, "quote")},
                        headers=headers,
                    )
                    assert response.status_code == 303
                    return elapsed

                start = perf_counter()
                quotes = await asyncio.gather(*(submit(*item) for item in sessions))
                print(
                    users,
                    pages,
                    "preview median/max",
                    median(previews),
                    max(previews),
                    "quote median/max",
                    median(quotes),
                    max(quotes),
                    "batch ms",
                    ms(start),
                )
        with Session(engine) as db, db.begin():
            order = db.scalars(select(Order)).first()
            assert order
            orders.action(db, order.id, "approve")
            orders.action(db, order.id, "confirm-payment")
            queue.enqueue(
                db,
                order.id,
                db.scalars(select(Line.id).where(Line.quote_id == order.quote_id)).one(),
                "fake",
            )
        assert queue.claim(engine)
        with Session(engine) as db, db.begin():
            db.scalars(select(PrintJob)).one().lease = 0
        start = perf_counter()
        with Session(engine) as db, db.begin():
            queue.recover(db)
        print("Recovery ms", ms(start))
    engine.dispose()
    print(
        "Disk bytes after close",
        sum(path.stat().st_size for path in root.rglob("*") if path.is_file()),
    )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if "--conversion" in sys.argv:
            Image.new("RGB", (2480, 3508), "white").save(folder / "sample.png")
            transform([folder / "sample.png"], Edit(action="export"), folder / "result.pdf")
        else:
            print(platform.platform(), sys.version.split()[0])
            cfg = migration_config()
            cfg.attributes["settings"] = Settings(data_dir=folder)
            command.upgrade(cfg, "head")
            asyncio.run(measure(folder))
