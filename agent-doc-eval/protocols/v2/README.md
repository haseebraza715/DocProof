# Comparable protocol v2

Status: prepared only. No model has run this protocol. No live effect, uncertainty or model generalization is measured.

The CLI still loads the original demonstration inputs. This protocol is separate, versioned input preparation for later authorized live work; it does not register a live benchmark or relabel revised fixtures as model results.

## Conditions and inventory

Each benchmark has one ordered `facts.json` and one `task.txt`. RAW renders each fact as a labelled paragraph; OPT renders the same ID and exact text as a JSON map. No condition contains a complete task-specific answer. There are no asymmetric examples. Target values live only in the shared task. Property types and generic nesting facts appear in both documents.

`protocol.json` supplies one instruction, one system prompt per benchmark, shared scorer/contract IDs and proposed model settings. The common prompt prefix contains the instruction and identical task; only the documentation section differs. The prepared prompt diff and information inventory are readable here:

- [Notion inventory](prepared/notion_create_page/inventory.md), [prompt diff](prepared/notion_create_page/prompt.diff), [RAW](prepared/notion_create_page/RAW.txt), [OPT](prepared/notion_create_page/OPT.txt).
- [Kubernetes inventory](prepared/k8s_deployment/inventory.md), [prompt diff](prepared/k8s_deployment/prompt.diff), [RAW](prepared/k8s_deployment/RAW.txt), [OPT](prepared/k8s_deployment/OPT.txt).

These exact facts make equality easy to audit. This design tests paragraphs versus a JSON map, not all possible prose/spec rewrites.

## Reproduce preparation offline

From the repository root, choose a fresh output directory:

```bash
python3.12 scripts/prepare_protocol.py --out-dir ./protocol-check
```

The script imports no model client, recovers each rendering's fact inventory, checks equality and writes prompts, diffs, inventories and hashes. Compare its files with `prepared/`. Setup is unnecessary beyond Python's standard library.

## Later live execution, not authorized here

The owner must select and pin the same model/endpoint for both conditions. Proposed fixed settings are temperature 0.2, max_tokens 2000, 30 trials per condition, 60-second timeout and three retries. An eventual runner must consume these prepared prompts and the shared system prompt, use the same scorer for both conditions, interleave conditions with a recorded randomized order, and archive every completion, errors, actual provider settings, prompt hashes, code/patch identity and exact command. Preserve failures and truncation records.

OPT is the candidate; RAW is the control. The existing absolute bar is average >=95%, perfect rate >=80%, zero runtime errors and zero mandatory-invalid completions. Passing that bar is separate from any effect claim. Before making a causal claim, inspect task leakage, scorer coverage, ordering and provider changes, then report per-condition results, their difference and uncertainty from independent trials. Do not treat fixture repetitions as samples. A single selected model and these two tasks cannot establish generalization.

No automatic significance rule or multi-model framework is part of this candidate. API/cluster validation and broader task sets require separate work. License and author fields are unchanged.
