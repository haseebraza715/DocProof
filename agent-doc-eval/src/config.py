from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class AppConfig:
    root_dir: Path
    data_dir: Path
    reports_dir: Path
    sample_outputs_dir: Path
    openai_api_key: str
    openai_base_url: str
    model: str
    n_trials: int
    dry_run: bool
    timeout_seconds: int


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _as_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value.strip())
    except (TypeError, ValueError):
        return default


def load_config(model_override: str | None = None, trials_override: int | None = None, force_dry_run: bool = False) -> AppConfig:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    api_key = (os.getenv("OPENAI_API_KEY") or os.getenv("OPENROUTER_API_KEY") or "").strip()
    base_url = (os.getenv("OPENAI_BASE_URL") or os.getenv("OPENROUTER_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    model = (model_override or os.getenv("OPENAI_MODEL") or os.getenv("OPENROUTER_MODEL") or "gpt-4o-mini").strip()

    n_trials_env = os.getenv("N_TRIALS")
    n_trials = trials_override if trials_override is not None else _as_int(n_trials_env, default=5)

    timeout_env = os.getenv("OPENAI_TIMEOUT_SECONDS") or os.getenv("OPENROUTER_TIMEOUT_SECONDS")
    timeout_seconds = _as_int(timeout_env, default=60)

    dry_run_env = _as_bool(os.getenv("DRY_RUN"), default=False)
    dry_run = force_dry_run or dry_run_env or not bool(api_key)

    return AppConfig(
        root_dir=root,
        data_dir=root / "data",
        reports_dir=root / "reports",
        sample_outputs_dir=root / "data" / "sample_outputs",
        openai_api_key=api_key,
        openai_base_url=base_url,
        model=model,
        n_trials=n_trials,
        dry_run=dry_run,
        timeout_seconds=timeout_seconds,
    )
