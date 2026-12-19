"""Run as an isolated module with a private working directory."""

import json
import sys
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageOps

from app.printing.plan import GRIDS
from app.processing.inspect_media import limits

SIZE = (1240, 1754)


def compose(
    groups: list[list[int]],
    nup: int,
    mono: bool,
    read: Callable[[int, tuple[int, int]], Image.Image],
) -> None:
    cols, rows = GRIDS[nup]
    cell = (SIZE[0] // cols, SIZE[1] // rows)
    for index, group in enumerate(groups):
        sheet = Image.new("RGB", SIZE, "white")
        for offset, page in enumerate(group):
            image = read(page, cell)
            resized = ImageOps.contain(image, cell, method=Image.Resampling.LANCZOS)
            x = (offset % cols) * cell[0] + (cell[0] - resized.width) // 2
            y = (offset // cols) * cell[1] + (cell[1] - resized.height) // 2
            sheet.paste(resized, (x, y))
            image.close()
        if mono:
            sheet = sheet.convert("L")
        sheet.save(f"{index}.png", compress_level=2)


def render() -> None:
    import pypdfium2 as pdfium

    spec = json.load(sys.stdin)
    source = Path(spec["source"])
    groups = spec["groups"]
    if spec["kind"] == "pdf":
        with pdfium.PdfDocument(str(source)) as doc:

            def page_image(number: int, cell: tuple[int, int]) -> Image.Image:
                page = doc[number - 1]
                try:
                    width, height = page.get_size()
                    scale = min(cell[0] / width, cell[1] / height)
                    result: Image.Image = (
                        page.render(scale=scale, draw_annots=False).to_pil().copy()
                    )
                    return result
                finally:
                    page.close()

            compose(groups, spec["nup"], spec["mono"], page_image)
    else:

        def photo(number: int, cell: tuple[int, int]) -> Image.Image:
            with Image.open(source, formats=["JPEG", "PNG", "WEBP"]) as raw:
                if raw.width * raw.height > 24_000_000:
                    raise ValueError
                image = ImageOps.exif_transpose(raw)
                if image.mode in ("RGBA", "LA", "P"):
                    rgba = image.convert("RGBA")
                    background = Image.new("RGB", image.size, "white")
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    return background
                return image.convert("RGB")

        compose(groups, spec["nup"], spec["mono"], photo)


if __name__ == "__main__":
    limits()
    render()
