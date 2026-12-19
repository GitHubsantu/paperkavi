import os
import secrets
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, expect, sync_playwright
from pypdf import PdfWriter

from app.core.config import Settings
from app.db.engine import connect
from app.printing.queue import run_one
from app.services.shop import code_path


def shot(page: Page, name: str) -> None:
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if folder := os.getenv("PK_SCREENSHOTS"):
        page.screenshot(path=Path(folder) / f"{name}.png", full_page=True)


def test_order(admin: str, server: str, migrated: Settings, tmp_path: Path) -> None:
    image = tmp_path / "sample.png"
    Image.new("RGB", (300, 200), "#a6caff").save(image)
    pdf = tmp_path / "sample.pdf"
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=595, height=842)
    writer.write(pdf)
    password = secrets.token_urlsafe(20)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        seller = browser.new_page()
        seller.set_default_timeout(5000)
        seller.goto(admin)
        seller.get_by_label("Setup code").fill(code_path(migrated).read_text())
        seller.get_by_label("Create owner password").fill(password)
        seller.get_by_label("Shop name").fill("Riverbank Print")
        seller.get_by_label("Opens daily").fill("00:00")
        seller.get_by_label("Closes daily").fill("23:59")
        seller.get_by_label("Pause customer orders").uncheck()
        seller.get_by_label("Accept UPI").check()
        seller.get_by_text("Create shop").click()
        expect(seller.get_by_role("heading", name="Orders")).to_be_visible()
        assert not code_path(migrated).exists()

        buyer = browser.new_page(viewport={"width": 360, "height": 800})
        errors: list[str] = []
        buyer.on("pageerror", lambda exc: errors.append(str(exc)))
        buyer.set_default_timeout(20000)
        buyer.goto(server)
        shot(buyer, "store")
        buyer.get_by_text("Start a print order").click()
        buyer.get_by_label("Choose files").set_input_files([image, pdf])
        buyer.get_by_text("Add files").click()
        expect(buyer.locator("article")).to_have_count(2)
        buyer.get_by_label("Copies").first.fill("3")
        buyer.get_by_text("Copy first file settings to all").click()
        expect(buyer.get_by_label("Copies").last).to_have_value("3")
        shot(buyer, "cart")
        buyer.locator("article").filter(has_text="PDF").get_by_text("Preview and edit").click()
        buyer.get_by_text("Next page").click()
        expect(buyer.get_by_text("Page 2 of 3")).to_be_visible()
        buyer.get_by_label("Pages to keep").fill("3,1")
        buyer.get_by_text("Apply PDF edits").click()
        expect(buyer.get_by_text("Page 1 of 2")).to_be_visible()
        buyer.wait_for_load_state("load")
        assert buyer.evaluate(
            "[...document.images].every(img => img.complete && img.naturalWidth > 0)"
        )
        shot(buyer, "editor")
        buyer.get_by_text("Undo last edit").click()
        expect(buyer.get_by_text("Page 1 of 3")).to_be_visible()
        buyer.get_by_text("Back to order").click()
        buyer.locator("article").filter(has_text="PNG").get_by_text("Preview and edit").click()
        buyer.wait_for_load_state("load")
        buyer.get_by_text("Open photo studio").click()
        buyer.wait_for_load_state("load")
        shot(buyer, "studio")
        buyer.get_by_label("Photo count").fill("3")
        buyer.get_by_text("Add cutting guides").check()
        buyer.get_by_text("Check layout").click()
        expect(buyer.get_by_text("3 of 25 spaces", exact=False)).to_be_visible()
        buyer.get_by_text("Create photo sheet PDF").click()
        expect(buyer.get_by_text("3 photos on one sheet")).to_be_visible(timeout=20000)
        buyer.get_by_text("Undo last edit").click()
        buyer.wait_for_load_state("load")
        if buyer.get_by_text("Adjust scan corners").count():
            buyer.get_by_text("Adjust scan corners").click()
            buyer.locator("circle").first.press("ArrowRight")
            assert buyer.get_by_label("Manual corners").input_value().startswith("6,5,")
            shot(buyer, "corners")
            buyer.get_by_text("Scan document").click()
            expect(buyer.get_by_text("Undo last edit")).to_be_visible(timeout=20000)
            buyer.get_by_text("Undo last edit").click()
        buyer.get_by_text("Back to order").click()
        buyer.locator("article").filter(has_text="PDF").get_by_label("Copies").fill("2")
        buyer.locator("article").filter(has_text="PNG").get_by_label("Print mode").select_option(
            "colour"
        )
        buyer.get_by_text("Review price").click()
        expect(buyer.locator(".total")).to_contain_text("₹22.00")
        buyer.get_by_label("UPI at the shop").check()
        shot(buyer, "review")
        buyer.get_by_text("Confirm order").click()
        expect(buyer.get_by_text("Awaiting shop approval")).to_be_visible()
        assert "/track/" in buyer.url
        buyer.get_by_role("button", name="Watch for pickup on this page").click()
        buyer.get_by_role("button", name="Stop watching for pickup").click()
        code = buyer.locator("h1").inner_text()
        seller.reload()
        seller.get_by_text(code).click()
        expect(seller.locator("article img")).to_have_count(2)
        shot(seller, "owner-order")
        with seller.expect_download() as download:
            seller.get_by_text("Download original").first.click()
        assert download.value.path().read_bytes() in [pdf.read_bytes(), image.read_bytes()]
        seller.get_by_label("I have reviewed").check()
        seller.get_by_text("Approve order").click()
        expect(seller.get_by_text("Unpaid", exact=False)).to_be_visible()
        seller.get_by_label("I verified receipt").check()
        seller.get_by_text("Confirm payment").click()
        expect(seller.get_by_text("Manually confirmed", exact=False)).to_be_visible()
        buyer.get_by_text("Refresh status").click()
        expect(buyer.get_by_text("Approved for printing")).to_be_visible()
        expect(buyer.get_by_text("Manually confirmed", exact=False)).to_be_visible()
        seller.get_by_label("I checked the destination").first.check()
        seller.get_by_text("Queue file 1").click()
        expect(seller.get_by_text("Simulated printer · queued")).to_be_visible()
        engine = connect(migrated)
        assert run_one(engine, migrated)
        engine.dispose()
        seller.reload()
        expect(seller.get_by_text("Simulated printer · simulated")).to_be_visible()
        seller.get_by_text("View printable receipt").click()
        expect(seller.get_by_text("Retained", exact=False)).to_be_visible()
        seller.go_back()
        seller.get_by_text("Record a completed refund").click()
        seller.get_by_label("Amount in paise").fill("200")
        seller.get_by_label("I already returned").check()
        seller.get_by_text("Record refund", exact=True).click()
        expect(seller.get_by_text("Manual refund", exact=False)).to_be_visible()
        seller.get_by_text("Printers", exact=True).click()
        expect(seller.get_by_text("Recent print jobs")).to_be_visible()
        seller.get_by_text("Sign out").click()
        seller.get_by_label("Password").fill(password)
        seller.get_by_text("Sign in", exact=True).click()
        seller.get_by_text("New walk-in").click()
        seller.get_by_label("Choose files").set_input_files(image)
        seller.get_by_text("Add files").click()
        seller.get_by_text("Review price").click()
        seller.get_by_text("Confirm order").click()
        expect(seller.get_by_text("Unpaid · CASH", exact=False)).to_be_visible()
        assert "/admin/orders/" in seller.url
        seller.get_by_text("Close this order").click()
        seller.get_by_label("I checked that no funds").check()
        seller.get_by_text("Decline order", exact=True).click()
        expect(seller.get_by_text("Order declined")).to_be_visible()
        seller.set_viewport_size({"width": 375, "height": 820})
        seller.get_by_role("link", name="Reports").click()
        expect(seller.get_by_role("heading", name="Books and stock")).to_be_visible()
        shot(seller, "books")
        seller.get_by_label("Description").fill("Binding")
        seller.get_by_label("Amount in paise").fill("350")
        seller.get_by_label("I verified this transaction").check()
        seller.get_by_text("Save entry").click()
        expect(seller.get_by_text("Expense \u00b7 Binding")).to_be_visible()
        seller.get_by_role("link", name="Team", exact=True).click()
        expect(seller.get_by_label("Staff login")).to_be_visible()
        assert seller.locator("input:not([type=hidden]):not(label input)").count() == 0
        seller.keyboard.press("Tab")
        assert seller.evaluate("document.activeElement.matches(':focus-visible')")
        buyer.goto(server + "/?lang=bn")
        expect(
            buyer.get_by_role(
                "link",
                name="\u09aa\u09cd\u09b0\u09bf\u09a8\u09cd\u099f \u0985\u09b0\u09cd\u09a1\u09be\u09b0 \u09b6\u09c1\u09b0\u09c1 \u0995\u09b0\u09c1\u09a8",
            )
        ).to_be_visible()
        buyer.goto(server + "/order?lang=hi")
        expect(buyer.locator('aside[lang="hi"]')).to_be_visible()
        assert not errors
        browser.close()
