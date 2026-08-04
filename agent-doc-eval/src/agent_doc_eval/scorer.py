from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


TOTAL_SCORE_POINTS = 200
REQUIRED_PROPERTIES = ["Name", "Status", "Tags", "Due", "Effort", "Spec", "Notes", "Owner"]
BANNED_TOKENS = ["databaseId", "notion_version", "bearerToken", "endpoint", "method", "params", "query"]


@dataclass
class ScoreResult:
    total: int
    passed: int
    failed_checks: List[str]
    checks: Dict[str, bool]


@dataclass
class Check:
    name: str
    passed: bool
    weight: int


@dataclass
class ExtractedArtifacts:
    parse_ok: bool
    post_found: bool
    post_uses_json_kw: bool
    url: Optional[str]
    headers: Optional[dict]
    payload: Optional[dict]


class _ExtractionVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.string_vars: Dict[str, str] = {}
        self.dict_vars: Dict[str, dict] = {}
        self.post_calls: List[ast.Call] = []
        self.dict_literals: List[dict] = []

    def visit_Assign(self, node: ast.Assign) -> None:
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            value = node.value
            lit = _eval_node(value, self.string_vars, self.dict_vars)
            if isinstance(lit, str):
                self.string_vars[name] = lit
            elif isinstance(lit, dict):
                self.dict_vars[name] = lit
                self.dict_literals.append(lit)
            elif isinstance(value, ast.Call) and _is_json_dumps_call(value):
                if value.args:
                    dumped = _resolve_dict_from_node(value.args[0], self.dict_vars)
                    if isinstance(dumped, dict):
                        self.dict_vars[name] = dumped
                        self.dict_literals.append(dumped)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr == "post":
            self.post_calls.append(node)
        self.generic_visit(node)


def _eval_node(node: ast.AST, string_vars: Dict[str, str], dict_vars: Dict[str, dict]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in string_vars:
            return string_vars[node.id]
        if node.id in dict_vars:
            return dict_vars[node.id]
        return f"<{node.id}>"
    if isinstance(node, ast.List):
        return [_eval_node(elt, string_vars, dict_vars) for elt in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(elt, string_vars, dict_vars) for elt in node.elts)
    if isinstance(node, ast.Dict):
        out: Dict[Any, Any] = {}
        for k, v in zip(node.keys, node.values):
            key_eval = _eval_node(k, string_vars, dict_vars) if k is not None else None
            if not isinstance(key_eval, str):
                return None
            out[key_eval] = _eval_node(v, string_vars, dict_vars)
        return out
    if isinstance(node, ast.JoinedStr):
        parts: List[str] = []
        for val in node.values:
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                parts.append(val.value)
            elif isinstance(val, ast.FormattedValue):
                evaluated = _eval_node(val.value, string_vars, dict_vars)
                parts.append(str(evaluated))
        return "".join(parts)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        operand = _eval_node(node.operand, string_vars, dict_vars)
        if isinstance(operand, (int, float)):
            return -operand
    return None


def _is_json_dumps_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "dumps"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "json"
    )


def _resolve_string(node: ast.AST, string_vars: Dict[str, str]) -> Optional[str]:
    lit = _eval_node(node, string_vars, {})
    if isinstance(lit, str):
        return lit
    if isinstance(node, ast.Name):
        return string_vars.get(node.id)
    return None


def _resolve_dict_from_node(node: ast.AST, dict_vars: Dict[str, dict]) -> Optional[dict]:
    lit = _eval_node(node, {}, dict_vars)
    if isinstance(lit, dict):
        return lit
    if isinstance(node, ast.Name):
        value = dict_vars.get(node.id)
        if isinstance(value, dict):
            return value
    return None


