"""Application configuration, read from environment variables.

Values come from the process environment, or from a `backend/.env` file
(loaded with python-dotenv). Secrets are never hardcoded: if a required
secret is missing, the application refuses to start with a clear message.
"""

import os
import re
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]

# Existing environment variables win over the .env file (override=False),
# which lets tests and deployments inject their own values.
load_dotenv(BACKEND_DIR / ".env", override=False)


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable {name}. "
            "Copy backend/.env.exemple to backend/.env and fill it in."
        )
    if len(value) < 32:
        raise RuntimeError(f"{name} must be at least 32 characters long.")
    return value


_ORIGIN_RE = re.compile(r"^https?://[A-Za-z0-9.\-]+(:\d{1,5})?$")


def parse_cors_origins(raw: str) -> list[str]:
    """Parse CORS_ALLOWED_ORIGINS (comma-separated, exact origins only).

    Audit fix H3: wildcards are refused. Each entry must be an exact origin
    such as http://localhost:5173 (scheme + host + optional port, no path,
    no trailing slash), because browsers compare origins character by character.
    """
    origins = []
    for item in raw.split(","):
        origin = item.strip()
        if not origin:
            continue
        if "*" in origin:
            raise RuntimeError("CORS_ALLOWED_ORIGINS must not contain wildcards ('*')")
        if not _ORIGIN_RE.match(origin):
            raise RuntimeError(
                f"Invalid origin in CORS_ALLOWED_ORIGINS: {origin!r} "
                "(expected e.g. http://localhost:5173, without path or trailing slash)"
            )
        origins.append(origin)
    return origins


class Settings:
    """All configuration values in one place."""

    def __init__(self) -> None:
        default_db = BACKEND_DIR / "database" / "duoskills.db"
        self.database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{default_db}")

        # Authentication (JWT access tokens)
        self.jwt_secret_key: str = _required("JWT_SECRET_KEY")
        self.jwt_algorithm: str = "HS256"
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
        )

        # Digital signatures (HMAC key, deliberately separate from the JWT key)
        self.signature_secret_key: str = _required("SIGNATURE_SECRET_KEY")
        self.signature_key_id: str = os.getenv("SIGNATURE_KEY_ID", "server-hmac-v1")

        # Browser origins allowed to call the API (empty = no cross-origin access)
        self.cors_allowed_origins: list[str] = parse_cors_origins(
            os.getenv("CORS_ALLOWED_ORIGINS", "")
        )

        # Uploaded documents
        self.document_storage_dir: Path = Path(
            os.getenv("DOCUMENT_STORAGE_DIR", str(BACKEND_DIR / "storage" / "documents"))
        )
        self.max_upload_size_bytes: int = int(
            os.getenv("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024))
        )


settings = Settings()
