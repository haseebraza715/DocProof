from __future__ import annotations

import hashlib
import itertools
import time
from pathlib import Path
from typing import Any

import requests

from .config import AppConfig

# Upper bound for honoring a server-provided Retry-After header, so a
# misbehaving server cannot stall a run indefinitely.
_MAX_RETRY_AFTER_SECONDS = 30.0


def _retry_delay(response: requests.Response | None, attempt: int) -> float:
    """Delay before the next attempt: a valid numeric Retry-After (capped),
    otherwise the linear fallback."""
    fallback = 1.5 * attempt
    if response is None:
        return fallback
    header = response.headers.get("Retry-After")
    if header is None:
        return fallback
    try:
        delay = float(header)
    except (TypeError, ValueError):
        # HTTP-date form or garbage: fall back rather than parse dates.
        return fallback
    if delay < 0:
        return fallback
    return min(delay, _MAX_RETRY_AFTER_SECONDS)


class LLMClient:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._sample_cycle: dict[str, itertools.cycle[str]] = {}
        self.sample_output_sha256: dict[str, str] = {}

    def generate(self, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        if self.config.dry_run:
            return self._load_sample_output(condition)
        return self._call_openai_compatible(prompt, system_prompt)

    def _load_sample_output(self, condition: str) -> str:
        key = condition.lower()
        if key not in self._sample_cycle:
            pattern = f"{key}_*.txt"
            files: list[Path] = sorted(self.config.sample_outputs_dir.glob(pattern))
            if not files:
                raise FileNotFoundError(
                    f"Dry-run sample outputs not found for condition '{condition}' in {self.config.sample_outputs_dir}"
                )
            outputs = []
            for path in files:
                content = path.read_bytes()
                self.sample_output_sha256[path.name] = hashlib.sha256(content).hexdigest()
                outputs.append(content.decode("utf-8"))
            self._sample_cycle[key] = itertools.cycle(outputs)
        return next(self._sample_cycle[key])

    def _call_openai_compatible(self, prompt: str, system_prompt: str) -> str:
        url = f"{self.config.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.openai_api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }

        last_error: Exception | None = None
        retryable_statuses = {429, 500, 502, 503, 504}
        for attempt in range(1, self.config.max_retries + 1):
            try:
                response = requests.post(url, headers=headers, json=body, timeout=self.config.timeout_seconds)
                if response.status_code in retryable_statuses and attempt < self.config.max_retries:
                    time.sleep(_retry_delay(response, attempt))
                    continue
                response.raise_for_status()
                try:
                    data = response.json()
                except ValueError as exc:
                    raise RuntimeError(f"LLM response is not valid JSON: {response.text[:500]!r}") from exc
                if not isinstance(data, dict):
                    raise RuntimeError(f"Unexpected LLM response shape: {data}")
                try:
                    choice = data["choices"][0]
                    finish_reason = choice.get("finish_reason")
                    if finish_reason == "length":
                        if attempt < self.config.max_retries:
                            time.sleep(1.5 * attempt)
                            continue
                        raise RuntimeError("LLM output truncated (finish_reason=length)")
                    content = choice["message"]["content"]
                    if not isinstance(content, str):
                        raise RuntimeError(f"Unexpected LLM response shape: {data}")
                    return content
                except (KeyError, IndexError, TypeError) as exc:
                    raise RuntimeError(f"Unexpected LLM response shape: {data}") from exc
            except (requests.Timeout, requests.ConnectionError) as exc:
                last_error = exc
                if attempt < self.config.max_retries:
                    time.sleep(1.5 * attempt)
                    continue
                break
            except requests.RequestException:
                raise

        raise RuntimeError(f"LLM request failed after retries: {last_error}") from last_error
