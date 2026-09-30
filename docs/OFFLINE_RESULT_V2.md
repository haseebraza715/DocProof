# Offline result under scoring contract v2

This demonstration scores hand-written outputs. No model was called. The passing OPT and flawed RAW fixtures were prepared deliberately; their score gap gives no evidence of a documentation improvement.

The regenerated [report](../agent-doc-eval/reports/latest.md) and [JSON with completions and provenance](../agent-doc-eval/reports/latest.json) show the current Kubernetes example. The JSON records base revision 33a3811 with a dirty worktree, because it was generated before these changes were committed; its `implementation_sha256` identifies the source it ran against.

## Current fixture scores

| Benchmark | RAW score | OPT score | Gate on OPT | Gate on RAW |
|---|---:|---:|---|---|
| Kubernetes Deployment | 144/200, 72% | 200/200, 100% | PASS, exit 0 | FAIL, exit 1 |
| Notion create page, corrected v2 fixtures | 168/200, 84% | 200/200, 100% | PASS, exit 0 | FAIL, exit 1 |

RAW Kubernetes fails selector matching, readiness/liveness probe placement and rollout settings. RAW Notion uses select where the database requires status. Every failing positive task criterion is now mandatory, so neither RAW fixture is valid. The passing fixtures satisfy the documented static subset. Neither result establishes API or cluster operation.

## Why numbers changed, or did not

The weights still total 200. Kubernetes's existing files already quote the env value and include the required namespace, so their weighted scores are unchanged. Namespace is a new zero-weight mandatory check. Omitting it retains diagnostic points but cannot earn perfect credit or pass the gate. Boolean env values and float/boolean integer fields now fail.

The old Notion fixtures contain literal backslash-n Notes. Under the new scorer, their RAW and OPT scores fall from 168/200 and 200/200 to 156/200 and 188/200. Both fail the mandatory Notes check. The corrected v2 copies replace that literal text with an actual newline after Python parsing. They restore 168/200 and 200/200 without changing legacy files or suggesting a model result.

Notion keywords in comments no longer earn request/header points. Empty/comment-only Notion outputs retain 8/200 for absence of banned tokens; Kubernetes retains 2/200 for its corresponding negative criterion. These points do not establish validity. Missing required fields, wrong scalar types and an unattached request body cannot pass even at relaxed score thresholds. See the [contract](SCORING_CONTRACT.md).

## Reproduce without a model

After the [editable install](../README.md#quick-start), from `agent-doc-eval/`:

```bash
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest
# exit 0
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on RAW --no-update-latest
# expected exit 1
llm-doc-evaluator lint --dry-run --ci --benchmark notion_create_page --trials 5 --gate-on OPT --no-update-latest
# exit 0
llm-doc-evaluator lint --dry-run --ci --benchmark notion_create_page --trials 5 --gate-on RAW --no-update-latest
# expected exit 1
```

Each run saves JSON, Markdown and terminal output under `reports/runs/`. Repeated trials cycle a single prepared answer per condition; they are not independent observations. The gate selects a candidate and checks absolute thresholds plus mandatory validity, without a delta or significance rule.

[Legacy results and original inputs](../agent-doc-eval/reports/legacy/33a3811/README.md) are preserved. [Comparable prompts v2](../agent-doc-eval/protocols/v2/README.md) are prepared separately. Live effect, uncertainty, and model generalization remain unmeasured.
