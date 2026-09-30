# DocVerdict engine

The `llm-doc-evaluator` CLI scores prepared or model-generated task outputs and gates the selected candidate condition. The bundled demo scores hand-written fixtures and calls no model.

Use Python 3.10 or newer, from an editable checkout. The wheel does not ship `data/`.

```bash
# From this directory, with Python 3.12 installed:
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest
# Expected failure, exit 1:
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on RAW --no-update-latest
```

Installation requires network access; scoring these fixtures is offline. OPT is the passing candidate in this demo. RAW is the flawed control. `--baseline` selects which conditions run, while `--gate-on` selects which must pass. The compatibility default is RAW. BOTH requires both to pass.

Defaults are `--min-score 95 --min-perfect 80 --max-errors 0`. Every gated completion must also satisfy mandatory task checks. This absolute gate does not show a documentation improvement or full API/cluster validation. Invalid counts and provider errors are separate. Score details and limitations are in the [scoring contract](../docs/SCORING_CONTRACT.md).

Runs write `reports/runs/<timestamp>_<unique suffix>/{results.json,report.md,report.txt}` and normally update `reports/latest.*`. Use `--out-dir` to choose a fresh directory and `--no-update-latest` to preserve rolling reports. Lint reserves each directory and refuses to overwrite saved run evidence. A failed run can leave a reservation; use a fresh directory to retry. Individual artifact writes are atomic; the two rolling latest files are not a transaction. Treat the per-run results as authoritative if a write is interrupted.

The `report` command renders saved JSON without model calls or rescoring. It rejects malformed counts and summaries inconsistent with recorded trials. Gates need a nonempty evaluation and explicit validity counts. Historical reports missing validity evidence still render, but show `UNAVAILABLE` and exit 1. Complete saved aggregates are trusted as recorded; rendering does not authenticate them. By default `report` writes `report.md` and `report.txt` beside the input and refuses, naming the existing file, to replace an earlier rendering. Pass `--out-dir` to write elsewhere (existing files there are replaced) or `--overwrite` to replace the files beside the input.

No API key plus no explicit dry-run causes refusal. Offline reports state that outputs are hand-written and no model was called. Executed model is null; requested model is separate metadata.

The existing CLI prompts use unequal legacy inputs. For future live work use the separate [comparable protocol v2](protocols/v2/README.md), currently prepared only. No live experiment is included in this release candidate. [Offline results](../docs/OFFLINE_RESULT_V2.md) explain corrected fixtures and preserved historical evidence.

Optional `agentdoclint.yaml` configuration follows `agentdoclint.yaml.example`; CLI flags win. Existing model fields are configuration, not evidence of execution.

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/mypy src tests
```
