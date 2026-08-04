from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_timestamp_slug(now: datetime | None = None) -> str:
    ts = now or datetime.now(timezone.utc)
    return ts.strftime("%Y%m%d_%H%M%S")


def resolve_run_dir(root_dir: Path, out_dir: str | None, timestamp: str | None = None) -> Path:
    if out_dir:
        return Path(out_dir).expanduser().resolve()
    slug = timestamp or utc_timestamp_slug()
    return (root_dir / "reports" / "runs" / slug).resolve()


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def safe_write_text(path: Path, text: str) -> None:
    ensure_dir(path.parent)
    path.write_text(text, encoding="utf-8")


def safe_write_json(path: Path, payload: dict[str, Any]) -> None:
    safe_write_text(path, json.dumps(payload, indent=2))
