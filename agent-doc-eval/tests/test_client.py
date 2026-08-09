from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from agent_doc_eval.config import load_config
from agent_doc_eval.llm_client import LLMClient


def test_unauthorized_response_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "bad")
    response = Mock(status_code=401)
    response.raise_for_status.side_effect = requests.HTTPError("401 unauthorized")
    client = LLMClient(load_config())
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response) as post, pytest.raises(
        requests.HTTPError
    ):
        client._call_openai_compatible("prompt", "system")
    assert post.call_count == 1


def _mock_response(status_code: int, headers: dict | None = None) -> Mock:
    response = Mock(status_code=status_code)
    response.headers = headers or {}
    return response


def _success_response() -> Mock:
    response = _mock_response(200)
    response.json.return_value = {
        "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]
    }
    return response


def test_retry_after_header_is_honored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "2"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ) as post, patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        result = client._call_openai_compatible("prompt", "system")
    assert result == "ok"
    assert post.call_count == 2
    sleep.assert_called_once_with(2.0)


def test_retry_after_header_is_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "9999"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        client._call_openai_compatible("prompt", "system")
    sleep.assert_called_once_with(30.0)


def test_invalid_retry_after_falls_back_to_linear_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        client._call_openai_compatible("prompt", "system")
    sleep.assert_called_once_with(1.5)


def test_generation_parameters_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_TEMPERATURE", "0")
    monkeypatch.setenv("LLM_MAX_TOKENS", "777")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    config = load_config(force_dry_run=True)
    assert config.temperature == 0
    assert config.max_tokens == 777
    assert config.max_retries == 2


def _truncated_response() -> Mock:
    response = _mock_response(200)
    response.json.return_value = {
        "choices": [{"finish_reason": "length", "message": {"content": "partial"}}]
    }
    return response


def test_truncated_output_is_retried_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[_truncated_response(), _success_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        result = client._call_openai_compatible("prompt", "system")
    assert result == "ok"
    sleep.assert_called_once_with(1.5)


def test_truncated_output_exhausts_retries_with_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    client = LLMClient(load_config())
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[_truncated_response(), _truncated_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep, pytest.raises(RuntimeError, match="truncated"):
        client._call_openai_compatible("prompt", "system")
    assert sleep.call_count == 1


def test_invalid_json_body_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    response = _mock_response(200)
    response.json.side_effect = ValueError("no json")
    response.text = "<html>not json</html>"
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response), pytest.raises(
        RuntimeError, match="not valid JSON"
    ):
        client._call_openai_compatible("prompt", "system")


def test_non_dict_json_body_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    response = _mock_response(200)
    response.json.return_value = ["not", "a", "dict"]
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response), pytest.raises(
        RuntimeError, match="Unexpected LLM response shape"
    ):
        client._call_openai_compatible("prompt", "system")


def test_missing_choices_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    response = _mock_response(200)
    response.json.return_value = {"error": {"message": "boom"}}
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response), pytest.raises(
        RuntimeError, match="Unexpected LLM response shape"
    ):
        client._call_openai_compatible("prompt", "system")


def test_non_string_content_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    response = _mock_response(200)
    response.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": None}}]}
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response), pytest.raises(
        RuntimeError, match="Unexpected LLM response shape"
    ):
        client._call_openai_compatible("prompt", "system")


def test_timeout_is_retried_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[requests.Timeout("slow"), _success_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        result = client._call_openai_compatible("prompt", "system")
    assert result == "ok"
    sleep.assert_called_once_with(1.5)


def test_timeout_exhaustion_raises_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    client = LLMClient(load_config())
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[requests.Timeout("slow"), requests.Timeout("slow")],
    ), patch("agent_doc_eval.llm_client.time.sleep"), pytest.raises(RuntimeError, match="LLM request failed after retries"):
        client._call_openai_compatible("prompt", "system")


def test_negative_retry_after_falls_back_to_linear_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "-5"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ), patch("agent_doc_eval.llm_client.time.sleep") as sleep:
        client._call_openai_compatible("prompt", "system")
    sleep.assert_called_once_with(1.5)


def test_dry_run_generate_cycles_through_sample_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    (tmp_path / "data" / "sample_outputs").mkdir(parents=True)
    (tmp_path / "data" / "sample_outputs" / "raw_1.txt").write_text("first", encoding="utf-8")
    (tmp_path / "data" / "sample_outputs" / "raw_2.txt").write_text("second", encoding="utf-8")
    client = LLMClient(load_config(force_dry_run=True))
    outputs = [client.generate("prompt", "RAW", 1, "sys") for _ in range(4)]
    assert outputs == ["first", "second", "first", "second"]


def test_dry_run_missing_sample_outputs_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    (tmp_path / "data" / "sample_outputs").mkdir(parents=True)
    client = LLMClient(load_config(force_dry_run=True))
    with pytest.raises(FileNotFoundError, match="Dry-run sample outputs not found"):
        client.generate("prompt", "RAW", 1, "sys")


def test_generate_live_path_delegates_to_http_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    with patch.object(client, "_call_openai_compatible", return_value="completion") as call:
        assert client.generate("prompt", "RAW", 1, "sys") == "completion"
    call.assert_called_once_with("prompt", "sys")
