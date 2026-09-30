from __future__ import annotations

import json
from pathlib import Path
from typing import Any, ClassVar

import yaml

from ..scorer import Check, ScoreResult
from .base import Benchmark

TOTAL_SCORE_POINTS = 200
BANNED_TOKENS = ["service", "ingress", "helm", "kustomize"]


class K8sDeploymentBenchmark(Benchmark):
    benchmark_id = "k8s_deployment"
    display_name = "Kubernetes Deployment YAML"
    system_prompt = "Generate exactly one valid Kubernetes manifest. Output ONLY YAML with no Markdown fences or explanation."
    suggestions_map: ClassVar[dict[str, str]] = {
        "yaml_parses": "Require output to be a single valid YAML manifest and forbid markdown fences.",
        "selector_match_labels": "Specify spec.selector.matchLabels.app must exactly match template label app=webapp.",
        "template_labels": "Include template.metadata.labels.app=webapp explicitly in the canonical YAML.",
        "container_name_image": "Provide exact container entry with name webapp and image nginx:1.25.",
        "container_port_8080": "Show container.ports as a list with containerPort: 8080.",
        "env_vars_exact": "Document env as a list of name/value objects including LOG_LEVEL and FEATURE_FLAG.",
        "resources_exact": "Show resources.requests and resources.limits nested under the container with exact values.",
        "readiness_probe_exact": "Place readinessProbe under the container and include exact path/port/timings.",
        "liveness_probe_exact": "Place livenessProbe under the container and include exact path/port/timings.",
        "strategy_rolling_update": "Set strategy.type to RollingUpdate and include rollingUpdate.maxSurge/maxUnavailable.",
        "security_context_non_root": "Set template.spec.securityContext.runAsNonRoot: true.",
    }

    def load_inputs(self, data_dir: Path) -> dict:
        root = data_dir / "benchmarks" / self.benchmark_id
        raw_doc_path = root / "raw_doc.txt"
        opt_doc_path = root / "opt_doc.json"
        task_path = root / "task.txt"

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
        opt_text = json.dumps(opt_doc, indent=2)
        return {
            "RAW": (
                "You are a careful Kubernetes assistant. "
                "Generate valid YAML and satisfy the task requirements exactly. "
                "Output ONLY YAML (no markdown or explanation).\n\n"
                f"TASK:\n{task.strip()}\n\n"
                "RAW DOC EXCERPT:\n"
                f"{raw_doc.strip()}\n"
            ),
            "OPT": (
                "You are a careful Kubernetes assistant. "
                "Use ONLY the provided OPT spec. Follow exact nesting and field shapes. "
                "Output ONLY YAML (no markdown or explanation).\n\n"
                f"TASK:\n{task.strip()}\n\n"
                "OPT SPEC (JSON):\n"
                f"{opt_text}\n"
            ),
        }

    def sample_outputs_dir(self, data_dir: Path) -> Path:
        return data_dir / "benchmarks" / self.benchmark_id / "sample_outputs"

    def score_output(self, condition: str, output_text: str) -> ScoreResult:
        text = self._strip_code_fences(output_text or "")
        parsed = self._parse_yaml(text)
        doc = parsed if isinstance(parsed, dict) else {}

        checks: list[Check] = []
        checks.append(Check("yaml_parses", isinstance(parsed, dict), 20))

        checks.append(Check("api_version_apps_v1", doc.get("apiVersion") == "apps/v1", 10))
        checks.append(Check("kind_deployment", doc.get("kind") == "Deployment", 10))

        raw_metadata = doc.get("metadata")
        metadata = raw_metadata if isinstance(raw_metadata, dict) else {}
        checks.append(Check("metadata_name_webapp", metadata.get("name") == "webapp", 10))
        checks.append(Check("metadata_namespace_default", metadata.get("namespace") == "default", 0))

        raw_spec = doc.get("spec")
        spec = raw_spec if isinstance(raw_spec, dict) else {}
        checks.append(Check("spec_replicas_3", type(spec.get("replicas")) is int and spec.get("replicas") == 3, 12))

        raw_selector = spec.get("selector")
        selector = raw_selector if isinstance(raw_selector, dict) else {}
        raw_match_labels = selector.get("matchLabels")
        match_labels = raw_match_labels if isinstance(raw_match_labels, dict) else {}
        checks.append(Check("selector_match_labels", match_labels.get("app") == "webapp", 12))

        raw_template = spec.get("template")
        template = raw_template if isinstance(raw_template, dict) else {}
        raw_tpl_meta = template.get("metadata")
        tpl_meta = raw_tpl_meta if isinstance(raw_tpl_meta, dict) else {}
        raw_tpl_labels = tpl_meta.get("labels")
        tpl_labels = raw_tpl_labels if isinstance(raw_tpl_labels, dict) else {}
        checks.append(Check("template_labels", tpl_labels.get("app") == "webapp", 12))

        raw_tpl_spec = template.get("spec")
        tpl_spec = raw_tpl_spec if isinstance(raw_tpl_spec, dict) else {}
        raw_containers = tpl_spec.get("containers")
        containers = raw_containers if isinstance(raw_containers, list) else []
        target = self._find_container(containers, name="webapp")

        container_ok = isinstance(target, dict) and target.get("image") == "nginx:1.25"
        checks.append(Check("container_name_image", container_ok, 16))

        port_ok = False
        if isinstance(target, dict):
            raw_ports = target.get("ports")
            if isinstance(raw_ports, list):
                for p in raw_ports:
                    if isinstance(p, dict) and type(p.get("containerPort")) is int and p.get("containerPort") == 8080:
                        port_ok = True
                        break
        checks.append(Check("container_port_8080", port_ok, 12))

        env_ok = False
        if isinstance(target, dict):
            raw_env = target.get("env")
            if isinstance(raw_env, list):
                env_map: dict[str, Any] = {}
                for item in raw_env:
                    if isinstance(item, dict) and isinstance(item.get("name"), str):
                        env_map[item["name"]] = item.get("value")
                log_ok = env_map.get("LOG_LEVEL") == "info"
                ff = env_map.get("FEATURE_FLAG")
                ff_ok = isinstance(ff, str) and ff == "true"
                env_ok = (
                    log_ok and ff_ok and len(raw_env) == 2
                    and all(isinstance(item, dict) and isinstance(item.get("value"), str) for item in raw_env)
                )
        checks.append(Check("env_vars_exact", env_ok, 16))

        resources_ok = False
        if isinstance(target, dict):
            raw_resources = target.get("resources")
            if isinstance(raw_resources, dict):
                raw_req = raw_resources.get("requests")
                req = raw_req if isinstance(raw_req, dict) else {}
                raw_lim = raw_resources.get("limits")
                lim = raw_lim if isinstance(raw_lim, dict) else {}
                resources_ok = (
                    req.get("cpu") == "100m"
                    and req.get("memory") == "128Mi"
                    and lim.get("cpu") == "500m"
                    and lim.get("memory") == "256Mi"
                )
        checks.append(Check("resources_exact", resources_ok, 16))

        readiness_ok = self._probe_ok(
            container=target,
            key="readinessProbe",
            path="/healthz",
            port=8080,
            initial_delay=5,
            period=10,
        )
        checks.append(Check("readiness_probe_exact", readiness_ok, 14))

        liveness_ok = self._probe_ok(
            container=target,
            key="livenessProbe",
            path="/live",
            port=8080,
            initial_delay=10,
            period=20,
        )
        checks.append(Check("liveness_probe_exact", liveness_ok, 14))

        strategy_ok = False
        raw_strategy = spec.get("strategy")
        strategy = raw_strategy if isinstance(raw_strategy, dict) else {}
        raw_rolling = strategy.get("rollingUpdate")
        rolling = raw_rolling if isinstance(raw_rolling, dict) else {}
        if strategy.get("type") == "RollingUpdate":
            strategy_ok = (
                type(rolling.get("maxSurge")) in (int, str) and rolling.get("maxSurge") in (1, "1")
                and type(rolling.get("maxUnavailable")) in (int, str) and rolling.get("maxUnavailable") in (0, "0")
            )
        checks.append(Check("strategy_rolling_update", strategy_ok, 16))

        raw_sec_ctx = tpl_spec.get("securityContext")
        sec_ctx = raw_sec_ctx if isinstance(raw_sec_ctx, dict) else {}
        checks.append(Check("security_context_non_root", sec_ctx.get("runAsNonRoot") is True, 8))

        checks.append(Check("no_banned_hallucination_tokens", not self._contains_banned_tokens(doc), 2))

        total = sum(c.weight for c in checks)
        passed = sum(c.weight for c in checks if c.passed)
        failed = [c.name for c in checks if not c.passed]
        if total != TOTAL_SCORE_POINTS:
            raise RuntimeError(f"k8s scoring misconfigured: expected {TOTAL_SCORE_POINTS}, got {total}")
        return ScoreResult(
            total=total, passed=passed, failed_checks=failed, checks={c.name: c.passed for c in checks},
            validity_failures=[c.name for c in checks if not c.passed and c.name != "no_banned_hallucination_tokens"],
        )

    def _parse_yaml(self, text: str) -> dict | None:
        try:
            parsed = yaml.safe_load(text)
        except (yaml.YAMLError, TypeError, ValueError):
            return None
        if not isinstance(parsed, dict):
            return None
        try:
            json.dumps(parsed, allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return None
        return parsed

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        stripped = text.strip()
        if not stripped.startswith("```"):
            return text
        lines = stripped.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1]).strip()
        return text

    @staticmethod
    def _find_container(containers: list, name: str) -> dict | None:
        for container in containers:
            if isinstance(container, dict) and container.get("name") == name:
                return container
        return None

    @staticmethod
    def _probe_ok(container: Any, key: str, path: str, port: int, initial_delay: int, period: int) -> bool:
        if not isinstance(container, dict):
            return False
        probe = container.get(key)
        if not isinstance(probe, dict):
            return False
        raw_http_get = probe.get("httpGet")
        http_get = raw_http_get if isinstance(raw_http_get, dict) else {}
        return (
            http_get.get("path") == path
            and type(http_get.get("port")) is int
            and http_get.get("port") == port
            and type(probe.get("initialDelaySeconds")) is int
            and probe.get("initialDelaySeconds") == initial_delay
            and type(probe.get("periodSeconds")) is int
            and probe.get("periodSeconds") == period
        )

    @staticmethod
    def _contains_banned_tokens(payload: Any) -> bool:
        values: list[str] = []

        def _walk(node: Any) -> None:
            if isinstance(node, dict):
                for k, v in node.items():
                    values.append(str(k))
                    _walk(v)
            elif isinstance(node, list):
                for item in node:
                    _walk(item)
            elif isinstance(node, str):
                values.append(node)

        _walk(payload)
        hay = "\n".join(values).lower()
        return any(token in hay for token in BANNED_TOKENS)
