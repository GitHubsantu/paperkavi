import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import ROOT, Settings
from app.db.models import Line, Revision
from app.printing.plan import plan
from app.services.storage import media


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    key: str = Field(pattern="^[a-f0-9]{32}$")
    hashes: tuple[str, ...] = Field(min_length=1, max_length=200)
    copies: int = Field(ge=1, le=100)
    duplex: str = Field(pattern="^(single|long|short)$")
    colour: bool


def directory(settings: Settings, key: str) -> Path:
    dest = settings.data_dir / "print" / key
    if (
        not re.fullmatch("[a-f0-9]{32}", key)
        or dest.resolve() != dest
        or dest.parent.is_junction()
        or dest.is_junction()
    ):
        raise ValueError("Unsafe artifact path")
    return dest


def checksum(path: Path) -> str:
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError("Missing artifact")
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def verify(settings: Settings, manifest: Manifest) -> None:
    dest = directory(settings, manifest.key)
    for index, expected in enumerate(manifest.hashes):
        if checksum(dest / f"{index}.png") != expected:
            raise ValueError("Print artifact changed")


def prepare(settings: Settings, attempt: str, line: Line, revision: Revision) -> Manifest:
    layout = plan(revision.pages, line.copies, line.selection, line.nup, line.duplex)
    if layout.printed != line.sides * line.copies or layout.sheets != line.sheets:
        raise ValueError("Print plan mismatch")
    dest = directory(settings, attempt)
    source = media(settings, revision.id, True)
    if shutil.disk_usage(settings.data_dir).free < 100_000_000 + len(layout.groups) * 7_000_000:
        raise OSError("Low disk space")
    dest.mkdir(mode=0o700, parents=True)
    try:
        request = {
            "source": str(source),
            "kind": revision.kind,
            "groups": layout.groups,
            "nup": layout.nup,
            "mono": line.service == "mono",
        }
        # -I keeps the working directory and user site off the module search path.
        entry = "import runpy,sys; sys.path.insert(0,sys.argv[1]); runpy.run_module('app.printing.raster',run_name='__main__')"
        subprocess.run(
            [sys.executable, "-I", "-c", entry, str(ROOT)],
            cwd=dest,
            input=json.dumps(request).encode(),
            check=True,
            timeout=90,
            env={
                key: v
                for key, v in os.environ.items()
                if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL"}
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        hashes = tuple(checksum(dest / f"{index}.png") for index in range(len(layout.groups)))
        return Manifest(
            key=attempt,
            hashes=hashes,
            copies=line.copies,
            duplex=line.duplex,
            colour=line.service == "colour",
        )
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
