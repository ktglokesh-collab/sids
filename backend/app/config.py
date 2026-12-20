"""Centralized runtime settings for ResolveIQ."""

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    demo_mode: bool = os.getenv("DEMO_MODE", "true").strip().lower() in {"1", "true", "yes"}
    db_path: Path = Path(
        os.getenv(
            "RESOLVEIQ_DB_PATH",
            str(Path(__file__).resolve().parent.parent / "resolveiq.db"),
        )
    )
    attachment_secret: str = os.getenv(
        "RESOLVEIQ_ATTACHMENT_SECRET", "demo-dev-signing-secret-change-in-prod"
    )
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    allowed_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if o.strip()
        ]
    )


settings = Settings()
