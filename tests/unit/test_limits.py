import io
import secrets
from unittest.mock import patch

import pytest
from PIL import Image

from app.core.config import Settings
from app.db.models import Revision
from app.services import orders, storage
from app.services.shop import Problem


def test_aggregate_limit() -> None:
    item = Revision(size=10_000_000)
    orders.check_cart([item] * 10)
    with pytest.raises(Problem):
        orders.check_cart([item] * 11)
    item.size = 10_000_001
    with pytest.raises(Problem):
        orders.check_cart([item] * 10)


@pytest.mark.parametrize("key", ["../other", "C:/doc", "a" * 33, "a" * 31, "g" * 32])
def test_paths(settings: Settings, key: str) -> None:
    with pytest.raises(Problem):
        storage.folder(settings, key)


@pytest.mark.parametrize("kind", ["JPEG", "WEBP"])
def test_media(settings: Settings, kind: str) -> None:
    source = io.BytesIO()
    Image.new("RGB", (126, 84), "#123456").save(source, format=kind)
    source.seek(0)
    key = secrets.token_hex(16)
    storage.folder(settings, key).mkdir(parents=True)
    revision = storage.inspect_file(settings, "test", source, "." + kind.lower(), key)
    assert (revision.width, revision.height, revision.pages) == (126, 84, 1)
    assert storage.media(settings, key, True).read_bytes() == source.getvalue()


def test_timeout(settings: Settings) -> None:
    import subprocess

    key = secrets.token_hex(16)
    storage.folder(settings, key).mkdir(parents=True)
    with (
        patch(
            "app.services.storage.subprocess.run",
            side_effect=subprocess.TimeoutExpired("check", 15),
        ),
        pytest.raises(Problem) as error,
    ):
        storage.inspect_file(settings, "test", io.BytesIO(b"file"), ".png", key)
    assert error.value.status == 422
