from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

from ..scorer import ScoreResult


class Benchmark(ABC):
    benchmark_id: ClassVar[str]
    display_name: ClassVar[str]
    suggestions_map: ClassVar[dict[str, str]]
    system_prompt: ClassVar[str]

    @abstractmethod
    def load_inputs(self, data_dir: Path) -> dict:
        raise NotImplementedError

    @abstractmethod
    def build_prompts(self, task: str, raw_doc: str, opt_doc: dict) -> dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def score_output(self, condition: str, output_text: str) -> ScoreResult:
        raise NotImplementedError

    @abstractmethod
    def sample_outputs_dir(self, data_dir: Path) -> Path:
        raise NotImplementedError
