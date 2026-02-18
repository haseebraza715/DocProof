from __future__ import annotations

import itertools
import time
from pathlib import Path
from typing import Dict, List

import requests

from .config import AppConfig


class LLMClient:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._sample_cycle: Dict[str, itertools.cycle[str]] = {}

    def generate(self, prompt: str, condition: str, trial_index: int) -> str:
        if self.config.dry_run:
            return self._load_sample_output(condition)
        return self._call_openai_compatible(prompt)

    def _load_sample_output(self, condition: str) -> str:
        key = condition.lower()
        if key not in self._sample_cycle:
            pattern = f"{key}_*.txt"
            files: List[Path] = sorted(self.config.sample_outputs_dir.glob(pattern))
            if not files:
                raise FileNotFoundError(
                    f"Dry-run sample outputs not found for condition '{condition}' in {self.config.sample_outputs_dir}"
                )
            outputs = [p.read_text(encoding="utf-8") for p in files]
            self._sample_cycle[key] = itertools.cycle(outputs)
        return next(self._sample_cycle[key])

    def _call_openai_compatible(self, prompt: str) -> str:
        url = f"{self.config.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.openai_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": "You generate valid JSON payloads that strictly follow provided specs."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 2000,
        }

        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = requests.post(url, headers=headers, json=body, timeout=self.config.timeout_seconds)
                if response.status_code in {429, 500, 502, 503, 504} and attempt < 3:
                    time.sleep(1.5 * attempt)
                    continue
                response.raise_for_status()
                data = response.json()
                try:
                    choice = data["choices"][0]
                    finish_reason = choice.get("finish_reason")
                    if finish_reason == "length":
                        if attempt < 3:
                            time.sleep(1.5 * attempt)
                            continue
                        raise RuntimeError("LLM output truncated (finish_reason=length)")
                    return choice["message"]["content"]
                except (KeyError, IndexError, TypeError) as exc:
                    raise RuntimeError(f"Unexpected LLM response shape: {data}") from exc
            except requests.RequestException as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(1.5 * attempt)
                    continue
                break

        raise RuntimeError(f"LLM request failed after retries: {last_error}") from last_error
