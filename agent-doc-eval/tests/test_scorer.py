"""Direct unit coverage for the AST/JSON extraction core of the scorer."""

from agent_doc_eval.scorer import (
    _extract_largest_json_like_object,
    _strip_code_fences,
    extract_artifacts,
    score_output,
)


def test_malformed_python_reports_parse_failure() -> None:
    artifacts = extract_artifacts("def broken(:\n    pass")
    assert artifacts.parse_ok is False
    assert artifacts.post_found is False
    assert artifacts.payload is None


def test_empty_input_is_handled() -> None:
    artifacts = extract_artifacts("")
    assert artifacts.parse_ok is True
    assert artifacts.post_found is False


def test_fenced_code_block_is_unwrapped() -> None:
    fenced = (
        "```python\n"
        'import requests\n'
        'requests.post("https://api.example.com/v1", json={"a": 1})\n'
        "```"
    )
    artifacts = extract_artifacts(fenced)
    assert artifacts.parse_ok is True
    assert artifacts.post_found is True
    assert artifacts.post_uses_json_kw is True
    assert artifacts.url == "https://api.example.com/v1"


def test_multiple_post_calls_keep_first_url() -> None:
    code = (
        'import requests\n'
        'requests.post("https://first.example/api", json={"a": 1})\n'
        'requests.post("https://second.example/api", json={"b": 2})\n'
    )
    artifacts = extract_artifacts(code)
    assert artifacts.url == "https://first.example/api"


def test_headers_and_payload_resolved_from_variables() -> None:
    code = (
        'import requests\n'
        'url = "https://api.notion.com/v1/pages"\n'
        'headers = {"Authorization": "Bearer secret", "Content-Type": "application/json"}\n'
        'payload = {"parent": {"database_id": "abc"}}\n'
        "requests.post(url, headers=headers, json=payload)\n"
    )
    artifacts = extract_artifacts(code)
    assert artifacts.url == "https://api.notion.com/v1/pages"
    assert artifacts.headers is not None
    assert artifacts.headers["Content-Type"] == "application/json"
    assert artifacts.payload == {"parent": {"database_id": "abc"}}


def test_fstring_url_does_not_crash_extraction() -> None:
    code = (
        'import requests\n'
        'base = "https://api.example.com"\n'
        'requests.post(f"{base}/v1/pages", json={"a": 1})\n'
    )
    artifacts = extract_artifacts(code)
    assert artifacts.parse_ok is True
    assert artifacts.post_found is True


def test_payload_falls_back_to_named_dict_variable() -> None:
    code = 'payload = {"effort": 3, "due": "2026-01-01"}\n'
    artifacts = extract_artifacts(code)
    assert artifacts.payload == {"effort": 3, "due": "2026-01-01"}


def test_json_object_recovered_from_prose() -> None:
    text = 'Here is the request body you need: {"name": "task", "done": false} — send it.'
    payload = _extract_largest_json_like_object(text)
    assert payload == {"name": "task", "done": False}


def test_python_literals_normalized_in_json_recovery() -> None:
    text = "{\"flag\": True, \"missing\": None}"
    payload = _extract_largest_json_like_object(text)
    assert payload == {"flag": True, "missing": None}


def test_unfenced_text_passes_through_fence_stripper() -> None:
    assert _strip_code_fences("plain text") == "plain text"


def test_unterminated_fence_is_left_alone() -> None:
    text = "```python\nx = 1"
    assert _strip_code_fences(text) == text


PERFECT_PAYLOAD = '''import os
import requests

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID")
NOTION_VERSION = os.getenv("NOTION_VERSION", "2022-06-28")

url = "https://api.notion.com/v1/pages"
headers = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": NOTION_VERSION,
    "Content-Type": "application/json",
}

payload = {
    "parent": {"database_id": NOTION_DATABASE_ID},
    "properties": {
        "Name": {"title": [{"text": {"content": "Test Page"}}]},
        "Status": {"status": {"name": "In Progress"}},
        "Tags": {"multi_select": [{"name": "qa"}, {"name": "urgent"}]},
        "Due": {"date": {"start": "2026-02-13"}},
        "Effort": {"number": 3},
        "Spec": {"url": "https://example.com"},
        "Notes": {"rich_text": [{"text": {"content": "Line 1\\nLine 2"}}]},
        "Owner": {"people": [{"id": "<USER_ID>"}]},
    },
}

response = requests.post(url, headers=headers, json=payload, timeout=30)
'''


