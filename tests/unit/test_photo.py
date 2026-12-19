from decimal import Decimal
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader

from app.processing.photo import Photo, background, crop_box, detect, frame, layout, sheet_pdf


def test_grid() -> None:
    spec = Photo(count=25)
    sheet = layout(spec)
    assert sheet.capacity == 25
    assert sheet.pixels == (413, 531)
    assert sheet.positions[-1] == (160, 200)
    with pytest.raises(ValueError):
        layout(Photo(count=26))
    small = layout(
        Photo(
            paper="4x6",
            count=4,
            preset="custom",
            unit="cm",
            width=Decimal("3.5"),
            height=Decimal("4.5"),
        )
    )
    assert small.paper == (101.6, 152.4)
    assert small.size == sheet.size
    large = layout(Photo(preset="custom", unit="in", width=Decimal(2), height=Decimal(2), count=1))
    assert large.size == (50.8, 50.8) and large.pixels == (600, 600)


def test_face_framing_and_fallback() -> None:
    opts = Photo()
    result = frame((600, 800), [(160, 180, 240, 260)], [(50, 80), (162, 84)], opts)
    x, y, right, bottom = crop_box((600, 800), result)
    assert x <= 160 and y <= 180 and right >= 400 and bottom >= 440
    assert result.zoom > 100
    for count in (0, 1, 2):
        with pytest.raises(ValueError):
            frame((600, 800), [(100, 200, 260, 260)] * count, [], opts)


def test_cpu_model_on_synthetic_input() -> None:
    pytest.importorskip("cv2")
    with pytest.raises(ValueError, match="No clear face"):
        detect(Image.new("RGB", (450, 450), "white"), Photo())
    test = Image.new("RGB", (300, 400), "blue")
    ImageDraw.Draw(test).ellipse((50, 42, 250, 365), fill="red")
    composited = background(test, "white")
    assert composited.getpixel((0, 0)) == (255, 255, 255)
    assert composited.getpixel((150, 170)) == test.getpixel((150, 170))


def test_exact_pdf(tmp_path: Path) -> None:
    import pypdfium2 as pdfium

    spec = Photo(paper="4x6", count=4, guides=True)
    source = Image.new("RGB", (700, 900), "black")
    target = tmp_path / "photo.pdf"
    sheet_pdf(source, spec, target)
    page = PdfReader(target).pages[0]
    assert float(page.mediabox.width) == pytest.approx(288)
    assert float(page.mediabox.height) == pytest.approx(432)
    assert source.size == (700, 900)
    with pdfium.PdfDocument(str(target)) as doc:
        bitmap = doc[0].render(scale=254 / 72).to_pil().convert("L")
        # At 254 DPI, ten pixels span a millimetre.
        for x in (79, 431, 459, 811):
            assert bitmap.getpixel((x, 200)) > 230
        for x in (81, 429, 461, 809):
            assert bitmap.getpixel((x, 200)) < 25
        assert bitmap.getpixel((130, 528)) < 25 and bitmap.getpixel((130, 532)) > 230
