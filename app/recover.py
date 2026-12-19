"""Offline recovery for the OS account with write access to the private data directory."""

import getpass
import sys

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Login, Owner
from app.services.shop import PASSWORD, audit


def reset(settings: Settings, password: str) -> None:
    if not 12 <= len(password) <= 128 or not password.strip():
        raise ValueError("Choose 12 to 128 characters.")
    hashed = PASSWORD.hash(password)
    engine = connect(settings)
    try:
        with Session(engine.execution_options(write=True)) as db, db.begin():
            account = db.get(Owner, 1)
            if not account:
                raise ValueError("Set up a shop first.")
            account.password = hashed
            db.execute(update(Login).where(Login.owner_id == 1).values(expires=0))
            audit(db, "password-reset", "owner")
    finally:
        engine.dispose()


if __name__ == "__main__":
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal.")
    value = getpass.getpass("New owner password: ")
    if not value or value != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords did not match.")
    if input("Type RESET to change the password and revoke all owner sessions: ") != "RESET":
        raise SystemExit("Cancelled.")
    reset(Settings(), value)
    print("Password changed. Sign in again.")
