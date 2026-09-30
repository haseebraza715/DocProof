from __future__ import annotations

import json
from pathlib import Path
from typing import ClassVar

from ..prompts import build_opt_prompt, build_raw_prompt
from ..scorer import ScoreResult, score_output
from .base import Benchmark


class NotionCreatePageBenchmark(Benchmark):
    benchmark_id = "notion_create_page"
    display_name = "Notion Create Page"
    suggestions_map: ClassVar[dict[str, str]] = {}
    system_prompt = "Generate Python code containing valid Notion JSON payloads that strictly follow the provided specification."

    def load_inputs(self, data_dir: Path) -> dict:
        raw_doc_path = data_dir / "raw_doc.txt"
        opt_doc_path = data_dir / "opt_doc.json"
        task_path = data_dir / "task.txt"

        try:
            raw_doc = raw_doc_path.read_text(encoding="utf-8")
            opt_doc = json.loads(opt_doc_path.read_text(encoding="utf-8"))
            task = task_path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise RuntimeError(f"Missing required input file: {exc.filename}") from exc
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSON in {opt_doc_path}: {exc}") from exc

        return {"task": task, "raw_doc": raw_doc, "opt_doc": opt_doc}

    def build_prompts(self, task: str, raw_doc: str, opt_doc: dict) -> dict[str, str]:
        return {
            "RAW": build_raw_prompt(task_text=task, raw_doc_text=raw_doc),
            "OPT": build_opt_prompt(task_text=task, opt_doc_data=opt_doc),
        }

    def score_output(self, condition: str, output_text: str) -> ScoreResult:
        return score_output(output_text)

    def sample_outputs_dir(self, data_dir: Path) -> Path:
        return data_dir / "fixtures" / "v2" / self.benchmark_id
