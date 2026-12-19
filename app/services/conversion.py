import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile

from app.core.config import Settings
from app.services.shop import Problem

OFFICE = {".docx": "word/document.xml", ".pptx": "ppt/presentation.xml", ".xlsx": "xl/workbook.xml"}
OCR = BoundedSemaphore(1)
PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting">
<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>
<prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
</item></oor:items>"""


def validate_office(path: Path, suffix: str) -> None:
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 1500
                or sum(entry.file_size for entry in entries) > 75_000_000
                or OFFICE[suffix] not in archive.namelist()
                or "[Content_Types].xml" not in archive.namelist()
            ):
                raise ValueError
            names = set()
            for entry in entries:
                name = entry.filename.lower()
                if (
                    name in names
                    or name.startswith("/")
                    or "\\" in name
                    or ".." in name.split("/")
                    or ":" in name
                    or entry.flag_bits & 1
                    or entry.file_size > 12_000_000
                    or entry.file_size > max(1, entry.compress_size) * 150
                    or any(
                        bad in name
                        for bad in (
                            "vba",
                            "activex",
                            "embeddings",
                            "external",
                            "connections",
                            "customui",
                            "macros",
                            "scripts",
                            "oleobject",
                            "printersettings",
                        )
                    )
                ):
                    raise ValueError
                names.add(name)
                if entry.is_dir():
                    continue
                if not name.endswith((".xml", ".rels", ".png", ".jpeg", ".jpg")):
                    raise ValueError
                if name.endswith((".xml", ".rels")):
                    content = archive.read(entry).lower()
                    if any(
                        word in content
                        for word in (
                            b"\x00",
                            b"<!",
                            b"&#",
                            b"macroenabled",
                            b"targetmode",
                            b"file:",
                            b"vbaproject",
                            b"dde",
                            b"oleobject",
                            b"hyperlink",
                            b"script:",
                            b"includetext",
                            b"includepicture",
                            b"<f>",
                            b"<f ",
                        )
                    ):
                        raise ValueError
    except (BadZipFile, ValueError, KeyError, RuntimeError, NotImplementedError) as exc:
        raise Problem(
            "Only simple, unprotected Office documents without active or external content are supported. Please export a PDF.",
            422,
        ) from exc


def environment(tmp: Path) -> dict[str, str]:
    return {
        **{
            k: v
            for k, v in os.environ.items()
            if k.upper() in {"SYSTEMROOT", "WINDIR", "LANG", "LC_ALL"}
        },
        "TEMP": str(tmp),
        "TMP": str(tmp),
        "TMPDIR": str(tmp),
        "HOME": str(tmp),
        "OMP_THREAD_LIMIT": "1",
    }


def convert(settings: Settings, directory: Path, source: BinaryIO, suffix: str) -> Path:
    tool = settings.soffice
    if not tool or not tool.is_file():
        raise Problem("Local Office conversion is unavailable. Please upload a PDF.", 422)
    original = directory / ("source" + suffix)
    with original.open("xb") as output:
        shutil.copyfileobj(source, output, 256 * 1024)
    if original.stat().st_size > 50_000_000:
        raise Problem("Office file exceeds 50 MB.", 413)
    validate_office(original, suffix)
    with TemporaryDirectory(dir=directory) as tmp:
        work = Path(tmp)
        profile = work / "profile"
        (profile / "user").mkdir(parents=True)
        (profile / "user/registrymodifications.xcu").write_text(PROFILE, encoding="utf8")
        try:
            subprocess.run(
                [
                    str(tool),
                    "-env:UserInstallation=" + profile.as_uri(),
                    "--headless",
                    "--norestore",
                    "--nodefault",
                    "--nologo",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(work),
                    str(original),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=environment(work),
                cwd=work,
                timeout=45,
                check=True,
            )
            pdf = work / "source.pdf"
            if pdf.is_symlink() or not pdf.is_file() or not 0 < pdf.stat().st_size <= 50_000_000:
                raise ValueError
            target = directory / "conversion.pdf"
            pdf.replace(target)
            return target
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise Problem(
                "Office conversion failed. Export your document as a PDF and retry.", 422
            ) from exc


def recognize(settings: Settings, source: Path, language: str) -> str:
    tool = settings.tesseract
    if not tool or not tool.is_file() or language not in ("eng", "hin", "ben"):
        raise Problem("Local OCR or the requested language is unavailable.", 422)
    if not OCR.acquire(blocking=False):
        raise Problem("OCR is busy. Please try again.", 429)
    try:
        with TemporaryDirectory(dir=settings.data_dir) as tmp:
            path = Path(tmp)
            subprocess.run(
                [str(tool), str(source), str(path / "reading"), "-l", language, "--psm", "3"],
                cwd=path,
                env=environment(path),
                timeout=25,
                check=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            output = path / "reading.txt"
            if output.is_symlink() or output.stat().st_size > 1_000_000:
                raise ValueError
            return output.read_text(encoding="utf8")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise Problem(
            "OCR failed. Check the installed language pack or use the original image.", 422
        ) from exc
    finally:
        OCR.release()
