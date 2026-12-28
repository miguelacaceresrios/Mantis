"""Filtro de killzones.

Definición formal: docs/reglas/01-killzones.md.

Una vela pertenece a una killzone si su intervalo completo
``[apertura, cierre)`` está dentro de la ventana ``[start, end)``, con las
horas expresadas en la zona del mercado (``MarketClock.tz``, Nueva York).
Si ``end <= start``, la ventana cruza la medianoche.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from mantis.data.timezones import (
    MarketClock,
    candle_close_time,
    ensure_utc,
    is_market_open,
    local_to_utc,
)

__all__ = ["Killzone", "killzone_for", "validate_killzones"]

_SECONDS_PER_DAY = 24 * 60 * 60
_ONE_DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class Killzone:
    """Ventana horaria ``[start, end)`` en hora local del mercado."""

    name: str
    start: time
    end: time

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("la killzone necesita un nombre")
        if self.start.tzinfo is not None or self.end.tzinfo is not None:
            raise ValueError(f"{self.name}: start y end deben ser horas locales, sin tzinfo")
        if self.start == self.end:
            raise ValueError(f"{self.name}: start y end no pueden ser iguales")

    @property
    def crosses_midnight(self) -> bool:
        return self.end <= self.start

    def bounds(self, day: date, clock: MarketClock) -> tuple[datetime, datetime]:
        """Instantes UTC de la ventana que **empieza** en la fecha local ``day``."""
        end_day = day + _ONE_DAY if self.crosses_midnight else day
        start = local_to_utc(datetime.combine(day, self.start), clock.tz)
        end = local_to_utc(datetime.combine(end_day, self.end), clock.tz)
        return start, end


def _seconds(t: time) -> int:
    return t.hour * 3600 + t.minute * 60 + t.second


def _segments(kz: Killzone) -> list[tuple[int, int]]:
    """La ventana como segmentos ``[a, b)`` en segundos dentro de un día."""
    start, end = _seconds(kz.start), _seconds(kz.end)
    if kz.crosses_midnight:
        return [(start, _SECONDS_PER_DAY), (0, end)]
    return [(start, end)]


def validate_killzones(killzones: Sequence[Killzone]) -> None:
    """Falla si hay nombres repetidos o ventanas solapadas (decisión D3)."""
    names = [kz.name for kz in killzones]
    if len(names) != len(set(names)):
        raise ValueError(f"nombres de killzone repetidos: {names}")
    for i, a in enumerate(killzones):
        for b in killzones[i + 1 :]:
            for a0, a1 in _segments(a):
                for b0, b1 in _segments(b):
                    if a0 < b1 and b0 < a1:
                        raise ValueError(f"las killzones {a.name!r} y {b.name!r} se solapan")


def killzone_for(
    candle_open: datetime,
    timeframe: timedelta,
    killzones: Sequence[Killzone],
    clock: MarketClock,
) -> str | None:
    """Nombre de la killzone que contiene completa la vela, o ``None``.

    Args:
        candle_open: apertura de la vela, tz-aware.
        timeframe: duración de la vela (temporalidad).
        killzones: killzones activas; se asume que pasaron ``validate_killzones``.
        clock: calendario del mercado.

    Una vela que cae después de medianoche puede pertenecer a una ventana que
    empezó el día local anterior, así que se revisan ambas fechas.
    """
    open_utc = ensure_utc(candle_open)
    close_utc = candle_close_time(open_utc, timeframe)
    if not is_market_open(open_utc, clock):
        return None
    local_day = open_utc.astimezone(clock.tz).date()
    for kz in killzones:
        for day in (local_day, local_day - _ONE_DAY):
            start, end = kz.bounds(day, clock)
            if start <= open_utc and close_utc <= end:
                return kz.name
    return None
