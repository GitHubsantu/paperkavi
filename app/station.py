"""Foreground Windows station with two independent local listeners."""

import logging
import socket
import sys
import threading
import time
from contextlib import ExitStack
from logging.handlers import RotatingFileHandler

import httpx
import uvicorn

from app.core.config import Settings
from app.db.engine import connect, current_schema, ready
from app.main import create_app
from app.maintenance import cleanup, validate


def run(config: Settings) -> None:
    engine = connect(config)
    try:
        if not ready(engine, current_schema()):
            raise SystemExit("Check migration level before startup")
    finally:
        engine.dispose()
    log = config.data_dir / "station.log"
    stop = config.data_dir / "stop.request"
    for path in (log, stop, *(log.with_suffix(f".log.{n}") for n in range(1, 4))):
        validate(path)
    logger = logging.getLogger("station")
    logger.setLevel(logging.INFO)
    with ExitStack() as stack:
        handler = RotatingFileHandler(log, maxBytes=256000, backupCount=3, encoding="utf8")
        stack.callback(handler.close)
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
        stack.callback(logger.removeHandler, handler)
        servers = []
        for port in (8000, 8001):
            sock = stack.enter_context(socket.socket())
            sock.bind(("127.0.0.1", port))
            server = uvicorn.Server(
                uvicorn.Config(
                    create_app(config, owner=port == 8001),
                    access_log=False,
                    proxy_headers=False,
                    limit_concurrency=64,
                    log_level="critical",
                    timeout_graceful_shutdown=90,
                )
            )
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
            servers.append((server, thread))
        stop.unlink(missing_ok=True)
        for _, thread in servers:
            thread.start()
        try:
            logger.info("Starting local listeners")
            deadline = time.monotonic() + 5
            while not stop.exists():
                if not all(thread.is_alive() for _, thread in servers):
                    raise SystemExit("Listener stopped unexpectedly")
                if time.monotonic() >= deadline:
                    try:
                        logger.info("Retention batch count %d", cleanup(config, True))
                    except Exception:
                        logger.error("Retention failed. Check storage and database.")
                    deadline = time.monotonic() + 3600
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            for server, _ in servers:
                server.should_exit = True
            for _, thread in servers:
                thread.join()
            stop.unlink(missing_ok=True)
            logger.info("Stopped local listeners")


def main() -> None:
    settings = Settings()
    match sys.argv[1:]:
        case ["start"]:
            run(settings)
        case ["stop"]:
            path = settings.data_dir / "stop.request"
            validate(path)
            path.touch()
            print("Stop requested. Wait for both listeners to exit.")
        case ["health"]:
            with httpx.Client(trust_env=False, timeout=3) as client:
                for host in ("127.0.0.1:8000", "localhost:8001"):
                    response = client.get("http://" + host + "/health/ready")
                    response.raise_for_status()
                    if response.json() != {"status": "ready"}:
                        raise SystemExit("Unexpected readiness response")
            print("Both local listeners ready")
        case _:
            raise SystemExit("Usage: python -m app.station start|health|stop")


if __name__ == "__main__":
    main()
