import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


def _parse_bool(name: str, value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value")


def _parse_positive_int(name: str, value: str, maximum: Optional[int] = None) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error
    if parsed < 1 or (maximum is not None and parsed > maximum):
        bound = f" between 1 and {maximum}" if maximum is not None else " greater than 0"
        raise ValueError(f"{name} must be{bound}")
    return parsed


@dataclass(frozen=True)
class Settings:
    environment: str
    database_path: Path
    session_secret: Optional[str]
    https_enabled: bool
    host: str
    port: int
    cookie_lifetime_seconds: int
    log_level: str

    @classmethod
    def from_env(cls, environ: Optional[Mapping[str, str]] = None) -> "Settings":
        values = os.environ if environ is None else environ
        environment = values.get("ADCOP_ENV", "development").strip().lower()
        if not environment:
            raise ValueError("ADCOP_ENV must not be empty")

        secret = values.get("ADCOP_SECRET", "").strip() or None
        if environment in {"prod", "production"} and secret is None:
            raise ValueError("ADCOP_SECRET must be set when ADCOP_ENV is production")

        database_value = values.get("ADCOP_DB", "adcop.db").strip()
        if not database_value:
            raise ValueError("ADCOP_DB must not be empty")

        host = values.get("ADCOP_HOST", "127.0.0.1").strip()
        if not host:
            raise ValueError("ADCOP_HOST must not be empty")

        port_value = values.get("ADCOP_PORT", values.get("PORT", "8000"))
        port = _parse_positive_int("ADCOP_PORT", port_value, maximum=65535)
        cookie_lifetime = _parse_positive_int(
            "ADCOP_COOKIE_LIFETIME_SECONDS",
            values.get("ADCOP_COOKIE_LIFETIME_SECONDS", "3600"),
        )

        log_level = values.get("ADCOP_LOG_LEVEL", "INFO").strip().upper()
        if log_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError("ADCOP_LOG_LEVEL must be CRITICAL, ERROR, WARNING, INFO or DEBUG")

        return cls(
            environment=environment,
            database_path=Path(database_value),
            session_secret=secret,
            https_enabled=_parse_bool("ADCOP_HTTPS", values.get("ADCOP_HTTPS", "false")),
            host=host,
            port=port,
            cookie_lifetime_seconds=cookie_lifetime,
            log_level=log_level,
        )


settings = Settings.from_env()

# Retain the former config constant for code importing it directly.
DATABASE_PATH = settings.database_path
