"""Tests de mantis.data.timezones.

Los valores esperados salen de reglas oficiales de DST (2026):
EE. UU. cambia el 8 de marzo y el 1 de noviembre.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from mantis.data.timezones import (
    MarketClock,
    ServerTimeRule,
    candle_close_time,
    daily_open,
    ensure_utc,
    is_candle_closed,
    is_market_open,
    midnight_open,
    server_epoch_to_utc,
    trading_day,
    weekly_open,
)

NY = ZoneInfo("America/New_York")
CLOCK = MarketClock(tz=NY, rollover=time(17, 0))
# Bróker GMT+2/+3 alineado con EE. UU.
US_ALIGNED = ServerTimeRule(anchor_tz=NY, offset=timedelta(hours=7))


def utc(
    year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0
) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def ny(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=NY)


def server_epoch(year: int, month: int, day: int, hour: int, minute: int) -> int:
    """Hora de pared del servidor codificada como MT5 (segundos 'como si UTC')."""
    return int(utc(year, month, day, hour, minute).timestamp())


# --- Hora del servidor -> UTC ------------------------------------------------


@pytest.mark.parametrize(
    ("server_wall", "expected_utc"),
    [
        # Tabla de la sección 3 del doc 02: killzone NY a las 15:00 del servidor.
        ((2026, 1, 15, 15, 0), (2026, 1, 15, 13, 0)),  # invierno
        ((2026, 3, 15, 15, 0), (2026, 3, 15, 12, 0)),  # brecha EE. UU. / Europa
        ((2026, 7, 15, 15, 0), (2026, 7, 15, 12, 0)),  # verano
        # 00:00 del servidor = 17:00 NY del día anterior.
        ((2026, 1, 13, 0, 0), (2026, 1, 12, 22, 0)),
        ((2026, 7, 14, 0, 0), (2026, 7, 13, 21, 0)),
    ],
)
def test_server_to_utc_us_aligned(
    server_wall: tuple[int, ...], expected_utc: tuple[int, ...]
) -> None:
    assert server_epoch_to_utc(server_epoch(*server_wall), US_ALIGNED) == utc(*expected_utc)


def test_server_to_utc_fixed_offset() -> None:
    rule = ServerTimeRule(anchor_tz=UTC, offset=timedelta(hours=2))
    assert server_epoch_to_utc(server_epoch(2026, 7, 15, 15, 0), rule) == utc(2026, 7, 15, 13, 0)


def test_server_to_utc_returns_aware_utc() -> None:
    result = server_epoch_to_utc(server_epoch(2026, 1, 15, 15, 0), US_ALIGNED)
    assert result.tzinfo is UTC


@pytest.mark.parametrize(
    "server_wall",
    [
        (2026, 3, 8, 9, 30),  # 02:30 NY no existe (pasa a horario de verano)
        (2026, 11, 1, 8, 30),  # 01:30 NY ocurre dos veces (vuelve a invierno)
    ],
)
def test_server_to_utc_rejects_dst_edge(server_wall: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="ambigua o inexistente"):
        server_epoch_to_utc(server_epoch(*server_wall), US_ALIGNED)


# --- ensure_utc ---------------------------------------------------------------


def test_ensure_utc_rejects_naive() -> None:
    naive = utc(2026, 1, 15).replace(tzinfo=None)
    with pytest.raises(ValueError, match="sin zona horaria"):
        ensure_utc(naive)


def test_ensure_utc_converts() -> None:
    assert ensure_utc(ny(2026, 1, 15, 8, 0)) == utc(2026, 1, 15, 13, 0)


def test_market_clock_rejects_aware_rollover() -> None:
    with pytest.raises(ValueError, match="sin tzinfo"):
        MarketClock(tz=NY, rollover=time(17, 0, tzinfo=UTC))


# --- Mercado abierto / cerrado ----------------------------------------------


@pytest.mark.parametrize(
    ("ts", "expected"),
    [
        (ny(2026, 1, 16, 16, 59), True),  # viernes antes del cierre
        (ny(2026, 1, 16, 17, 0), False),  # viernes al cierre
        (ny(2026, 1, 17, 12, 0), False),  # sábado
        (ny(2026, 1, 18, 16, 59), False),  # domingo antes de abrir
        (ny(2026, 1, 18, 17, 0), True),  # domingo al abrir
        (ny(2026, 1, 14, 3, 0), True),  # miércoles
    ],
)
def test_is_market_open(ts: datetime, expected: bool) -> None:
    assert is_market_open(ts, CLOCK) is expected


# --- Día de trading -----------------------------------------------------------


@pytest.mark.parametrize(
    ("ts", "expected"),
    [
        (ny(2026, 1, 15, 16, 59), date(2026, 1, 15)),
        (ny(2026, 1, 15, 17, 0), date(2026, 1, 16)),  # después del rollover
        (ny(2026, 1, 18, 17, 0), date(2026, 1, 19)),  # domingo -> lunes
        (ny(2026, 3, 8, 18, 0), date(2026, 3, 9)),  # domingo del cambio de hora
    ],
)
def test_trading_day(ts: datetime, expected: date) -> None:
    assert trading_day(ts, CLOCK) == expected


def test_trading_day_rejects_closed_market() -> None:
    with pytest.raises(ValueError, match="mercado cerrado"):
        trading_day(ny(2026, 1, 17, 12, 0), CLOCK)


# --- Aperturas de referencia --------------------------------------------------


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 1, 15), utc(2026, 1, 14, 22, 0)),  # invierno: 17:00 NY = 22:00 UTC
        (date(2026, 7, 15), utc(2026, 7, 14, 21, 0)),  # verano: 17:00 NY = 21:00 UTC
        (date(2026, 3, 9), utc(2026, 3, 8, 21, 0)),  # lunes tras el cambio de hora
    ],
)
def test_daily_open(day: date, expected: datetime) -> None:
    assert daily_open(day, CLOCK) == expected


@pytest.mark.parametrize(
    "day",
    [date(2026, 1, 12), date(2026, 1, 14), date(2026, 1, 16)],  # lunes, miércoles, viernes
)
def test_weekly_open_is_sunday_rollover(day: date) -> None:
    assert weekly_open(day, CLOCK) == utc(2026, 1, 11, 22, 0)


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 1, 15), utc(2026, 1, 15, 5, 0)),
        (date(2026, 7, 15), utc(2026, 7, 15, 4, 0)),
    ],
)
def test_midnight_open(day: date, expected: datetime) -> None:
    assert midnight_open(day, CLOCK) == expected


@pytest.mark.parametrize("func", [daily_open, weekly_open, midnight_open])
def test_reference_opens_reject_weekend(func: object) -> None:
    assert callable(func)
    with pytest.raises(ValueError, match="no es un día de trading"):
        func(date(2026, 1, 17), CLOCK)


# --- Velas --------------------------------------------------------------------

M5 = timedelta(minutes=5)


def test_candle_close_time() -> None:
    assert candle_close_time(utc(2026, 1, 15, 10, 0), M5) == utc(2026, 1, 15, 10, 5)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (utc(2026, 1, 15, 10, 4, 59), False),
        (utc(2026, 1, 15, 10, 5), True),
    ],
)
def test_is_candle_closed(now: datetime, expected: bool) -> None:
    assert is_candle_closed(utc(2026, 1, 15, 10, 0), M5, now) is expected


def test_candle_rejects_non_positive_timeframe() -> None:
    with pytest.raises(ValueError, match="positivo"):
        candle_close_time(utc(2026, 1, 15, 10, 0), timedelta(0))
