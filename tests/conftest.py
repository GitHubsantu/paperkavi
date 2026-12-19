import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
import uvicorn
from alembic import command

from app.core.config import Settings
from app.db.engine import migration_config
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "private")


@pytest.fixture
def migrated(settings: Settings) -> Settings:
    config = migration_config()
    config.attributes["settings"] = settings
    command.upgrade(config, "head")
    return settings


@pytest.fixture
def server(settings: Settings) -> Iterator[str]:
    config = uvicorn.Config(create_app(settings), access_log=False, proxy_headers=False)
    service = uvicorn.Server(config)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        thread = threading.Thread(target=service.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if service.started:
                    break
                time.sleep(0.05)
            assert service.started
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            service.should_exit = True
            thread.join(timeout=5)


@pytest.fixture
def client(server: str, migrated: Settings) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=server, trust_env=False) as client:
        yield client
