"""Bundle reviewed tracked files only. Run from a clean release checkout."""

import hashlib
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    files = subprocess.check_output(
        [
            "git",
            "-c",
            f"safe.directory={ROOT.as_posix()}",
            "ls-files",
            "-z",
            "--",
            "app",
            "docs",
            "migrations",
            "printer-agent",
            "station.cmd",
            "README.md",
            "SECURITY.md",
            "uv.lock",
            "pyproject.toml",
            ".python-version",
            ".env.example",
            "alembic.ini",
        ],
        cwd=ROOT,
    )
    names = set(files.decode().strip("\0").split("\0"))
    if not {"app/station.py", "app/maintenance.py", "station.cmd", "uv.lock"} <= names:
        raise ValueError("Stage and review the bundle files before packaging")
    out = ROOT / "dist" / "PaperKavi-windows.zip"
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out, "w") as archive:
        for name in sorted(names):
            path = ROOT / name
            if (
                path.resolve() != path
                or not path.is_file()
                or path.suffix.lower() in {".db", ".sqlite3", ".env", ".key", ".pem"}
            ):
                raise ValueError("Unexpected bundle path")
            data = path.read_bytes()
            if name.endswith(".cmd"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with out.open("rb") as binary:
        print("SHA256", hashlib.file_digest(binary, "sha256").hexdigest())


if __name__ == "__main__":
    main()