def _extract_from_post_call(
    call: ast.Call, string_vars: Dict[str, str], dict_vars: Dict[str, dict]
) -> tuple[Optional[str], Optional[dict], Optional[dict], bool]:
    url: Optional[str] = None
    headers: Optional[dict] = None
    payload: Optional[dict] = None
    uses_json_kw = False

    if call.args:
        url = _resolve_string(call.args[0], string_vars)

    for kw in call.keywords:
        if kw.arg == "url" and kw.value is not None:
            url = _resolve_string(kw.value, string_vars) or url
        if kw.arg == "headers" and kw.value is not None:
            headers = _resolve_dict_from_node(kw.value, dict_vars) or headers
        if kw.arg == "json" and kw.value is not None:
            uses_json_kw = True
            payload = _resolve_dict_from_node(kw.value, dict_vars) or payload
        if kw.arg == "data" and kw.value is not None:
            if _is_json_dumps_call(kw.value) and kw.value.args:
                payload = _resolve_dict_from_node(kw.value.args[0], dict_vars) or payload
            else:
                maybe_dict = _resolve_dict_from_node(kw.value, dict_vars)
                if isinstance(maybe_dict, dict):
                    payload = maybe_dict
                else:
                    maybe_text = _resolve_string(kw.value, string_vars)
                    if maybe_text:
                        try:
                            parsed = json.loads(maybe_text)
                            if isinstance(parsed, dict):
                                payload = parsed
                        except json.JSONDecodeError:
                            pass

    return url, headers, payload, uses_json_kw


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return text
    lines = stripped.splitlines()
    if len(lines) >= 3 and lines[-1].strip() == "```":
        inner = "\n".join(lines[1:-1])
        if inner.lstrip().startswith("python\n"):
            inner = inner.lstrip()[7:]
        elif inner.lstrip().startswith("py\n"):
            inner = inner.lstrip()[3:]
        return inner.strip()
    return text


