"""Conversión de horas y calendario del mercado Forex.

Ver docs/conceptos/02-sesiones-y-zonas-horarias.md.

Convenciones:
- Toda fecha y hora que entra o sale de este módulo es ``datetime`` tz-aware.
  Las de salida están en UTC. Una fecha sin zona horaria es un error.
- La hora del servidor MT5 solo existe como segundos Unix "falsos" (como los
  entrega la API) y se convierte a UTC en ``server_epoch_to_utc``.
- Ningún valor de mercado está fijo aquí: la zona de referencia, la hora del
  rollover y la regla del servidor llegan como parámetros (desde la config).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo

__all__ = [
    "MarketClock",
    "ServerTimeRule",
    "candle_close_time",
    "daily_open",
    "ensure_utc",
    "is_candle_closed",
    "is_market_open",
    "local_to_utc",
    "midnight_open",
    "server_epoch_to_utc",
    "trading_day",
    "weekly_open",
]

_FRIDAY = 4
_SATURDAY = 5
_SUNDAY = 6


@dataclass(frozen=True, slots=True)
class ServerTimeRule:
    """Regla que define la hora del servidor MT5.

    ``hora_servidor = hora_de_pared(anchor_tz) + offset``

    Ejemplos:
    - Bróker GMT+2/+3 alineado con EE. UU.: ``anchor_tz=America/New_York``,
      ``offset=7 h``.
    - Bróker en GMT+2 fijo, sin DST: ``anchor_tz=UTC``, ``offset=2 h``.
    """

    anchor_tz: tzinfo
    offset: timedelta


@dataclass(frozen=True, slots=True)
class MarketClock:
    """Calendario del mercado.

    Attributes:
        tz: zona en la que se definen las reglas de mercado
            (``America/New_York``).
        rollover: hora local de ``tz`` en la que cambia el día de trading.
            También marca la apertura del domingo y el cierre del viernes.
    """

    tz: tzinfo
    rollover: time

    def __post_init__(self) -> None:
        if self.rollover.tzinfo is not None:
            raise ValueError("rollover debe ser una hora local, sin tzinfo")


def ensure_utc(ts: datetime) -> datetime:
    """Devuelve ``ts`` en UTC. Falla si ``ts`` no tiene zona horaria."""
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise ValueError(f"datetime sin zona horaria: {ts!r}")
    return ts.astimezone(UTC)


def local_to_utc(wall: datetime, tz: tzinfo) -> datetime:
    """Asigna ``tz`` a una hora de pared y la devuelve en UTC.

    Falla si la hora es ambigua (se repite al volver al horario de invierno)
    o inexistente (se salta al pasar al de verano). En vez de adivinar, se
    corta: con el mercado abierto esos casos no deberían aparecer nunca.
    """
    first = wall.replace(tzinfo=tz, fold=0)
    second = wall.replace(tzinfo=tz, fold=1)
    if first.utcoffset() != second.utcoffset():
        raise ValueError(f"hora ambigua o inexistente en {tz}: {wall:%Y-%m-%d %H:%M:%S}")
    return first.astimezone(UTC)


def server_epoch_to_utc(server_seconds: int, rule: ServerTimeRule) -> datetime:
    """Convierte el ``time`` de una vela o tick de MT5 a UTC.

    MT5 entrega la hora del servidor codificada como si fuera UTC. No es UTC:
    hay que interpretarla como hora de pared del servidor.
    """
    server_wall = datetime.fromtimestamp(server_seconds, tz=UTC).replace(tzinfo=None)
    return local_to_utc(server_wall - rule.offset, rule.anchor_tz)


def is_market_open(ts: datetime, clock: MarketClock) -> bool:
    """Indica si el mercado está abierto en el instante ``ts``.

    Abre el domingo en ``clock.rollover`` y cierra el viernes a esa misma hora,
    ambas en ``clock.tz``. No considera feriados ni cierres especiales.
    """
    local = ensure_utc(ts).astimezone(clock.tz)
    weekday, now = local.weekday(), local.time()
    if weekday == _SATURDAY:
        return False
    if weekday == _FRIDAY:
        return now < clock.rollover
    if weekday == _SUNDAY:
        return now >= clock.rollover
    return True


def trading_day(ts: datetime, clock: MarketClock) -> date:
    """Día de trading al que pertenece ``ts``.

    El día de trading D va de ``rollover`` del día D-1 a ``rollover`` del
    día D, en ``clock.tz``. Ejemplo: el martes 18:00 NY ya es miércoles.

    Raises:
        ValueError: si el mercado está cerrado en ``ts``.
    """
    if not is_market_open(ts, clock):
        raise ValueError(f"mercado cerrado en {ts.isoformat()}")
    local = ensure_utc(ts).astimezone(clock.tz)
    day = local.date()
    if local.time() >= clock.rollover:
        day += timedelta(days=1)
    return day


def _require_weekday(day: date) -> None:
    if day.weekday() >= _SATURDAY:
        raise ValueError(f"{day} no es un día de trading (sábado o domingo)")


def daily_open(day: date, clock: MarketClock) -> datetime:
    """Instante UTC en que abre el día de trading ``day`` (rollover del día anterior)."""
    _require_weekday(day)
    wall = datetime.combine(day - timedelta(days=1), clock.rollover)
    return local_to_utc(wall, clock.tz)


def weekly_open(day: date, clock: MarketClock) -> datetime:
    """Instante UTC en que abre la semana que contiene el día de trading ``day``."""
    _require_weekday(day)
    monday = day - timedelta(days=day.weekday())
    return daily_open(monday, clock)


def midnight_open(day: date, clock: MarketClock) -> datetime:
    """Instante UTC de la medianoche de ``clock.tz`` en ``day`` (midnight NY de ICT)."""
    _require_weekday(day)
    return local_to_utc(datetime.combine(day, time()), clock.tz)


def candle_close_time(open_time: datetime, timeframe: timedelta) -> datetime:
    """Hora UTC de cierre de una vela, a partir de su hora de apertura."""
    if timeframe <= timedelta(0):
        raise ValueError(f"timeframe debe ser positivo: {timeframe}")
    return ensure_utc(open_time) + timeframe


def is_candle_closed(open_time: datetime, timeframe: timedelta, now: datetime) -> bool:
    """Indica si la vela ya cerró en ``now``. Solo las velas cerradas se usan."""
    return candle_close_time(open_time, timeframe) <= ensure_utc(now)
