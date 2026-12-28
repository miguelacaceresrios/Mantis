"""Tests de mantis.config."""

from datetime import time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from mantis.config import AppConfig, MT5Credentials, TelegramCredentials, load_config

DEFAULT_YAML = Path(__file__).resolve().parents[1] / "config" / "default.yaml"


def valid_data() -> dict[str, Any]:
    return {
        "market": {"timezone": "America/New_York", "rollover": "17:00"},
        "server_time": {"anchor_timezone": "America/New_York", "offset_hours": 7},
        "risk": {
            "risk_per_trade_pct": 0.5,
            "max_daily_loss_pct": 2.0,
            "max_weekly_loss_pct": 4.0,
            "max_open_trades": 2,
            "max_same_direction_correlation": 0.8,
            "news_blackout_minutes": 15,
        },
        "killzones": [
            {"name": "london", "start": "02:00", "end": "05:00", "enabled": True},
            {"name": "new_york", "start": "07:00", "end": "10:00", "enabled": True},
        ],
    }


# --- Killzones -----------------------------------------------------------------


def test_default_yaml_active_killzones() -> None:
    names = [kz.name for kz in load_config(DEFAULT_YAML).active_killzones()]
    assert names == ["london", "new_york"]


def test_overlapping_active_killzones_are_rejected() -> None:
    data = valid_data()
    data["killzones"].append({"name": "x", "start": "09:00", "end": "11:00", "enabled": True})
    with pytest.raises(ValidationError, match="se solapan"):
        AppConfig.model_validate(data)


def test_overlapping_disabled_killzone_is_allowed() -> None:
    data = valid_data()
    data["killzones"].append({"name": "x", "start": "09:00", "end": "11:00", "enabled": False})
    assert len(AppConfig.model_validate(data).active_killzones()) == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "london", "start": "12:00", "end": "13:00", "enabled": False},  # repetido
        {"name": "x", "start": "12:00", "end": "12:00", "enabled": False},  # duración cero
        {"name": "New York", "start": "12:00", "end": "13:00", "enabled": False},  # nombre
        {"name": "x", "start": 720, "end": "13:00", "enabled": False},  # hora sin comillas
    ],
)
def test_invalid_killzone_is_rejected(bad: dict[str, Any]) -> None:
    data = valid_data()
    data["killzones"].append(bad)
    with pytest.raises(ValidationError):
        AppConfig.model_validate(data)


# --- default.yaml -------------------------------------------------------------


def test_default_yaml_loads() -> None:
    config = load_config(DEFAULT_YAML)
    assert config.market.rollover == time(17, 0)
    assert config.risk.risk_per_trade_pct == 0.5


def test_default_yaml_builds_timezone_objects() -> None:
    config = load_config(DEFAULT_YAML)
    clock = config.market.to_clock()
    rule = config.server_time.to_rule()
    assert clock.tz == ZoneInfo("America/New_York")
    assert clock.rollover == time(17, 0)
    assert rule.offset == timedelta(hours=7)


def test_load_config_rejects_non_mapping(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapeo"):
        load_config(path)


# --- Validaciones ----------------------------------------------------------------


def test_valid_data_passes() -> None:
    AppConfig.model_validate(valid_data())


def test_unquoted_yaml_time_is_rejected(tmp_path: Path) -> None:
    text = DEFAULT_YAML.read_text(encoding="utf-8").replace('"17:00"', "17:00")
    path = tmp_path / "unquoted.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValidationError, match="entre comillas"):
        load_config(path)


def test_unknown_key_is_rejected() -> None:
    data = valid_data()
    data["risk"]["risk_per_trade"] = 0.5  # error de tipeo
    with pytest.raises(ValidationError, match="Extra inputs"):
        AppConfig.model_validate(data)


def test_unknown_timezone_is_rejected() -> None:
    data = valid_data()
    data["market"]["timezone"] = "America/Nueva_York"
    with pytest.raises(ValidationError, match="zona horaria desconocida"):
        AppConfig.model_validate(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("risk_per_trade_pct", 0),
        ("risk_per_trade_pct", -1),
        ("max_open_trades", 0),
        ("max_same_direction_correlation", 1.5),
        ("news_blackout_minutes", -5),
    ],
)
def test_risk_bounds(field: str, value: float) -> None:
    data = valid_data()
    data["risk"][field] = value
    with pytest.raises(ValidationError):
        AppConfig.model_validate(data)


@pytest.mark.parametrize(
    ("per_trade", "daily", "weekly"),
    [
        (3.0, 2.0, 4.0),  # una operación arriesga más que el límite diario
        (0.5, 5.0, 4.0),  # límite diario mayor que el semanal
    ],
)
def test_risk_limits_must_be_consistent(per_trade: float, daily: float, weekly: float) -> None:
    data = valid_data()
    data["risk"].update(
        risk_per_trade_pct=per_trade, max_daily_loss_pct=daily, max_weekly_loss_pct=weekly
    )
    with pytest.raises(ValidationError, match="risk_per_trade_pct <="):
        AppConfig.model_validate(data)


def test_config_is_immutable() -> None:
    config = AppConfig.model_validate(valid_data())
    with pytest.raises(ValidationError):
        config.risk.max_open_trades = 10  # type: ignore[misc]


# --- Credenciales ----------------------------------------------------------------


def test_mt5_credentials_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MANTIS_MT5_LOGIN", "12345")
    monkeypatch.setenv("MANTIS_MT5_PASSWORD", "s3cret")
    monkeypatch.setenv("MANTIS_MT5_SERVER", "Demo-Server")
    creds = MT5Credentials(_env_file=None)
    assert creds.login == 12345
    assert creds.password.get_secret_value() == "s3cret"
    assert creds.path is None


def test_secrets_are_hidden_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MANTIS_TELEGRAM_BOT_TOKEN", "token-123")
    monkeypatch.setenv("MANTIS_TELEGRAM_CHAT_ID", "42")
    creds = TelegramCredentials(_env_file=None)
    assert "token-123" not in repr(creds)
    assert "token-123" not in str(creds.model_dump())


def test_missing_credentials_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LOGIN", "PASSWORD", "SERVER", "PATH"):
        monkeypatch.delenv(f"MANTIS_MT5_{name}", raising=False)
    with pytest.raises(ValidationError):
        MT5Credentials(_env_file=None)