def _extract_largest_json_like_object(text: str) -> Optional[dict]:
    best: Optional[dict] = None
    for match in re.finditer(r"\{", text):
        start = match.start()
        depth = 0
        for idx in range(start, len(text)):
            ch = text[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = text[start : idx + 1]
                    normalized = candidate
                    normalized = normalized.replace("True", "true").replace("False", "false").replace("None", "null")
                    try:
                        parsed = json.loads(normalized)
                        if isinstance(parsed, dict):
                            if best is None or len(candidate) > len(json.dumps(best)):
                                best = parsed
                    except json.JSONDecodeError:
                        pass
                    break
    return best


def extract_artifacts(code_text: str) -> ExtractedArtifacts:
    text = _strip_code_fences(code_text or "")
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ExtractedArtifacts(
            parse_ok=False, post_found=False, post_uses_json_kw=False, url=None, headers=None, payload=None
        )

    visitor = _ExtractionVisitor()
    visitor.visit(tree)

    post_found = len(visitor.post_calls) > 0
    post_uses_json_kw = False
    extracted_url: Optional[str] = None
    extracted_headers: Optional[dict] = None
    extracted_payload: Optional[dict] = None

    for call in visitor.post_calls:
        url, headers, payload, uses_json_kw = _extract_from_post_call(call, visitor.string_vars, visitor.dict_vars)
        post_uses_json_kw = post_uses_json_kw or uses_json_kw
        if url and not extracted_url:
            extracted_url = url
        if headers and not extracted_headers:
            extracted_headers = headers
        if payload and not extracted_payload:
            extracted_payload = payload

    if extracted_payload is None:
        for var_name in ("payload", "body", "data"):
            candidate = visitor.dict_vars.get(var_name)
            if isinstance(candidate, dict):
                extracted_payload = candidate
                break

    if extracted_payload is None and visitor.dict_literals:
        extracted_payload = max(visitor.dict_literals, key=lambda d: len(json.dumps(d, sort_keys=True)))

    if extracted_payload is None:
        extracted_payload = _extract_largest_json_like_object(text)

    return ExtractedArtifacts(
        parse_ok=True,
        post_found=post_found,
        post_uses_json_kw=post_uses_json_kw,
        url=extracted_url,
        headers=extracted_headers,
        payload=extracted_payload,
    )


def _scan_strings(node: Any, out: List[str]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            out.append(str(k))
            _scan_strings(v, out)
    elif isinstance(node, list):
        for item in node:
            _scan_strings(item, out)
    elif isinstance(node, str):
        out.append(node)


def _contains_banned_tokens(payload: Any) -> bool:
    strings: List[str] = []
    _scan_strings(payload, strings)
    hay = "\n".join(strings).lower()
    return any(token.lower() in hay for token in BANNED_TOKENS)


def _normalize_newlines(value: str) -> str:
    return value.replace("\\n", "\n").replace("\r\n", "\n")


def _is_authorization_bearer(headers: dict) -> bool:
    auth = headers.get("Authorization")
    return isinstance(auth, str) and "bearer" in auth.lower()


def _is_content_type_json(headers: dict) -> bool:
    ct = headers.get("Content-Type")
    return isinstance(ct, str) and ct.strip().lower() == "application/json"


def _is_notion_version_present(headers: dict) -> bool:
    nv = headers.get("Notion-Version")
    return isinstance(nv, str) and bool(nv.strip())


def _is_due_date(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = value.strip()
    return bool(re.match(r"^2026-02-13(?:[Tt ][0-9:.+-Zz]+)?$", normalized))


def _is_effort_three(value: Any) -> bool:
    if isinstance(value, (int, float)):
        return float(value) == 3.0
    if isinstance(value, str):
        try:
            return float(value.strip()) == 3.0
        except ValueError:
            return False
    return False


def _extract_text_content(item: Any) -> Optional[str]:
    if not isinstance(item, dict):
        return None
    text_obj = item.get("text")
    if isinstance(text_obj, dict) and isinstance(text_obj.get("content"), str):
        return text_obj["content"]
    if isinstance(item.get("plain_text"), str):
        return item["plain_text"]
    return None


def score_output(output_text: str) -> ScoreResult:
    cleaned_output = _strip_code_fences(output_text or "")
    artifacts = extract_artifacts(cleaned_output)
    payload = artifacts.payload if isinstance(artifacts.payload, dict) else {}
    headers = artifacts.headers if isinstance(artifacts.headers, dict) else {}
    properties = payload.get("properties") if isinstance(payload.get("properties"), dict) else {}

    checks: List[Check] = [
        Check("has_requests_post_call", artifacts.post_found or "requests.post(" in cleaned_output, 8),
        Check(
            "url_is_notion_pages",
            isinstance(artifacts.url, str)
            and (
                "https://api.notion.com/v1/pages" in artifacts.url
                or artifacts.url.rstrip("/").endswith("/v1/pages")
            )
            or "/v1/pages" in cleaned_output,
            8,
        ),
        Check(
            "headers_authorization_bearer",
            _is_authorization_bearer(headers) or ("Authorization" in cleaned_output and "Bearer" in cleaned_output),
            8,
        ),
        Check("headers_notion_version", _is_notion_version_present(headers) or "Notion-Version" in cleaned_output, 6),
        Check(
            "headers_content_type_json",
            _is_content_type_json(headers) or artifacts.post_uses_json_kw or "json=" in cleaned_output,
            6,
        ),
        Check("payload_extracted", bool(payload), 8),
        Check(
            "parent_database_id_exists",
            isinstance(payload.get("parent"), dict)
            and isinstance(payload["parent"].get("database_id"), str)
            and bool(payload["parent"].get("database_id")),
            10,
        ),
        Check("properties_exists", isinstance(properties, dict), 6),
        Check("properties_required_keys_present", all(k in properties for k in REQUIRED_PROPERTIES), 10),
    ]

    name_obj = properties.get("Name") if isinstance(properties, dict) else None
    name_ok = False
    if isinstance(name_obj, dict) and isinstance(name_obj.get("title"), list) and name_obj["title"]:
        contents = [_extract_text_content(item) for item in name_obj["title"]]
        name_ok = any(isinstance(c, str) and c == "Test Page" for c in contents)
    checks.append(Check("name_title_shape", name_ok, 12))

    status_obj = properties.get("Status") if isinstance(properties, dict) else None
    status_exact_shape_ok = (
        isinstance(status_obj, dict)
        and set(status_obj.keys()) == {"status"}
        and isinstance(status_obj.get("status"), dict)
        and status_obj["status"].get("name") == "In Progress"
    )
    checks.append(Check("status_uses_status_shape_exactly", status_exact_shape_ok, 20))

    status_not_select_ok = isinstance(status_obj, dict) and "select" not in status_obj
    checks.append(Check("status_does_not_use_select_shape", status_not_select_ok, 12))

    tags_obj = properties.get("Tags") if isinstance(properties, dict) else None
    tags_ok = False
    if isinstance(tags_obj, dict) and isinstance(tags_obj.get("multi_select"), list):
        names = [i.get("name") for i in tags_obj["multi_select"] if isinstance(i, dict)]
        tags_ok = set(names) == {"qa", "urgent"} and len(names) == 2
    checks.append(Check("tags_multi_select_shape", tags_ok, 12))

    due_obj = properties.get("Due") if isinstance(properties, dict) else None
    due_ok = isinstance(due_obj, dict) and isinstance(due_obj.get("date"), dict) and _is_due_date(due_obj["date"].get("start"))
    checks.append(Check("due_date_shape", due_ok, 12))

    effort_obj = properties.get("Effort") if isinstance(properties, dict) else None
    effort_value = effort_obj.get("number") if isinstance(effort_obj, dict) else None
    effort_ok = _is_effort_three(effort_value)
    checks.append(Check("effort_number_shape", effort_ok, 12))

    spec_obj = properties.get("Spec") if isinstance(properties, dict) else None
    spec_ok = isinstance(spec_obj, dict) and spec_obj.get("url") == "https://example.com"
    checks.append(Check("spec_url_shape", spec_ok, 12))

    notes_obj = properties.get("Notes") if isinstance(properties, dict) else None
    notes_ok = False
    if isinstance(notes_obj, dict) and isinstance(notes_obj.get("rich_text"), list) and notes_obj["rich_text"]:
        parts: List[str] = []
        for item in notes_obj["rich_text"]:
            content = _extract_text_content(item)
            if isinstance(content, str):
                parts.append(content)
        joined = _normalize_newlines("".join(parts))
        notes_ok = joined == "Line 1\nLine 2"
    checks.append(Check("notes_rich_text_shape", notes_ok, 12))

    owner_obj = properties.get("Owner") if isinstance(properties, dict) else None
    owner_people_ok = (
        isinstance(owner_obj, dict)
        and isinstance(owner_obj.get("people"), list)
        and len(owner_obj["people"]) >= 1
        and isinstance(owner_obj["people"][0], dict)
        and owner_obj["people"][0].get("id") == "<USER_ID>"
        and isinstance(owner_obj["people"][0].get("id"), str)
    )
    checks.append(Check("owner_people_shape", owner_people_ok, 12))

    owner_not_bad_shape = not isinstance(owner_obj, (str, int, float, bool)) and not (
        isinstance(owner_obj, dict) and "people" not in owner_obj
    )
    checks.append(Check("owner_not_string_or_wrong_object", owner_not_bad_shape, 6))

    checks.append(Check("no_banned_hallucinated_tokens", not _contains_banned_tokens(payload), 8))

    total = sum(c.weight for c in checks)
    passed = sum(c.weight for c in checks if c.passed)
    failed = [c.name for c in checks if not c.passed]

    return ScoreResult(
        total=total,
        passed=passed,
        failed_checks=failed,
        checks={c.name: c.passed for c in checks},
    )


def summarize_condition(trials: List[dict]) -> dict:
    if not trials:
        return {
            "n": 0,
            "avg_score": 0.0,
            "avg_percent": 0.0,
            "perfect_count": 0,
            "perfect_percent": 0.0,
            "top_failure_reasons": [],
            "error_count": 0,
            "top_error_reasons": [],
        }

    ratios = [t["score"]["passed"] / t["score"]["total"] for t in trials if t["score"]["total"] > 0]
    avg = sum(ratios) / len(ratios) if ratios else 0.0
    perfect_count = sum(1 for t in trials if t["score"].get("is_perfect", False))

    failure_counts: Dict[str, int] = {}
    error_counts: Dict[str, int] = {}
    for t in trials:
        for reason in t["score"].get("failed_checks", []):
            failure_counts[reason] = failure_counts.get(reason, 0) + 1
        err = t.get("error")
        if err:
            error_counts[err] = error_counts.get(err, 0) + 1

    top_failures = [
        {"check": name, "count": count}
        for name, count in sorted(failure_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    top_errors = [
        {"error": name, "count": count}
        for name, count in sorted(error_counts.items(), key=lambda item: (-item[1], item[0]))
    ]

    return {
        "n": len(trials),
        "avg_score": round(avg, 4),
        "avg_percent": round(avg * 100, 2),
        "perfect_count": perfect_count,
        "perfect_percent": round((perfect_count / len(trials)) * 100, 2),
        "top_failure_reasons": top_failures,
        "error_count": sum(error_counts.values()),
        "top_error_reasons": top_errors,
    }


def format_markdown_report(report: dict) -> str:
    raw = report["summary"]["RAW"]
    opt = report["summary"]["OPT"]

    lines = [
        "# Agent-Doc Eval Report",
        "",
        f"- Model: `{report['meta']['model']}`",
        f"- Trials per condition: `{report['meta']['trials_per_condition']}`",
        f"- Dry run: `{report['meta']['dry_run']}`",
        f"- Score scale: `0..{TOTAL_SCORE_POINTS}`",
        "",
        "## Summary",
        "",
        "| Condition | N | Avg Score | Avg % | Perfect % |",
        "|---|---:|---:|---:|---:|",
        f"| RAW | {raw['n']} | {raw['avg_score']:.4f} | {raw['avg_percent']:.2f}% | {raw['perfect_percent']:.2f}% |",
        f"| OPT | {opt['n']} | {opt['avg_score']:.4f} | {opt['avg_percent']:.2f}% | {opt['perfect_percent']:.2f}% |",
        "",
        "## Per-trial Scores",
        "",
        "| Condition | Trial | Pass/Fail | Passed | Total | Failed Checks |",
        "|---|---:|---|---:|---:|---|",
    ]

    for condition in ("RAW", "OPT"):
        for item in report["results"][condition]:
            failed = ", ".join(item["score"]["failed_checks"]) or "-"
            pass_fail = "PASS" if item["score"].get("is_perfect", False) else "FAIL"
            lines.append(
                f"| {condition} | {item['trial']} | {pass_fail} | {item['score']['passed']} | {item['score']['total']} | {failed} |"
            )

    lines.extend([
        "",
        "## Top Failure Reasons",
        "",
        "### RAW",
    ])
    if raw["top_failure_reasons"]:
        for item in raw["top_failure_reasons"]:
            lines.append(f"- `{item['check']}`: {item['count']}")
    else:
        lines.append("- None")

    lines.extend(["", "### OPT"])
    if opt["top_failure_reasons"]:
        for item in opt["top_failure_reasons"]:
            lines.append(f"- `{item['check']}`: {item['count']}")
    else:
        lines.append("- None")

    lines.extend([
        "",
        "## API/Provider Errors",
        "",
        f"- RAW errors: {raw['error_count']}",
    ])
    if raw["top_error_reasons"]:
        for item in raw["top_error_reasons"]:
            lines.append(f"- RAW error reason `{item['error']}`: {item['count']}")

    lines.append(f"- OPT errors: {opt['error_count']}")
    if opt["top_error_reasons"]:
        for item in opt["top_error_reasons"]:
            lines.append(f"- OPT error reason `{item['error']}`: {item['count']}")

    return "\n".join(lines) + "\n"


def to_serializable_score(score: ScoreResult) -> dict:
    return {
        "total": score.total,
        "passed": score.passed,
        "avg_score": round(score.passed / score.total, 4) if score.total else 0.0,
        "is_perfect": score.passed == score.total and score.total > 0,
        "failed_checks": score.failed_checks,
        "checks": score.checks,
    }
