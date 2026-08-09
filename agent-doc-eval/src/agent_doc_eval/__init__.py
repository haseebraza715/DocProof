"""llm-doc-evaluator: benchmark-driven documentation reliability evaluation."""

from __future__ import annotations

from .benchmarks import available_benchmark_ids, get_benchmark
from .config import AppConfig, load_config
from .scorer import ScoreResult, score_output, summarize_condition, to_serializable_score
from .thresholds import ThresholdGateResult, evaluate_thresholds, gate_exit_code

__version__ = "0.1.0"

__all__ = [
    "AppConfig",
    "ScoreResult",
    "ThresholdGateResult",
    "__version__",
    "available_benchmark_ids",
    "evaluate_thresholds",
    "gate_exit_code",
    "get_benchmark",
    "load_config",
    "score_output",
    "summarize_condition",
    "to_serializable_score",
]