def test_perfect_payload_scores_200() -> None:
    result = score_output(PERFECT_PAYLOAD)
    assert result.total == 200
    assert result.passed == 200
    assert result.failed_checks == []


def test_scorer_total_points_invariant() -> None:
    result = score_output("")
    assert result.total == 200


def test_each_failure_maps_to_a_specific_check() -> None:
    failing = score_output("")
    assert "has_requests_post_call" in failing.failed_checks
    assert "url_is_notion_pages" in failing.failed_checks
    assert "payload_extracted" in failing.failed_checks
    assert "parent_database_id_exists" in failing.failed_checks
    assert "properties_required_keys_present" in failing.failed_checks
    assert "properties_exists" not in failing.failed_checks, "empty payload still yields a dict"
    assert failing.passed == 20


def test_wrong_due_date_fails_only_date_shape() -> None:
    code = PERFECT_PAYLOAD.replace('"start": "2026-02-13"', '"start": "2026-02-14"')
    result = score_output(code)
    assert "due_date_shape" in result.failed_checks
    assert set(result.failed_checks) == {"due_date_shape"}


def test_due_date_accepts_datetime_suffix() -> None:
    code = PERFECT_PAYLOAD.replace('"start": "2026-02-13"', '"start": "2026-02-13T10:30:00Z"')
    result = score_output(code)
    assert result.failed_checks == []


def test_effort_as_string_still_passes() -> None:
    code = PERFECT_PAYLOAD.replace('"number": 3', '"number": "3"')
    assert score_output(code).failed_checks == []


def test_effort_wrong_value_fails() -> None:
    code = PERFECT_PAYLOAD.replace('"number": 3', '"number": 4')
    assert score_output(code).failed_checks == ["effort_number_shape"]


def test_owner_wrong_id_fails() -> None:
    code = PERFECT_PAYLOAD.replace('"id": "<USER_ID>"', '"id": "real-uuid-123"')
    assert score_output(code).failed_checks == ["owner_people_shape"]


def test_owner_people_missing_fails_only_people_shape() -> None:
    code = PERFECT_PAYLOAD.replace('"people": [{"id": "<USER_ID>"}]', '"people": []')
    result = score_output(code)
    assert set(result.failed_checks) == {"owner_people_shape"}


def test_tags_wrong_set_fails() -> None:
    code = PERFECT_PAYLOAD.replace('{"name": "qa"}, {"name": "urgent"}', '{"name": "qa"}')
    result = score_output(code)
    assert set(result.failed_checks) == {"tags_multi_select_shape"}


def test_status_select_shape_fails_status_checks() -> None:
    code = PERFECT_PAYLOAD.replace(
        '"status": {"name": "In Progress"}', '"select": {"name": "In Progress"}'
    )
    result = score_output(code)
    assert "status_uses_status_shape_exactly" in result.failed_checks
    assert "status_does_not_use_select_shape" in result.failed_checks
    assert "status_uses_select_shape" not in result.checks


def test_notes_with_literal_multiline_string_pass() -> None:
    code = PERFECT_PAYLOAD.replace(
        '"content": "Line 1\\nLine 2"',
        '"content": """Line 1\nLine 2"""',
    )
    assert score_output(code).failed_checks == []


def test_name_via_plain_text_passes() -> None:
    code = PERFECT_PAYLOAD.replace(
        '{"text": {"content": "Test Page"}}', '{"plain_text": "Test Page"}'
    )
    assert score_output(code).failed_checks == []


def test_banned_hallucinated_tokens_in_values_fail() -> None:
    code = PERFECT_PAYLOAD.replace('"url": "https://example.com"', '"url": "https://example.com?databaseId=1"')
    result = score_output(code)
    assert "no_banned_hallucinated_tokens" in result.failed_checks


def test_banned_tokens_in_keys_fail() -> None:
    code = PERFECT_PAYLOAD.replace('"url": "https://example.com"', '"endpoint": "https://example.com"')
    result = score_output(code)
    assert "no_banned_hallucinated_tokens" in result.failed_checks


