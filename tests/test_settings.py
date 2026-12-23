import asyncio
from pathlib import Path

import pytest
from pydantic import ValidationError
from src.schemas import AppSettings


def test_default_settings_load(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    settings = AppSettings()

    assert settings.app_env == "development"
    assert settings.log_level == "INFO"
    assert settings.model_provider == "openai"
    assert settings.model_name == "gpt-4o-mini"
    assert settings.openai_api_key is None
    assert settings.request_timeout_seconds == 30.0


def test_env_overrides_and_secret_masking(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("MODEL_NAME", "claude-sonnet")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")

    settings = AppSettings()

    assert settings.app_env == "test"
    assert settings.model_name == "claude-sonnet"
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "sk-test-secret"
    assert "sk-test-secret" not in repr(settings)


def test_invalid_timeout_rejected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError):
        AppSettings(request_timeout_seconds=0)


async def test_async_runtime_smoke() -> None:
    await asyncio.sleep(0)
