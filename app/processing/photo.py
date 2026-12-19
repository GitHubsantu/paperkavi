import hashlib
import math
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image, ImageEnhance
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader, PdfWriter, Transformation

FACE = (
    "haarcascade_frontalface_default.xml",
    "0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0",
)
EYE = ("haarcascade_eye.xml", "71cc64fc305a355dc60067880f6fbbd43dd155bd63ee3844661a1bda34b2fd8c")


class Photo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    preset: Literal["35x45", "25x35", "square", "custom"] = "35x45"
    unit: Literal["mm", "cm", "in"] = "mm"
    width: Decimal = Field(default=Decimal(35), gt=0, le=300, max_digits=7, decimal_places=4)
    height: Decimal = Field(default=Decimal(45), gt=0, le=300, max_digits=7, decimal_places=4)
    paper: Literal["a4", "4x6", "custom"] = "a4"
    paper_width: Decimal = Field(default=Decimal(210), ge=40, le=330, decimal_places=2)
    paper_height: Decimal = Field(default=Decimal(297), ge=40, le=480, decimal_places=2)
    count: int = Field(default=6, ge=1, le=100)
    dpi: int = Field(default=300, ge=150, le=600)
    margin: Decimal = Field(default=Decimal(8), ge=0, le=60, decimal_places=2)
    gap: Decimal = Field(default=Decimal(3), ge=0, le=30, decimal_places=2)
    guides: bool = False
    centre_x: float = Field(default=50, ge=0, le=100)
    centre_y: float = Field(default=50, ge=0, le=100)
    zoom: int = Field(default=100, ge=100, le=400)
    exposure: int = Field(default=100, ge=85, le=115)
    background: Literal["keep", "white", "blue"] = "keep"


@dataclass(frozen=True)
class Sheet:
    paper: tuple[float, float]
    size: tuple[float, float]
    pixels: tuple[int, int]
    capacity: int
    positions: list[tuple[float, float]]


