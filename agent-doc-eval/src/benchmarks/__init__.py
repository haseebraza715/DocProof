from __future__ import annotations

from .base import Benchmark
from .k8s_deployment import K8sDeploymentBenchmark
from .notion_create_page import NotionCreatePageBenchmark


def get_benchmark(benchmark_id: str) -> Benchmark:
    value = benchmark_id.strip()
    for bench in _all_benchmarks():
        if bench.benchmark_id == value:
            return bench
    raise RuntimeError(f"Unknown benchmark '{benchmark_id}'. Available: {', '.join(available_benchmark_ids())}")


def available_benchmark_ids() -> list[str]:
    return [b.benchmark_id for b in _all_benchmarks()]


def _all_benchmarks() -> list[Benchmark]:
    return [NotionCreatePageBenchmark(), K8sDeploymentBenchmark()]
