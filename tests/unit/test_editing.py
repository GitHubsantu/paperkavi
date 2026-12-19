import io
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter

from app.core.config import Settings
from app.processing import scan
from app.processing.edit import Edit, card_boxes, modify, transform
from app.services.conversion import convert, recognize, validate_office
from app.services.shop import Problem


def test_crop() -> None:
    source = Image.new("RGB", (1000, 500))
    image, score = modify(
        source, Edit(action="image", left=20, right=80, top=10, bottom=50, rotate=90, mode="gray")
    )
    assert image.size == (200, 600) and image.mode == "L" and score is None
    assert source.size == (1000, 500)
    with pytest.raises(ValueError):
        modify(source, Edit(action="image", left=70, right=50))
    with pytest.raises(ValueError):
        scan.validate([(0, 0), (1, 1), (1, 0), (0, 1)])


def test_scan() -> None:
    pytest.importorskip("cv2")
    source = Image.new("RGB", (600, 480), "#202020")
    with pytest.raises(ValueError):
        scan.detect(source)
    ImageDraw.Draw(source).polygon([(45, 40), (550, 30), (565, 411), (35, 440)], fill="white")
    image, score = modify(source, Edit(action="scan", mode="mono"))
    assert score and 0.5 < score < 0.9
    assert 505 <= image.width <= 540 and 390 <= image.height <= 420
    manual, _ = modify(source, Edit(action="scan", corners="0,0,100,0,100,100,0,100"))
    assert manual.size == source.size


def test_card(tmp_path: Path) -> None:
    opts = Edit(action="card")
    assert card_boxes(opts, 2)[0] == (236, 236, 1011, 638)
    with pytest.raises(ValueError):
        card_boxes(Edit(action="card", height=125, gap=50), 2)
    source = tmp_path / "card.png"
    target = tmp_path / "out.pdf"
    Image.new("RGB", (300, 190), "navy").save(source)
    transform([source, source], opts, target)
    box = PdfReader(target).pages[0].mediabox
    assert abs(float(box.width) * 25.4 / 72 - 210) < 0.1
    assert abs(float(box.height) * 25.4 / 72 - 297) < 0.1


def test_pdf(tmp_path: Path) -> None:
    files = []
    for i in range(2):
        writer = PdfWriter()
        for w in range(3):
            writer.add_blank_page(width=300 + 10 * i + w, height=400)
        path = tmp_path / f"doc{i}.pdf"
        writer.write(path)
        files.append(path)
    original = files[0].read_bytes()
    output = tmp_path / "result.pdf"
    transform(files, Edit(action="pdf", pages="3,1", rotate=90, compress=True), output)
    pages = PdfReader(output).pages
    assert [int(page.mediabox.width) for page in pages] == [302, 300, 310, 311, 312]
    assert all(page.rotation == 90 for page in pages)
    assert files[0].read_bytes() == original


def office(tmp_path: Path, extra: str = "", payload: bytes = b"<root/>") -> Path:
    source = tmp_path / "fixture.docx"
    with ZipFile(source, "w") as archive:
        archive.writestr("[Content_Types].xml", "<types/>")
        archive.writestr("word/document.xml", payload)
        if extra:
            archive.writestr(extra, b"data")
    return source


@pytest.mark.parametrize(
    ("extra", "payload"),
    [
        ("word/vbaProject.bin", b"<doc/>"),
        ("../x.xml", b"<doc/>"),
        ("", b'<Relationship TargetMode="External"/>'),
        ("", b"<!DOCTYPE unsafe>"),
        ("", b"<f>external</f>"),
    ],
)
def test_office_refusal(tmp_path: Path, extra: str, payload: bytes) -> None:
    with pytest.raises(Problem):
        validate_office(office(tmp_path, extra, payload), ".docx")


def test_missing_tools(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(Problem):
        recognize(settings, tmp_path / "a.png", "eng")
    with pytest.raises(Problem):
        convert(settings, tmp_path, io.BytesIO(), ".docx")


def test_office_arguments(settings: Settings, tmp_path: Path) -> None:
    program = tmp_path / "local tool.exe"
    program.touch()
    source = office(tmp_path)

    def fake(args: list[str], **kwargs: object) -> None:
        assert args[0] == str(program) and "--headless" in args
        assert args[1].startswith("-env:UserInstallation=file:")
        assert "shell" not in kwargs and kwargs["timeout"] == 45
        scratch = Path(str(kwargs["cwd"]))
        assert (
            "DisableMacrosExecution"
            in (scratch / "profile/user/registrymodifications.xcu").read_text()
        )
        (scratch / "source.pdf").write_bytes(b"%PDF-fake")

    with (
        patch("app.services.conversion.subprocess.run", side_effect=fake),
        source.open("rb") as stream,
    ):
        pdf = convert(settings.model_copy(update={"soffice": program}), tmp_path, stream, ".docx")
        assert pdf.read_bytes() == b"%PDF-fake"
