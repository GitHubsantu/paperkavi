import json
import os
import secrets
import struct
import subprocess
from threading import Timer
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.core.config import ROOT, Settings
from app.db.models import Printer
from app.printing.artifact import Manifest
from app.printing.queue import Work
from app.services.shop import digest

AGENT = ROOT / "printer-agent/src/bin/Release/net10.0-windows/PaperKavi.Agent.exe"


def exchange(
    settings: Settings, request: dict[str, Any], *, dispatch: bool = False
) -> dict[str, Any]:
    if os.name != "nt" or not AGENT.is_file():
        raise RuntimeError("Build the Windows agent first.")
    pipe = secrets.token_hex(16)
    secret = secrets.token_hex(32)
    boot = json.dumps({"pipe": pipe, "secret": secret, "root": str(settings.data_dir)})
    message = json.dumps({"secret": secret, **request}).encode()
    args = [str(AGENT)]
    if dispatch:
        args.append("--dispatch")
    with subprocess.Popen(
        args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as child:
        timer = Timer(240 if dispatch else 30, child.kill)
        timer.start()
        try:
            assert child.stdin and child.stdout
            child.stdin.write(boot.encode() + b"\n")
            child.stdin.close()
            if child.stdout.readline(32).strip() != b"ready":
                raise RuntimeError("Agent unavailable")
            with open("\\\\.\\pipe\\paperkavi-" + pipe, "r+b", buffering=0) as stream:
                packet = struct.pack("<I", len(message)) + message
                if stream.write(packet) != len(packet):
                    raise RuntimeError("Incomplete message")
                header = stream.read(4)
                if len(header) != 4:
                    raise RuntimeError("Agent rejected the request")
                length = struct.unpack("<I", header)[0]
                if not 0 < length <= 1_048_576:
                    raise RuntimeError("Invalid reply")
                response = bytearray()
                while len(response) < length:
                    chunk = stream.read(length - len(response))
                    if not chunk:
                        raise RuntimeError("Incomplete agent reply")
                    response.extend(chunk)
            if child.wait(timeout=5) != 0:
                raise RuntimeError("Agent error")
            result = json.loads(response)
            if not isinstance(result, dict):
                raise RuntimeError("Invalid reply")
            return result
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()


def discover(engine: Engine, settings: Settings) -> int:
    devices = exchange(settings, {"action": "list"})["printers"]
    with Session(engine.execution_options(write=True)) as db, db.begin():
        for old in db.scalars(select(Printer).where(Printer.id != "fake")):
            old.available = False
        for item in devices:
            name = item.pop("name")
            db.merge(
                Printer(
                    id=digest(name),
                    name=name,
                    available=True,
                    a4=item.pop("a4"),
                    colour=item.pop("colour"),
                    duplex=item.pop("duplex"),
                    capabilities=json.dumps(item),
                )
            )
    return len(devices)


def submit(settings: Settings, work: Work, manifest: Manifest) -> str:
    if work.printer.id == "fake" or work.printer.id != digest(work.printer.name):
        raise ValueError("Printer identity mismatch")
    reply = exchange(
        settings,
        {"action": "submit", "printer": work.printer.name, "manifest": manifest.model_dump()},
        dispatch=True,
    )
    if not isinstance(reply.get("job"), int) or reply["job"] <= 0:
        raise RuntimeError("No spool ID")
    return str(reply["job"])
