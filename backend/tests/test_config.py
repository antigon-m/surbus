"""Тесты настроек приложения."""

from pathlib import Path

import pytest

from app.core.config import Settings


def test_controller_settings_can_be_overridden_from_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("SURBUS_CONTROLLER__ID", "77")
    monkeypatch.setenv("SURBUS_CONTROLLER__REG", "86003")
    monkeypatch.setenv("SURBUS_CONTROLLER__T", "custom-token")

    # ``env_file=".env"`` разрешается относительно текущего каталога, поэтому
    # пустая временная директория исключает влияние локального ``.env``.
    # Это позволяет не передавать параметр ``_env_file``, который не описан
    # в сгенерированной типизированной сигнатуре ``BaseSettings``.
    monkeypatch.chdir(tmp_path)
    settings = Settings()

    assert settings.CONTROLLER.id == 77
    assert settings.CONTROLLER.reg == 86003
    assert settings.CONTROLLER.t == "custom-token"
    assert settings.CONTROLLER.type == "Api10CommonController"
