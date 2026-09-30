"""Unit coverage for the Kubernetes deployment benchmark scorer."""

from pathlib import Path

from agent_doc_eval.benchmarks import get_benchmark
from agent_doc_eval.scorer import ScoreResult

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

PERFECT_K8S = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: webapp
  namespace: default
spec:
  replicas: 3
  selector:
    matchLabels:
      app: webapp
  template:
    metadata:
      labels:
        app: webapp
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: webapp
          image: nginx:1.25
          ports:
            - containerPort: 8080
          env:
            - name: LOG_LEVEL
              value: info
            - name: FEATURE_FLAG
              value: "true"
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 20
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
"""


def _score(text: str) -> ScoreResult:
    return get_benchmark("k8s_deployment").score_output("RAW", text)


def test_perfect_manifest_scores_200() -> None:
    result = _score(PERFECT_K8S)
    assert result.total == 200
    assert result.passed == 200
    assert result.failed_checks == []


def test_empty_string_fails_yaml_parse() -> None:
    result = _score("")
    assert "yaml_parses" in result.failed_checks
    assert result.passed < 200


def test_non_mapping_yaml_fails() -> None:
    result = _score("- one\n- two")
    assert "yaml_parses" in result.failed_checks


def test_multi_document_yaml_fails() -> None:
    result = _score(PERFECT_K8S + "---\napiVersion: v1\n")
    assert "yaml_parses" in result.failed_checks


def test_garbage_text_fails_yaml_parse() -> None:
    result = _score("this is not yaml: [unclosed")
    assert "yaml_parses" in result.failed_checks


def test_yaml_fence_is_unwrapped() -> None:
    fenced = "```yaml\n" + PERFECT_K8S + "```"
    assert _score(fenced).passed == 200


def test_unicode_strings_do_not_crash() -> None:
    manifest = PERFECT_K8S.replace("name: webapp", "name: webapp-中文")
    result = _score(manifest)
    assert result.total == 200
    assert "metadata_name_webapp" in result.failed_checks


def test_wrong_replicas_type_fails() -> None:
    manifest = PERFECT_K8S.replace("replicas: 3", 'replicas: "3"')
    assert "spec_replicas_3" in _score(manifest).failed_checks


def test_selector_mismatch_fails() -> None:
    manifest = PERFECT_K8S.replace("app: webapp", "app: other", 1)
    result = _score(manifest)
    assert "selector_match_labels" in result.failed_checks


def test_bool_env_value_fails() -> None:
    manifest = PERFECT_K8S.replace('value: "true"', "value: true")
    assert _score(manifest).failed_checks == ["env_vars_exact"]


def test_missing_env_var_fails() -> None:
    manifest = PERFECT_K8S.replace('            - name: FEATURE_FLAG\n              value: "true"\n', "")
    assert "env_vars_exact" in _score(manifest).failed_checks


def test_probes_at_wrong_level_fail() -> None:
    manifest = PERFECT_K8S.replace("          readinessProbe:", "  readinessProbe:")
    result = _score(manifest)
    assert "readiness_probe_exact" in result.failed_checks


def test_probe_wrong_path_fails() -> None:
    manifest = PERFECT_K8S.replace("path: /healthz", "path: /wrong")
    assert "readiness_probe_exact" in _score(manifest).failed_checks


def test_security_context_missing_fails() -> None:
    manifest = PERFECT_K8S.replace("      securityContext:\n        runAsNonRoot: true\n", "")
    assert "security_context_non_root" in _score(manifest).failed_checks


def test_strategy_rolling_update_requirements() -> None:
    manifest = PERFECT_K8S.replace("maxSurge: 1", "maxSurge: 2")
    assert "strategy_rolling_update" in _score(manifest).failed_checks


def test_banned_tokens_in_manifest_fail() -> None:
    manifest = PERFECT_K8S + "  serviceName: my-service\n"
    assert "no_banned_hallucination_tokens" in _score(manifest).failed_checks


def test_missing_top_level_kind_fails() -> None:
    manifest = PERFECT_K8S.replace("kind: Deployment", "kind: ConfigMap")
    result = _score(manifest)
    assert "kind_deployment" in result.failed_checks
    assert "yaml_parses" not in result.failed_checks


def test_multiple_containers_finds_named_target() -> None:
    extra = """        - name: sidecar
          image: nginx:1.25
"""
    manifest = PERFECT_K8S.replace("            - name: webapp", extra + "            - name: webapp")
    assert _score(manifest).failed_checks == []


def test_condition_argument_is_ignored_for_scoring() -> None:
    benchmark = get_benchmark("k8s_deployment")
    assert benchmark.score_output("OPT", PERFECT_K8S).passed == 200


def test_sample_output_scores_match_characterization() -> None:
    benchmark = get_benchmark("k8s_deployment")
    sample_dir = benchmark.sample_outputs_dir(DATA_DIR)
    raw = benchmark.score_output("RAW", (sample_dir / "raw_1.txt").read_text(encoding="utf-8"))
    opt = benchmark.score_output("OPT", (sample_dir / "opt_1.txt").read_text(encoding="utf-8"))
    assert raw.passed < 200
    assert opt.passed == 200