def layout(spec: Photo) -> Sheet:
    factor = {"mm": Decimal(1), "cm": Decimal(10), "in": Decimal("25.4")}[spec.unit]
    width, height = {
        "35x45": (Decimal(35), Decimal(45)),
        "25x35": (Decimal(25), Decimal(35)),
        "square": (Decimal("50.8"), Decimal("50.8")),
        "custom": (spec.width * factor, spec.height * factor),
    }[spec.preset]
    paper_w, paper_h = {
        "a4": (Decimal(210), Decimal(297)),
        "4x6": (Decimal("101.6"), Decimal("152.4")),
        "custom": (spec.paper_width, spec.paper_height),
    }[spec.paper]
    if min(width, height) < 10 or max(width, height) > 300:
        raise ValueError("Photo dimensions must be between 10 and 300 mm.")
    cols = int((paper_w - 2 * spec.margin + spec.gap) // (width + spec.gap))
    rows = int((paper_h - 2 * spec.margin + spec.gap) // (height + spec.gap))
    if min(cols, rows) < 1 or spec.count > cols * rows:
        raise ValueError("The requested copies do not fit. Reduce copies or change the sheet.")
    pixels = (round(width * spec.dpi / Decimal("25.4")), round(height * spec.dpi / Decimal("25.4")))
    if math.prod(pixels) > 12_000_000:
        raise ValueError("Reduce the output DPI for this photo size.")
    positions = [
        (
            float(spec.margin + i % cols * (width + spec.gap)),
            float(spec.margin + i // cols * (height + spec.gap)),
        )
        for i in range(spec.count)
    ]
    return Sheet(
        (float(paper_w), float(paper_h)),
        (float(width), float(height)),
        pixels,
        cols * rows,
        positions,
    )


def crop_box(size: tuple[int, int], spec: Photo) -> tuple[int, int, int, int]:
    w, h = size
    width, height = layout(spec).size
    scale = min(w / width, h / height) * 100 / spec.zoom
    cw, ch = round(width * scale), round(height * scale)
    if min(cw, ch) < 1:
        raise ValueError("Source image too small.")
    left = max(0, min(w - cw, round(w * spec.centre_x / 100 - cw / 2)))
    top = max(0, min(h - ch, round(h * spec.centre_y / 100 - ch / 2)))
    return left, top, left + cw, top + ch


def frame(
    size: tuple[int, int],
    faces: list[tuple[int, int, int, int]],
    eyes: list[tuple[float, float]],
    spec: Photo,
) -> Photo:
    if not faces:
        raise ValueError("No clear face found. Use manual framing.")
    if len(faces) != 1:
        raise ValueError("Multiple faces detected. Crop to one person first.")
    x, y, w, h = faces[0]
    if (
        len(eyes) != 2
        or abs(eyes[0][1] - eyes[1][1]) > h * 0.12
        or abs(eyes[0][0] - eyes[1][0]) < w * 0.22
    ):
        raise ValueError("Eye placement is uncertain. Use manual framing.")
    width, height = layout(spec).size
    suggested = round(min(size[0] / width, size[1] / height) * height * 0.61 / h * 100)
    if suggested > 400 or min(w, h) < 48:
        raise ValueError("Face too small for automatic framing.")
    result = spec.model_copy(
        update={
            "centre_x": 100 * (x + w / 2) / size[0],
            "centre_y": min(100, 100 * (y + 0.56 * h) / size[1]),
            "zoom": max(100, suggested),
        }
    )
    left, top, right, bottom = crop_box(size, result)
    if left > x or top > y or right < x + w or bottom < y + h:
        raise ValueError("The face is too near an edge. Adjust the crop manually.")
    return result


def detect(image: Image.Image, spec: Photo) -> Photo:
    import cv2
    import numpy as np

    cv2.setNumThreads(1)

    def classifier(record: tuple[str, str]) -> cv2.CascadeClassifier:
        path = Path(cv2.__file__).parent / "data" / record[0]
        if hashlib.sha256(path.read_bytes()).hexdigest() != record[1]:
            raise ValueError("Unrecognized model. Use manual framing.")
        return cv2.CascadeClassifier(str(path))

    proxy = image.convert("L")
    proxy.thumbnail((960, 960))
    gray = np.asarray(proxy)
    faces = [
        (int(a), int(b), int(c), int(d))
        for a, b, c, d in classifier(FACE).detectMultiScale(gray, 1.1, 6, minSize=(40, 40))
    ]
    eyes: list[tuple[float, float]] = []
    if len(faces) == 1:
        x, y, w, h = faces[0]
        roi = gray[y : y + h, x : x + w]
        if cv2.Laplacian(roi, cv2.CV_64F).var() < 25:
            raise ValueError("Image may be blurry. Try a clearer photo.")
        eyes = [
            (a + c / 2, b + d / 2)
            for a, b, c, d in classifier(EYE).detectMultiScale(roi[: round(0.65 * h)], 1.1, 5)
        ]
    return frame(proxy.size, faces, eyes, spec)


def background(image: Image.Image, colour: str) -> Image.Image:
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    proxy = image.copy()
    proxy.thumbnail((640, 640))
    w, h = proxy.size
    mask = np.zeros((h, w), np.uint8)
    rect = (round(w * 0.08), round(h * 0.05), round(w * 0.84), round(h * 0.95))
    cv2.grabCut(
        np.asarray(proxy),
        mask,
        rect,
        np.zeros((1, 65)),
        np.zeros((1, 65)),
        4,
        cv2.GC_INIT_WITH_RECT,
    )
    keep = np.isin(mask, [cv2.GC_FGD, cv2.GC_PR_FGD])
    if not 0.2 <= keep.mean() <= 0.89 or keep[h // 4 : h // 2, w // 3 : 2 * w // 3].mean() < 0.95:
        raise ValueError("Uncertain foreground")
    alpha = Image.fromarray(keep.astype("uint8") * 255).resize(
        image.size, Image.Resampling.BILINEAR
    )
    fill = Image.new("RGB", image.size, "white" if colour == "white" else "#dbeafe")
    return Image.composite(image, fill, alpha)


def sheet_pdf(image: Image.Image, spec: Photo, target: Path) -> None:
    sheet = layout(spec)
    photo = image.crop(crop_box(image.size, spec)).resize(sheet.pixels, Image.Resampling.LANCZOS)
    if spec.exposure != 100:
        photo = ImageEnhance.Brightness(photo).enhance(spec.exposure / 100)
    if spec.background != "keep":
        photo = background(photo, spec.background)
    photo.info.clear()
    data = BytesIO()
    photo.save(data, "PDF", resolution=spec.dpi, quality=98, subsampling=0)
    stamp = PdfReader(data).pages[0]
    points = 72 / 25.4
    w, h = [mm * points for mm in sheet.size]
    resize = Transformation().scale(
        w / float(stamp.mediabox.width), h / float(stamp.mediabox.height)
    )
    writer = PdfWriter()
    page = writer.add_blank_page(width=sheet.paper[0] * points, height=sheet.paper[1] * points)
    guides = []
    tick = min(float(spec.margin), float(spec.gap) / 2, 2) * points
    for left, top in sheet.positions:
        x, y = left * points, (sheet.paper[1] - top) * points - h
        page.merge_transformed_page(stamp, resize.translate(x, y))
        if spec.guides and tick > 0:
            for a, dx in [(x, -tick), (x + w, tick)]:
                for b, dy in [(y, -tick), (y + h, tick)]:
                    guides.append(
                        f"{a + dx:.4f} {b:.4f} m {a:.4f} {b:.4f} l {a:.4f} {b + dy:.4f} l S"
                    )
    if guides:
        drawing = "q 0.35 G 0.4 w " + " ".join(guides) + " Q"
        contents = page.get_contents()
        assert contents is not None
        contents.set_data(contents.get_data() + b"\n" + drawing.encode("ascii"))
        page.replace_contents(contents)
    writer.write(target)
