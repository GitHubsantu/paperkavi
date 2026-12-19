import os
from pathlib import Path

from PIL import IcoImagePlugin, Image
from playwright.sync_api import sync_playwright

from app.core.config import ROOT, Settings


def test_icons() -> None:
    brand = ROOT / "app/static/brand"
    for side in [192, 512]:
        with Image.open(brand / f"icon-{side}.png") as icon:
            assert icon.size == (side, side)
            assert icon.getbbox()
    for filename in (brand / "favicon.ico", ROOT / "installer/paperkavi.ico"):
        with Image.open(filename) as ico:
            assert isinstance(ico, IcoImagePlugin.IcoImageFile)
            for side in (16, 32, 48, 256):
                assert ico.ico.getimage((side, side)).getbbox()


def test_browser(server: str, migrated: Settings) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for width in [360, 390, 768, 1366]:
            page.set_viewport_size({"width": width, "height": 800})
            page.goto(server)
            assert page.get_by_role("heading", name="Shop closed").is_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.evaluate("[...document.images].every(i => i.naturalWidth > 0)")
            page.keyboard.press("Tab")
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text().strip() == "Check again"
            if output := os.getenv("PK_SCREENSHOTS"):
                page.screenshot(path=Path(output) / f"closed-{width}.png", full_page=True)
            with page.expect_navigation():
                page.keyboard.press("Enter")
        for asset in ["logo", "logo-light", "logo-dark", "favicon"]:
            page.goto(server + f"/static/brand/{asset}.svg")
            assert page.locator("svg").count() == 1
        assert not errors
        browser.close()
