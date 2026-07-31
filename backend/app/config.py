from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

# Load from repo root .env
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
load_dotenv(os.path.join(_ROOT, ".env"))


@lru_cache
def get_settings() -> "Settings":
    return Settings()


class Settings:
    clickhouse_host: str = os.getenv("CLICKHOUSE_HOST", "localhost")
    clickhouse_port: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    clickhouse_user: str = os.getenv("CLICKHOUSE_USER", "default")
    clickhouse_password: str = os.getenv("CLICKHOUSE_PASSWORD", "")
    clickhouse_database: str = os.getenv("CLICKHOUSE_DATABASE", "default")
    clickhouse_secure: bool = os.getenv("CLICKHOUSE_SECURE", "false").lower() in (
        "1",
        "true",
        "yes",
    )

    google_cloud_project: str = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    google_cloud_location: str = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-pro")

    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
        if o.strip()
    ]
    port: int = int(os.getenv("PORT", "8080"))

    # When true, tools route SELECT queries through mcp-clickhouse (hackathon requirement).
    # Falls back to clickhouse-connect if MCP is unavailable.
    use_mcp: bool = os.getenv("USE_MCP", "true").lower() in ("1", "true", "yes")
