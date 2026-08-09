"""Unit coverage for filesystem/path helpers."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent_doc_eval.utils import ensure_dir, resolve_run_dir, safe_write_json, safe_write_text, utc_timestamp_slug


def test_utc_timestamp_slug_matches_expected_format() -> None:
    slug = utc_timestamp_slug()
    assert len(slug) == len("YYYYMMDD_HHMMSS")
    assert slug[8] == "_"
    int(slug.replace("_", ""))


def test_utc_timestamp_slug_accepts_explicit_now() -> None:
    now = datetime(2026, 2, 13, 9, 30, 15, tzinfo=timezone.utc)
    assert utc_timestamp_slug(now) == "20260213_093015"


def test_resolve_run_dir_with_explicit_out_dir() -> None:
    root = Path("/tmp/root")
    out = resolve_run_dir(root, out_dir="some/dir")
    assert out == Path("some/dir").expanduser().resolve()


def test_resolve_run_dir_with_timestamp() -> None:
    root = Path("/tmp/root")
    out = resolve_run_dir(root, out_dir=None, timestamp="20260101_000000")
    assert out == (root / "reports" / "runs" / "20260101_000000").resolve()


def test_resolve_run_dir_generates_timestamp_when_missing() -> None:
    root = Path("/tmp/root")
    out = resolve_run_dir(root, out_dir=None)
    assert out.parent == (root / "reports" / "runs").resolve()
    assert out.name.replace("_", "").isdigit()


def test_ensure_dir_creates_nested_parents(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "c"
    ensure_dir(target)
    assert target.is_dir()
    ensure_dir(target)


def test_safe_write_text_creates_parent_dirs(tmp_path: Path) -> None:
    path = tmp_path / "deep" / "nested" / "file.txt"
    safe_write_text(path, "hello")
    assert path.read_text(encoding="utf-8") == "hello"


def test_safe_write_json_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "deep" / "data.json"
    payload: dict[str, Any] = {"a": [1, 2], "b": {"c": "d"}}
    safe_write_json(path, payload)
    assert json.loads(path.read_text(encoding="utf-8")) == payload


def test_safe_write_json_indent_two(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    safe_write_json(path, {"k": "v"})
    assert path.read_text(encoding="utf-8") == '{\n  "k": "v"\n}'


def test_safe_write_text_overwrites_existing(tmp_path: Path) -> None:
    path = tmp_path / "file.txt"
    safe_write_text(path, "first")
    safe_write_text(path, "second")
    assert path.read_text(encoding="utf-8") == "second"


def test_resolve_run_dir_handles_empty_out_dir_string() -> None:
    root = Path("/tmp/root")
    out = resolve_run_dir(root, out_dir="")
    assert out.parent == (root / "reports" / "runs").resolve()
