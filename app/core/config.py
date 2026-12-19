import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


def default_data() -> Path:
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "PaperKavi"
    return Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "paperkavi"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PAPERKAVI_", frozen=True)
    data_dir: Path = Field(default_factory=default_data)
    quota_bytes: int = Field(default=2_000_000_000, ge=1)
    public_host: str | None = None
    tunnel_host: str | None = None
    origin_secret: SecretStr | None = None
    sandbox: bool = False
    razor_key: SecretStr | None = None
    razor_secret: SecretStr | None = None
    razor_webhook: SecretStr | None = None
    razor_account: SecretStr | None = None
    payu_key: SecretStr | None = None
    payu_salt: SecretStr | None = None
    payu_return: str | None = Field(
        default=None, pattern=r"^https://[a-zA-Z0-9.-]+/api/v1/webhooks/payu$"
    )
    payu_test_email: SecretStr | None = None
    payu_test_phone: SecretStr | None = None
    upi_address: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{2,64}@[a-zA-Z]{2,32}$")
    tesseract: Path | None = None
    soffice: Path | None = None

    @field_validator("tesseract", "soffice")
    @classmethod
    def local_tool(cls, value: Path | None) -> Path | None:
        if value is not None and (
            not value.is_absolute()
            or str(value).startswith(("\\", "//"))
            or value.resolve().is_relative_to(ROOT)
        ):
            raise ValueError("Choose a trusted, external program by absolute path")
        return value

    timezone: str = "Asia/Kolkata"

    @field_validator("data_dir")
    @classmethod
    def external_storage(cls, value: Path) -> Path:
        if not value.is_absolute() or str(value).startswith(("\\\\", "//")):
            raise ValueError("Choose an absolute local directory")
        path = value.resolve()
        if path.is_relative_to(ROOT) or ROOT.is_relative_to(path):
            raise ValueError("Keep private storage separate from the checkout")
        return path

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown time zone") from exc
        return value
