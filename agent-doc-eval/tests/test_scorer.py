"""Direct unit coverage for the AST/JSON extraction core of the scorer."""

from agent_doc_eval.scorer import (
    _extract_largest_json_like_object,
    _strip_code_fences,
    extract_artifacts,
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
