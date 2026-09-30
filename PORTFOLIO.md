# Portfolio notes: DocVerdict

DocVerdict is a task-output evaluator with a CLI gate, static weighted checks and saved provenance. The offline demonstration scores hand-written answers without calling a model.

The Kubernetes example scores its flawed RAW fixture at 72% and its passing OPT fixture at 100%. The corrected Notion fixtures score 84% and 100%. These numbers show the scorer distinguishing prepared answers. They provide no causal evidence that a documentation rewrite improves an agent.

The tool records trial-level answers, failed checks, mandatory validity failures, runtime errors and Git/input/implementation hashes. Missing credentials cause a live-run refusal rather than silent fixture substitution. A dry-run records no executed model and preserves requested model configuration separately.

The gate applies absolute score, perfect-rate and error thresholds, plus mandatory static task checks. It can reject malformed output even at relaxed score thresholds. It does not prove API acceptance or cluster operation.

A [versioned comparable protocol](agent-doc-eval/protocols/v2/README.md) holds facts, tasks, instructions, scoring and proposed settings constant between conditions. Only documentation presentation differs. No live comparison has run; effect, uncertainty and model generalization remain unmeasured.

See the [current offline result](docs/OFFLINE_RESULT_V2.md) for reproducible commands and limits. Existing license/author fields and the decision about publishing these portfolio notes remain with the owner.
