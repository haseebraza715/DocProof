# Scoring contract v2

Established before the scorer changes on 2026-09-30. This is a static task checker, not a full API validator. It never executes Python or deploys YAML.

## Mandatory conditions

Every positive weighted check is mandatory for each gated completion. In addition, Notion requires parsable Python with a requests.post call whose URL, headers and body belong to that same call. Kubernetes requires metadata.namespace=default and correct scalar types for required integer fields. Mandatory failures retain partial weighted credit but prevent perfect credit and make the candidate gate fail even if score/perfect thresholds are relaxed. Negative token checks remain diagnostic weighted criteria. They do not independently establish validity.

Notion checks a POST to exactly https://api.notion.com/v1/pages, Bearer authorization, a nonempty Notion-Version, JSON content type or requests' json argument, parent.database_id and all eight task properties. Name uses title text.content; Status uses status.name, not select; Tags uses two multi_select name objects; Due has the task date; Effort is numeric 3, never string or boolean; Spec has the task URL; Notes contains a real newline after Python string parsing; Owner has one people object with only id=<USER_ID>. Missing properties do not earn negative-shape credit. Extracted unsubmitted dictionaries may earn diagnostic credit but cannot pass.

Kubernetes checks one YAML mapping, apps/v1 Deployment, task name and explicit namespace, replicas, selector/template labels, the named container and image, port, both string env values, resource strings, container-level HTTP probes, rollout settings and boolean runAsNonRoot. Integers must be integers, not booleans, floats or quoted numbers. Rollout IntOrString fields also accept string forms of the task integers, as allowed by the API. YAML FEATURE_FLAG: true is invalid as an env value; value: "true" is valid. Namespace omission fails this task even though Kubernetes can default it during submission.

## Limits

The checks intentionally cover the specified fields. They do not prove imports execute, environment reads work, credentials or IDs exist, a database matches its schema, a server accepts unknown fields, an image runs as non-root, or probes work on a cluster. Python aliases and arbitrary computation are outside the extractor's supported subset. The Notion task pins the historical 2022-06-28 database API and uses placeholder IDs; it is not a current live integration claim. Some fences are tolerated during extraction.

Empty/comment-only outputs may retain credit for absence of banned tokens. That explicit negative criterion cannot grant validity or a passing gate. Runtime/provider errors are counted separately from invalid completions.

## Authoritative references

Consulted 2026-09-30:

- [Kubernetes Pod API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/), EnvVar.value is string; ContainerPort and probe timings are integers.
- [Kubernetes Deployment API](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/deployment-v1/), replicas and rollout structure.
- [Notion page property values](https://developers.notion.com/reference/page-property-values), property types and write shapes.
- [Notion rich text](https://developers.notion.com/reference/rich-text), text.content for writes.

## Reproduced failure modes and regression ownership

Before implementation, exercise empty and comment-only output, each missing Notion property, omitted namespace, missing Kubernetes fields, boolean env values, float/boolean integer fields, string Effort, response-only plain_text, literal backslash-n Notes, an unattached body and a request to a different host. These are credible ways a superficially high score could misrepresent task completion. Existing tests explicitly accepted several of them and did not check the gate after mutations. The regression owner is the CLI path, using modified offline completions and inspecting its saved results.json plus exit code. No generated code is executed and no production test hook is added.


## Foundation review corrections (2026-09-30)

Notion request values are captured at the POST call in source order. A later assignment cannot repair a body already submitted. The `json` argument must hold a dictionary; `data` must hold a JSON-encoded string. A dictionary in `data` is form encoded by Requests. Supported `json.dumps` expressions are interpreted statically, never executed. Dates must equal the task date or be parseable ISO datetimes on that date; impossible clock values fail.

Kubernetes YAML must also serialize to JSON without cycles, unsupported YAML scalar types, or nonfinite numbers. This prevents malformed manifests from aborting scoring and retaining no evidence. It does not add full Kubernetes schema validation.

A saved gate requires positive trial counts, finite percentages in [0, 100], nonnegative integer error and validity counts, and explicit validity evidence. When trials are present, their stored scores must agree with the summary. Historical missing evidence remains unavailable rather than becoming zero failures. Rendering never rescales or rescores historical completions.

## Provenance fields

Each saved report records `git_base_commit`, `git_available` and `worktree_dirty_at_generation`. In a Git checkout, `git_available` is `true` and the dirty flag is a bool from `git status --porcelain`. Where Git cannot report (source archive, wheel install, no `git` binary), `git_available` is `false`, `git_base_commit` is null and the dirty flag is the string `"unknown"`; it is never a silent null or an assumed clean tree. Dirty-tree provenance needs a Git checkout. `implementation_sha256` and the input hashes are recorded either way.
