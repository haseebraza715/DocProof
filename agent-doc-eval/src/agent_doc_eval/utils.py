from __future__ import annotations

import json
import os
import tempfile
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


def reserve_run_dir(root_dir: Path, out_dir: str | None, timestamp: str) -> Path:
    path = resolve_run_dir(root_dir, out_dir, timestamp)
    if not out_dir:
        ensure_dir(path.parent)
        return Path(tempfile.mkdtemp(prefix=f"{timestamp}_", dir=path.parent))
    ensure_dir(path)
    if any((path / name).exists() for name in ("results.json", "report.md", "report.txt")):
        raise RuntimeError(f"Output directory already contains evidence: {path}. Choose a fresh directory.")
    try:
        with (path / ".docverdict-run").open("x", encoding="utf-8") as marker:
            marker.write(timestamp + "\n")
    except FileExistsError as exc:
        raise RuntimeError(f"Output directory is already reserved: {path}. Choose a fresh directory.") from exc
    return path


def safe_write_text(path: Path, text: str) -> None:
    ensure_dir(path.parent)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def safe_write_json(path: Path, payload: dict[str, Any]) -> None:
    safe_write_text(path, json.dumps(payload, indent=2))
