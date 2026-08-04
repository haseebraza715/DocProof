from pathlib import Path

from agent_doc_eval.benchmarks import available_benchmark_ids, get_benchmark
from agent_doc_eval.run_experiment import run

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def test_available_benchmarks_include_notion_and_k8s() -> None:
    ids = available_benchmark_ids()
    assert "notion_create_page" in ids
    assert "k8s_deployment" in ids


def test_benchmark_loading_for_notion_and_k8s() -> None:
    notion = get_benchmark("notion_create_page")
    k8s = get_benchmark("k8s_deployment")

    notion_inputs = notion.load_inputs(DATA_DIR)
    k8s_inputs = k8s.load_inputs(DATA_DIR)

    assert "TASK:" in notion_inputs["task"]
    assert "Kubernetes" in k8s_inputs["task"]


def test_k8s_scoring_on_sample_outputs() -> None:
    k8s = get_benchmark("k8s_deployment")
    sample_dir = k8s.sample_outputs_dir(DATA_DIR)

    raw_text = (sample_dir / "raw_1.txt").read_text(encoding="utf-8")
    opt_text = (sample_dir / "opt_1.txt").read_text(encoding="utf-8")

    raw_score = k8s.score_output("RAW", raw_text)
    opt_score = k8s.score_output("OPT", opt_text)

    assert raw_score.total == 200
    assert raw_score.passed < 200
    assert len(raw_score.failed_checks) >= 2

    assert opt_score.total == 200
    assert opt_score.passed == 200
    assert opt_score.failed_checks == []


def test_run_experiment_selects_requested_benchmark(tmp_path: Path) -> None:
    notion_artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        reports_dir_override=tmp_path,
    )
    k8s_artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="k8s_deployment",
        reports_dir_override=tmp_path,
    )

    assert notion_artifacts.report["meta"]["benchmark"] == "notion_create_page"
    assert k8s_artifacts.report["meta"]["benchmark"] == "k8s_deployment"


def test_k8s_system_and_user_prompts_never_request_json_output() -> None:
    benchmark = get_benchmark("k8s_deployment")
    prompts = benchmark.build_prompts("task", "raw", {"spec": "value"})
    assert "JSON" not in benchmark.system_prompt
    assert "Output ONLY YAML" in benchmark.system_prompt
    assert all("valid JSON payloads" not in prompt for prompt in prompts.values())


def test_notion_sample_scores_are_characterized() -> None:
    benchmark = get_benchmark("notion_create_page")
    sample_dir = benchmark.sample_outputs_dir(DATA_DIR)
    assert benchmark.score_output("RAW", (sample_dir / "raw_1.txt").read_text()).passed == 168
    assert benchmark.score_output("OPT", (sample_dir / "opt_1.txt").read_text()).passed == 200
