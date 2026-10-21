"""Runtime configuration, read from environment variables (all optional)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(env: dict, key: str, default: int) -> int:
    try:
        return int(env.get(key, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    api_token: str | None = None            # PHOENIX_API_TOKEN: if set, /api/* requires it
    max_source_kb: int = 200                # PHOENIX_MAX_SOURCE_KB: largest CVML source accepted
    max_upload_mb: int = 5                  # PHOENIX_MAX_UPLOAD_MB: largest CV file accepted by /api/import
    enable_import: bool = True              # PHOENIX_ENABLE_IMPORT: 0/false/off disables /api/import (untrusted-file parsing)
    max_concurrent: int = 2                 # PHOENIX_MAX_CONCURRENT: simultaneous heavy jobs (score/optimise/build/preview)
    rate_limit_per_min: int = 120           # PHOENIX_RATE_LIMIT_PER_MIN: per client; 0 disables
    cors_origins: tuple[str, ...] = field(default_factory=tuple)  # PHOENIX_CORS_ORIGINS: comma list; empty = same-origin only
    max_optimise_budget: int = 24           # PHOENIX_OPT_MAX_BUDGET: cap on presentation trials per request

    @property
    def max_source_bytes(self) -> int:
        return self.max_source_kb * 1024

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @classmethod
    def from_env(cls, env: dict | None = None) -> "Settings":
        env = dict(os.environ if env is None else env)
        origins = tuple(o.strip() for o in env.get("PHOENIX_CORS_ORIGINS", "").split(",") if o.strip())
        return cls(
            api_token=env.get("PHOENIX_API_TOKEN") or None,
            max_source_kb=max(1, _int(env, "PHOENIX_MAX_SOURCE_KB", 200)),
            max_upload_mb=max(1, _int(env, "PHOENIX_MAX_UPLOAD_MB", 5)),
            enable_import=env.get("PHOENIX_ENABLE_IMPORT", "1").strip().lower() not in ("0", "false", "off", "no"),
            max_concurrent=max(1, _int(env, "PHOENIX_MAX_CONCURRENT", 2)),
            rate_limit_per_min=max(0, _int(env, "PHOENIX_RATE_LIMIT_PER_MIN", 120)),
            cors_origins=origins,
            max_optimise_budget=max(1, _int(env, "PHOENIX_OPT_MAX_BUDGET", 24)),
        )
