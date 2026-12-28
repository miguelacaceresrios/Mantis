"""Configuración de Mantis.

Dos fuentes, con responsabilidades separadas:

- ``config/*.yaml`` (versionado): parámetros de mercado, estrategia y riesgo.
  Se carga con ``load_config`` y se valida con ``AppConfig``.
- ``.env`` o variables de entorno (NO versionado): credenciales. Cada grupo se
  carga por separado, solo cuando un módulo lo necesita, para que el backtest
  no exija credenciales.

Todos los modelos son inmutables y rechazan claves desconocidas: un error de
tipeo en el YAML falla al arrancar en lugar de ignorarse en silencio.
"""

from __future__ import annotations

from datetime import time, timedelta
from pathlib import Path
from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from mantis.data.timezones import MarketClock, ServerTimeRule
from mantis.strategy.killzones import Killzone, validate_killzones

__all__ = [
    "AppConfig",
    "KillzoneConfig",
    "MT5Credentials",
    "MarketConfig",
    "RiskConfig",
    "ServerTimeConfig",
    "TelegramCredentials",
    "load_config",
]


def _check_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"zona horaria desconocida: {name!r}") from exc
    return name


def _time_must_be_text(value: Any) -> Any:
    # Sin comillas, YAML convierte 17:00 en 1020 y pydantic lo leería como
    # 1020 segundos (00:17). Se exige texto para que ese error no pase.
    if not isinstance(value, str | time):
        raise ValueError('la hora debe ir entre comillas en el YAML, p. ej. "17:00"')
    return value


TimezoneName = Annotated[str, AfterValidator(_check_timezone)]
LocalTime = Annotated[time, BeforeValidator(_time_must_be_text)]
Percent = Annotated[float, Field(gt=0, le=100)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MarketConfig(_Model):
    timezone: TimezoneName
    rollover: LocalTime

    def to_clock(self) -> MarketClock:
        return MarketClock(tz=ZoneInfo(self.timezone), rollover=self.rollover)


class ServerTimeConfig(_Model):
    anchor_timezone: TimezoneName
    offset_hours: int = Field(ge=-12, le=14)

    def to_rule(self) -> ServerTimeRule:
        return ServerTimeRule(
            anchor_tz=ZoneInfo(self.anchor_timezone),
            offset=timedelta(hours=self.offset_hours),
        )


class RiskConfig(_Model):
    """Límites de riesgo. Los porcentajes son sobre el balance (0.5 = 0.5 %)."""

    risk_per_trade_pct: Percent
    max_daily_loss_pct: Percent
    max_weekly_loss_pct: Percent
    max_open_trades: int = Field(ge=1)
    max_same_direction_correlation: float = Field(gt=0, le=1)
    news_blackout_minutes: int = Field(ge=0)

    @model_validator(mode="after")
    def _limits_are_consistent(self) -> RiskConfig:
        if not self.risk_per_trade_pct <= self.max_daily_loss_pct <= self.max_weekly_loss_pct:
            raise ValueError(
                "se requiere risk_per_trade_pct <= max_daily_loss_pct <= max_weekly_loss_pct"
            )
        return self


class KillzoneConfig(_Model):
    """Killzone en hora local del mercado (docs/reglas/01-killzones.md)."""

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    start: LocalTime
    end: LocalTime
    enabled: bool

    def to_killzone(self) -> Killzone:
        return Killzone(name=self.name, start=self.start, end=self.end)


class AppConfig(_Model):
    market: MarketConfig
    server_time: ServerTimeConfig
    risk: RiskConfig
    killzones: tuple[KillzoneConfig, ...]

    @model_validator(mode="after")
    def _killzones_are_valid(self) -> AppConfig:
        names = [kz.name for kz in self.killzones]
        if len(names) != len(set(names)):
            raise ValueError(f"nombres de killzone repetidos: {names}")
        # Construir todas valida su duración, incluso las desactivadas.
        built = {cfg.name: cfg.to_killzone() for cfg in self.killzones}
        # Solo las activas no pueden solaparse (decisión D3).
        validate_killzones([built[cfg.name] for cfg in self.killzones if cfg.enabled])
        return self

    def active_killzones(self) -> tuple[Killzone, ...]:
        """Killzones con ``enabled: true``, en el orden del YAML."""
        return tuple(kz.to_killzone() for kz in self.killzones if kz.enabled)


def load_config(path: Path) -> AppConfig:
    """Lee y valida un archivo YAML de configuración."""
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: se esperaba un mapeo en la raíz del YAML")
    return AppConfig.model_validate(data)


# --- Credenciales (.env) -----------------------------------------------------


class MT5Credentials(BaseSettings):
    """Credenciales de MT5: variables ``MANTIS_MT5_*``."""

    model_config = SettingsConfigDict(
        env_prefix="MANTIS_MT5_", env_file=".env", extra="ignore", frozen=True
    )

    login: int
    password: SecretStr
    server: str = Field(min_length=1)
    path: Path | None = None


class TelegramCredentials(BaseSettings):
    """Credenciales de Telegram: variables ``MANTIS_TELEGRAM_*``."""

    model_config = SettingsConfigDict(
        env_prefix="MANTIS_TELEGRAM_", env_file=".env", extra="ignore", frozen=True
    )

    bot_token: SecretStr
    chat_id: str = Field(min_length=1)
