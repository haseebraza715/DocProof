"""Unit coverage for environment/config parsing and validation."""

import pytest

from agent_doc_eval.config import _as_bool, _as_float, _as_int, load_config


def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENAI_BASE_URL",
        "OPENROUTER_BASE_URL",
        "OPENAI_MODEL",
        "OPENROUTER_MODEL",
        "N_TRIALS",
        "OPENAI_TIMEOUT_SECONDS",
        "OPENROUTER_TIMEOUT_SECONDS",
        "DRY_RUN",
        "LLM_TEMPERATURE",
        "LLM_MAX_TOKENS",
        "LLM_MAX_RETRIES",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults_without_any_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", "/nonexistent/root")
    config = load_config()
    assert config.model == "gpt-4o-mini"
    assert config.n_trials == 5
    assert config.timeout_seconds == 60
    assert config.temperature == 0.2
    assert config.max_tokens == 2000
    assert config.max_retries == 3
    assert config.dry_run is True, "no API key must imply dry-run by default"
    assert config.openai_base_url == "https://api.openai.com/v1"


def test_trials_override_beats_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("N_TRIALS", "7")
    config = load_config(trials_override=3)
    assert config.n_trials == 3
    assert load_config().n_trials == 7


def test_invalid_trials_env_falls_back_to_default(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("N_TRIALS", "not-a-number")
    assert load_config().n_trials == 5


def test_zero_trials_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("N_TRIALS", "0")
    with pytest.raises(ValueError, match="N_TRIALS"):
        load_config()


def test_negative_trials_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("N_TRIALS", "-2")
    with pytest.raises(ValueError, match="N_TRIALS"):
        load_config()


def test_temperature_parsed_and_bounds_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("LLM_TEMPERATURE", "0.5")
    assert load_config().temperature == 0.5
    monkeypatch.setenv("LLM_TEMPERATURE", "bogus")
    assert load_config().temperature == 0.2
    monkeypatch.setenv("LLM_TEMPERATURE", "2.5")
    with pytest.raises(ValueError, match="LLM_TEMPERATURE"):
        load_config()
    monkeypatch.setenv("LLM_TEMPERATURE", "-0.1")
    with pytest.raises(ValueError, match="LLM_TEMPERATURE"):
        load_config()


def test_max_tokens_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("LLM_MAX_TOKENS", "0")
    with pytest.raises(ValueError, match="LLM_MAX_TOKENS"):
        load_config()
    monkeypatch.setenv("LLM_MAX_TOKENS", "junk")
    assert load_config().max_tokens == 2000


def test_max_retries_clamped_to_one(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("LLM_MAX_RETRIES", "0")
    assert load_config().max_retries == 1
    monkeypatch.setenv("LLM_MAX_RETRIES", "5")
    assert load_config().max_retries == 5


def test_timeout_seconds_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValueError, match="timeout_seconds"):
        load_config()
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "42")
    assert load_config().timeout_seconds == 42


def test_model_resolution_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_MODEL", "openai-model")
    monkeypatch.setenv("OPENROUTER_MODEL", "router-model")
    assert load_config().model == "openai-model"
    monkeypatch.delenv("OPENAI_MODEL")
    assert load_config().model == "router-model"
    assert load_config(model_override="custom-model").model == "custom-model"


def test_base_url_trailing_slash_stripped(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.com/v1/")
    assert load_config().openai_base_url == "https://example.com/v1"


def test_api_key_enables_live_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert load_config().dry_run is False


def test_dry_run_env_force(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("DRY_RUN", "true")
    assert load_config().dry_run is True


def test_force_dry_run_wins_over_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    _clean_env(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert load_config(force_dry_run=True).dry_run is True


def test_boolean_coercion_accepts_common_true_forms() -> None:
    for value in ("1", "true", "TRUE", "yes", "y", "on", "  on "):
        assert _as_bool(value) is True
    for falsy in ("0", "false", "no", "n", "off", "", "garbage", None):
        assert _as_bool(falsy, default=False) is False


def test_int_coercion_falls_back_on_garbage() -> None:
    assert _as_int("12", default=5) == 12
    assert _as_int("abc", default=5) == 5
    assert _as_int(None, default=5) == 5
    assert _as_int(" 7 ", default=5) == 7


def test_float_coercion_falls_back_on_garbage() -> None:
    assert _as_float("1.5", default=0.2) == 1.5
    assert _as_float("xyz", default=0.2) == 0.2
    assert _as_float(None, default=0.2) == 0.2
