from unittest.mock import Mock, patch

import pytest
import requests

from agent_doc_eval.config import load_config
from agent_doc_eval.llm_client import LLMClient


def test_unauthorized_response_is_not_retried(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "bad")
    response = Mock(status_code=401)
    response.raise_for_status.side_effect = requests.HTTPError("401 unauthorized")
    client = LLMClient(load_config())
    with patch("agent_doc_eval.llm_client.requests.post", return_value=response) as post:
        with pytest.raises(requests.HTTPError):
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


def test_retry_after_header_is_honored(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "2"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ) as post:
        with patch("agent_doc_eval.llm_client.time.sleep") as sleep:
            result = client._call_openai_compatible("prompt", "system")
    assert result == "ok"
    assert post.call_count == 2
    sleep.assert_called_once_with(2.0)


def test_retry_after_header_is_capped(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "9999"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ):
        with patch("agent_doc_eval.llm_client.time.sleep") as sleep:
            client._call_openai_compatible("prompt", "system")
    sleep.assert_called_once_with(30.0)


def test_invalid_retry_after_falls_back_to_linear_delay(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "key")
    client = LLMClient(load_config())
    rate_limited = _mock_response(429, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})
    with patch(
        "agent_doc_eval.llm_client.requests.post",
        side_effect=[rate_limited, _success_response()],
    ):
        with patch("agent_doc_eval.llm_client.time.sleep") as sleep:
            client._call_openai_compatible("prompt", "system")
    sleep.assert_called_once_with(1.5)


def test_generation_parameters_load_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("LLM_TEMPERATURE", "0")
    monkeypatch.setenv("LLM_MAX_TOKENS", "777")
    monkeypatch.setenv("LLM_MAX_RETRIES", "2")
    config = load_config(force_dry_run=True)
    assert config.temperature == 0
    assert config.max_tokens == 777
    assert config.max_retries == 2
