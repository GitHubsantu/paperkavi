import hashlib
import secrets
import time
from datetime import datetime
from pathlib import Path
from typing import Self
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Audit, Login, Owner, Service, Shop

SERVICES = {"mono": "Black & white", "colour": "Full colour"}
PASSWORD = PasswordHasher()
CLOCK = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class Problem(Exception):
    def __init__(self, message: str = "This page is unavailable.", status: int = 404):
        self.message = message
        self.status = status


class Preferences(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    instructions: str = Field(default="", max_length=250)
    opens: str = Field(pattern=CLOCK)
    closes: str = Field(pattern=CLOCK)
    mono: int = Field(ge=1, le=100000)
    colour: int = Field(ge=1, le=100000)
    enable_mono: bool = False
    enable_colour: bool = False
    closed: bool = False
    upi: bool = False

    @model_validator(mode="after")
    def valid_shop(self) -> Self:
        if self.opens >= self.closes or not (self.enable_mono or self.enable_colour):
            raise ValueError("Choose a service and valid daily hours")
        return self


def now() -> int:
    return int(time.time())


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def audit(db: Session, action: str, subject: str) -> None:
    db.add(Audit(actor=1, action=action, subject=subject, at=now()))


def code_path(settings: Settings) -> Path:
    return settings.data_dir / "setup-code.txt"


def issue_code(settings: Settings) -> None:
    path = code_path(settings)
    if not path.exists():
        try:
            with path.open("x", encoding="ascii") as file:
                file.write(secrets.token_urlsafe(24))
            path.chmod(0o600)
        except FileExistsError:
            pass


def authenticate(db: Session, password: str) -> None:
    owner = db.get(Owner, 1)
    if not owner or not 1 <= len(password) <= 128:
        raise Problem("Sign-in failed.", 401)
    try:
        PASSWORD.verify(owner.password, password)
    except VerificationError as exc:
        raise Problem("Sign-in failed.", 401) from exc


def configure(
    db: Session, settings: Settings, prefs: Preferences, hashed: str | None = None
) -> None:
    shop = db.get(Shop, 1)
    if hashed:
        if shop:
            raise Problem("Setup already complete.", 409)
        shop = Shop(id=1, timezone=settings.timezone, version=0)
        db.add(shop)
    if shop is None:
        raise Problem()
    shop.name, shop.instructions = prefs.name, prefs.instructions
    shop.opens, shop.closes = prefs.opens, prefs.closes
    shop.upi, shop.closed = prefs.upi, prefs.closed
    shop.version += 1
    db.flush()
    if hashed:
        db.add(Owner(id=1, password=hashed))
        db.flush()
    for key in SERVICES:
        db.merge(
            Service(key=key, enabled=getattr(prefs, "enable_" + key), rate=getattr(prefs, key))
        )
    audit(db, "setup" if hashed else "settings", str(shop.version))


def setup_password(settings: Settings, code: str, password: str) -> str:
    path = code_path(settings)
    if (
        not path.is_file()
        or path.is_symlink()
        or not code.strip()
        or not secrets.compare_digest(
            digest(path.read_text(encoding="ascii")), digest(code.strip())
        )
    ):
        raise Problem("Check the setup code on this PC.", 403)
    if not 12 <= len(password) <= 128 or not password.strip():
        raise Problem("Choose a password of 12 to 128 characters.", 422)
    return PASSWORD.hash(password)


def create_login(db: Session, owner: bool) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        Login(
            digest=digest(token),
            owner_id=1 if owner else None,
            expires=now() + (28800 if owner else 3600),
        )
    )
    return token


def valid(db: Session, holder: str, owner: bool) -> bool:
    login = db.get(Login, holder)
    return bool(login and login.expires > now() and (login.owner_id == 1) == owner)


def require(db: Session, holder: str, owner: bool) -> None:
    if not valid(db, holder, owner):
        raise Problem("Your session expired. Please start again.", 401)


def is_open(shop: Shop | None) -> bool:
    if not shop or shop.closed:
        return False
    clock = datetime.now(ZoneInfo(shop.timezone)).strftime("%H:%M")
    return shop.opens <= clock <= shop.closes


def require_open(db: Session, owner: bool) -> Shop:
    shop = db.get(Shop, 1)
    if shop is None or (not owner and not is_open(shop)):
        raise Problem("The shop is closed for new orders.", 409)
    return shop


def rates(db: Session, all_rates: bool = False) -> dict[str, Service]:
    return {s.key: s for s in db.scalars(select(Service)) if all_rates or s.enabled}
