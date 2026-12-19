import json
import sys
from pathlib import Path
from typing import Literal

from PIL import Image, ImageEnhance, ImageOps
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader, PdfWriter

from app.printing.plan import select_pages
from app.processing import photo, scan
from app.processing.inspect_media import limits


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["pdf", "image", "scan", "export", "card", "photo"]
    studio: photo.Photo | None = None
    pages: str = Field(default="all", max_length=800)
    rotate: int = Field(default=0, ge=0, le=270, multiple_of=90)
    compress: bool = False
    secondary: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    left: float = Field(default=0, ge=0, lt=100)
    top: float = Field(default=0, ge=0, lt=100)
    right: float = Field(default=100, gt=0, le=100)
    bottom: float = Field(default=100, gt=0, le=100)
    contrast: int = Field(default=100, ge=50, le=180)
    brightness: int = Field(default=100, ge=50, le=160)
    sharpness: int = Field(default=100, ge=0, le=200)
    mode: Literal["original", "gray", "mono", "adaptive"] = "original"
    corners: str = Field(default="", max_length=256)
    width: float = Field(default=85.6, ge=10, le=190)
    height: float = Field(default=54, ge=10, le=130)
    x: float = Field(default=20, ge=0, le=200)
    y: float = Field(default=20, ge=0, le=287)
    gap: float = Field(default=8, ge=0, le=100)


def load(path: Path) -> Image.Image:
    with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as source:
        if source.width * source.height > 24_000_000:
            raise ValueError
        image = ImageOps.exif_transpose(source)
        if image.mode in ("RGBA", "P", "LA"):
            rgba = image.convert("RGBA")
            bg = Image.new("RGB", image.size, "white")
            bg.paste(rgba, mask=rgba.getchannel("A"))
            return bg
        return image.convert("RGB")


def modify(image: Image.Image, opts: Edit) -> tuple[Image.Image, float | None]:
    score = None
    if opts.action == "scan":
        if opts.corners.strip():
            coords = [float(n) / 100 for n in opts.corners.split(",")]
            if len(coords) != 8:
                raise ValueError
            corners = list(zip(coords[::2], coords[1::2], strict=True))
        else:
            corners, score = scan.detect(image)
        image = scan.warp(image, corners)
    else:
        box = (
            round(image.width * opts.left / 100),
            round(image.height * opts.top / 100),
            round(image.width * opts.right / 100),
            round(image.height * opts.bottom / 100),
        )
        if box[0] >= box[2] or box[1] >= box[3]:
            raise ValueError
        image = image.crop(box)
    if opts.rotate:
        image = image.rotate(-opts.rotate, expand=True)
    if opts.mode == "gray":
        image = image.convert("L")
    elif opts.mode != "original":
        image = scan.enhance(image, opts.mode)
    for cls, value in (
        (ImageEnhance.Brightness, opts.brightness),
        (ImageEnhance.Contrast, opts.contrast),
        (ImageEnhance.Sharpness, opts.sharpness),
    ):
        if value != 100:
            image = cls(image).enhance(value / 100)
    image.info.clear()
    return image, score


def card_boxes(opts: Edit, count: int, dpi: int = 300) -> list[tuple[int, int, int, int]]:
    if opts.x + opts.width > 210 or opts.y + opts.height * count + opts.gap * (count - 1) > 297:
        raise ValueError("Outside A4")

    def px(mm: float) -> int:
        return round(mm * dpi / 25.4)

    return [
        (px(opts.x), px(opts.y + i * (opts.height + opts.gap)), px(opts.width), px(opts.height))
        for i in range(count)
    ]


def transform(sources: list[Path], opts: Edit, target: Path) -> float | None:
    if opts.action == "photo":
        if not opts.studio:
            raise ValueError
        photo.sheet_pdf(load(sources[0]), opts.studio, target)
        return None
    if opts.action == "pdf":
        writer = PdfWriter()
        for i, path in enumerate(sources):
            reader = PdfReader(path, strict=True)
            for number in select_pages(len(reader.pages), opts.pages if i == 0 else "all"):
                if len(writer.pages) >= 200:
                    raise ValueError
                page = writer.add_page(reader.pages[number - 1])
                if opts.rotate:
                    page.rotate(opts.rotate)
                if opts.compress:
                    page.compress_content_streams()
        writer.write(target)
        return None
    if opts.action == "card":
        boxes = card_boxes(opts, len(sources))
        sheet = Image.new("RGB", (2480, 3508), "white")
        for path, (x, y, w, h) in zip(sources, boxes, strict=True):
            thumb = ImageOps.contain(load(path), (w, h))
            sheet.paste(thumb, (x + (w - thumb.width) // 2, y + (h - thumb.height) // 2))
        sheet.save(target, "PDF", resolution=300, quality=96)
        return None
    result, score = modify(load(sources[0]), opts)
    if opts.action == "export":
        result.save(target, "PDF", resolution=300, quality=96)
    else:
        result.save(target, "PNG")
    return score


def preview(path: Path, number: int, kind: str, target: Path) -> None:
    if kind == "pdf":
        import pypdfium2 as pdfium

        with pdfium.PdfDocument(str(path)) as doc:
            page = doc[number - 1]
            try:
                thumb: Image.Image = (
                    page.render(scale=min(3, 1024 / max(page.get_size())), draw_annots=False)
                    .to_pil()
                    .copy()
                )
            finally:
                page.close()
    else:
        thumb = load(path)
        thumb.thumbnail((1024, 1024))
    thumb.info.clear()
    thumb.convert("RGB").save(target, "JPEG", quality=86)


if __name__ == "__main__":
    limits()
    request = json.load(sys.stdin)
    paths = list(map(Path, request["paths"]))
    dest = Path("result")
    if "detect" in request:
        spec = photo.Photo.model_validate(request["detect"])
        try:
            suggested = photo.detect(load(paths[0]), spec)
            dest.write_text(suggested.model_dump_json(), encoding="utf8")
        except ValueError as exc:
            dest.write_text(json.dumps({"warning": str(exc)}), encoding="utf8")
    elif "preview" in request:
        preview(paths[0], request["preview"], request["kind"], dest)
    else:
        score = transform(paths, Edit.model_validate(request["options"]), dest)
        print(json.dumps({"coverage": score}))
