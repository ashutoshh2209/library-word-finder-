"""Environment configuration and commercial license policy helpers."""

from __future__ import annotations

import re
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_TOKEN_SPLIT_RE = re.compile(r"[-_\s/]+")
_VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")
_ALLOWED_CC_BY_QUALIFIERS: frozenset[str] = frozenset({"sa", "nd"})


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./data/catalog.db"
    index_dir: Path = Path("./data/indexes")
    catalog_path: Path = Path("./data/catalog.json")
    commercial_mode: bool = False
    allowed_origins: str = "http://localhost:5173,http://localhost:3000"
    public_app_url: str = "http://localhost:5173"
    request_rate_limit_per_min: int = 10

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def public_app_url_clean(self) -> str:
        return self.public_app_url.strip().rstrip("/")


def is_license_commercial_allowed(license_name: str) -> bool:
    """Return True only for explicitly commercial-friendly license identifiers.

    Uses normalized token matching (splitting on ``-``, ``_``, whitespace, ``/``)
    rather than substring checks. Follows a **default-deny** policy when
    ``COMMERCIAL_MODE=true``:

    - Blocked: empty strings, anything containing standalone token ``nc``
      (e.g., ``CC-BY-NC-4.0``, ``CC-BY-NC-SA-4.0``, ``CC-BY-NC-ND-4.0``), and
      any unknown or unverified license string.
    - Allowed: ``public domain`` / ``public_domain``, ``cc0`` (e.g., ``CC0-1.0``),
      ``cc-by`` (e.g., ``CC-BY-4.0``, ``CC-BY-SA-4.0``, ``CC-BY-ND-4.0``), and
      ``publisher_agreement``.
    """
    tokens = [tok for tok in _TOKEN_SPLIT_RE.split(license_name.strip().lower()) if tok]
    if not tokens:
        return False

    if "nc" in tokens:
        return False

    if tokens == ["public", "domain"] or tokens == ["publisher", "agreement"]:
        return True

    if tokens[0] == "cc0":
        return len(tokens) == 1 or (len(tokens) == 2 and bool(_VERSION_RE.match(tokens[1])))

    if len(tokens) >= 2 and tokens[0] == "cc" and tokens[1] == "by":
        return all(
            tok in _ALLOWED_CC_BY_QUALIFIERS or bool(_VERSION_RE.match(tok))
            for tok in tokens[2:]
        )

    return False
