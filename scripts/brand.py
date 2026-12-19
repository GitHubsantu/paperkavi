"""Build the wordmarks, PNGs and multi-resolution Windows icons from one SVG."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from playwright.sync_api import sync_playwright

BRAND = Path(__file__).resolve().parents[1] / "app/static/brand"


def main() -> None:
    source = (BRAND / "favicon.svg").read_text()
    for name, ink, accent in [
        ("logo", "#17233c", "#2457e6"),
        ("logo-light", "#ffffff", "#adc5ff"),
        ("logo-dark", "#17233c", "#2457e6"),
    ]:
        svg = source.replace("0 0 64 64", "0 0 294 64").replace(
            "</svg>",
            f"""
<text x="76" y="47" font-family="Arial, sans-serif" font-size="46" letter-spacing="-2"
 font-weight="700" fill="{ink}">Paper<tspan fill="{accent}">Kavi</tspan></text>
</svg>""",
        )
        (BRAND / f"{name}.svg").write_text(svg, newline="\n")

    with sync_playwright() as pw, TemporaryDirectory() as temp:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 512, "height": 512})
        page.set_content('<body style="margin:0">' + source + "</body>")
        path = Path(temp) / "icon.png"
        page.screenshot(path=path, omit_background=True)
        browser.close()
        with Image.open(path) as icon:
            for size in [192, 512]:
                icon.resize((size, size), Image.Resampling.LANCZOS).save(BRAND / f"icon-{size}.png")
            sizes = [(n, n) for n in [16, 24, 32, 48, 64, 128, 256]]
            icon.save(BRAND / "favicon.ico", sizes=sizes)
            windows = BRAND.parents[2] / "installer"
            windows.mkdir(exist_ok=True)
            icon.save(windows / "paperkavi.ico", sizes=sizes)


if __name__ == "__main__":
    main()
