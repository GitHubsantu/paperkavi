"""One isolated interpreter per document. Only fixed metadata leaves this process."""

import json
import sys
import warnings
from pathlib import Path


def limits() -> None:
    ceiling = 512 * 1024**2
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [
                ("process_time", ctypes.c_int64),
                ("job_time", ctypes.c_int64),
                ("flags", wintypes.DWORD),
                ("min_ws", ctypes.c_size_t),
                ("max_ws", ctypes.c_size_t),
                ("active", wintypes.DWORD),
                ("affinity", ctypes.c_size_t),
                ("priority", wintypes.DWORD),
                ("scheduling", wintypes.DWORD),
            ]

        class Extended(ctypes.Structure):
            _fields_ = [
                ("basic", Basic),
                ("io", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t),
                ("peak_process", ctypes.c_size_t),
                ("peak_job", ctypes.c_size_t),
            ]

        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateJobObjectW.restype = wintypes.HANDLE
        job = wintypes.HANDLE(api.CreateJobObjectW(None, None))
        policy = Extended()
        policy.basic.flags = 0x100 | 0x8
        policy.basic.active = 1
        policy.process_memory = ceiling
        if (
            not job
            or not api.SetInformationJobObject(job, 9, ctypes.byref(policy), ctypes.sizeof(policy))
            or not api.AssignProcessToJobObject(job, wintypes.HANDLE(-1))
        ):
            raise OSError("Cannot limit process")
    else:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (ceiling, ceiling))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))


def inspect() -> None:
    from PIL import Image, ImageOps

    source = Path("original")
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    Image.MAX_IMAGE_PIXELS = 24_000_000
    with source.open("rb") as file:
        pdf = file.read(5) == b"%PDF-"
    if pdf:
        import pypdfium2 as pdfium
        from pypdf import PdfReader

        reader = PdfReader(source, strict=True)
        if reader.is_encrypted:
            raise ValueError
        root = reader.root_object
        if any(key in root for key in ("/OpenAction", "/AA", "/AcroForm", "/Names", "/Collection")):
            raise ValueError
        with pdfium.PdfDocument(str(source)) as doc:
            pages = len(doc)
            if not 1 <= pages <= 200 or pages != len(reader.pages):
                raise ValueError
            for index in range(pages):
                w, h = doc.get_page_size(index)
                if not (1 <= w <= 14400 and 1 <= h <= 14400):
                    raise ValueError
            page = doc[0]
            width, height = page.get_size()
            thumb = (
                page.render(scale=min(2, 480 / max(width, height)), draw_annots=False)
                .to_pil()
                .copy()
            )
            page.close()
        kind = "pdf"
    else:
        formats = ["JPEG", "PNG", "WEBP"]
        with Image.open(source, formats=formats) as check:
            check.verify()
        with Image.open(source, formats=formats) as image:
            if getattr(image, "is_animated", False) or image.format is None:
                raise ValueError
            kind = image.format.lower()
            thumb = ImageOps.exif_transpose(image)
            width, height = thumb.size
            thumb.thumbnail((480, 480))
        pages = 1
    thumb.info.clear()
    thumb.convert("RGB").save("preview.jpg", quality=82)
    print(json.dumps([kind, pages, round(width), round(height)]))


if __name__ == "__main__":
    limits()
    inspect()