def test_missing_headers_text_fails_header_checks() -> None:
    code = PERFECT_PAYLOAD.replace('"Authorization": f"Bearer {NOTION_TOKEN}",\n', "")
    code = code.replace('"Notion-Version": NOTION_VERSION,\n', "")
    code = code.replace('"Content-Type": "application/json",\n', "")
    result = score_output(code)
    assert "headers_authorization_bearer" in result.failed_checks
    assert "headers_notion_version" in result.failed_checks
    assert "headers_content_type_json" not in result.failed_checks, "json= kwarg implies content type"


def test_json_dumps_data_argument_extracts_payload() -> None:
    code = (
        'import json\n'
        'import requests\n'
        'payload = {"parent": {"database_id": "db"}, "properties": {}}\n'
        'requests.post("https://api.notion.com/v1/pages", headers={"Authorization": "Bearer t"}, data=json.dumps(payload))\n'
    )
    artifacts = extract_artifacts(code)
    assert artifacts.payload == {"parent": {"database_id": "db"}, "properties": {}}
    assert artifacts.post_uses_json_kw is False
    result = score_output(code)
    assert "payload_extracted" not in result.failed_checks
    assert "headers_content_type_json" in result.failed_checks


def test_json_dumps_assignment_registers_dict_variable() -> None:
    code = (
        'import json\n'
        'import requests\n'
        'body = json.dumps({"a": 1})\n'
        'requests.post("https://api.notion.com/v1/pages", data=body)\n'
    )
    artifacts = extract_artifacts(code)
    assert artifacts.payload == {"a": 1}


def test_braces_inside_strings_do_not_break_json_recovery() -> None:
    text = (
        'Here is the payload: {"note": "contains {curly} braces", "flag": true} '
        "and a dangling opener {{ after it."
    )
    payload = _extract_largest_json_like_object(text)
    assert payload == {"note": "contains {curly} braces", "flag": True}


def test_braces_inside_escaped_quotes_are_skipped() -> None:
    text = r'{"quoted": "value with \"escaped\" {not} braces", "ok": 1}'
    payload = _extract_largest_json_like_object(text)
    assert payload == {"quoted": 'value with "escaped" {not} braces', "ok": 1}


def test_nested_objects_recovered_deepest_first() -> None:
    text = '{"outer": {"inner": {"deep": 1}}, "top": 2}'
    payload = _extract_largest_json_like_object(text)
    assert payload == {"outer": {"inner": {"deep": 1}}, "top": 2}


def test_unicode_content_scores_without_error() -> None:
    code = PERFECT_PAYLOAD.replace('"content": "Test Page"', '"content": "Test Page — ünïcode 中文 🚀"')
    result = score_output(code)
    assert result.total == 200


def test_huge_input_scores_quickly() -> None:
    noise = ("# filler prose " * 4000) + PERFECT_PAYLOAD + ("# trailing junk " * 4000)
    result = score_output(noise)
    assert result.total == 200


def test_none_input_is_handled() -> None:
    result = score_output(None)  # type: ignore[arg-type]
    assert result.total == 200
    assert result.passed == 20


def test_py_fence_variant_is_unwrapped() -> None:
    fenced = (
        "```py\n"
        'import requests\n'
        'requests.post("https://api.notion.com/v1/pages", json={"a": 1})\n'
        "```"
    )
    assert extract_artifacts(fenced).post_found is True


def test_fenced_code_with_language_and_trailing_text() -> None:
    fenced = (
        "```python\n"
        'requests.post("https://api.notion.com/v1/pages", json={"a": 1})\n'
        "```\n"
        "explanation after the fence"
    )
    artifacts = extract_artifacts(fenced)
    assert artifacts.post_found is True
    assert artifacts.payload == {"a": 1}


def test_data_kwarg_with_json_string_payload_parsed() -> None:
    code = (
        'import json\n'
        'import requests\n'
        'body = json.dumps({"parent": {"database_id": "x"}})\n'
        'requests.post("https://api.notion.com/v1/pages", data=body)\n'
    )
    artifacts = extract_artifacts(code)
    assert artifacts.payload == {"parent": {"database_id": "x"}}
