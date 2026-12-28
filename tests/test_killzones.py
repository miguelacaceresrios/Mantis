"""Tests de mantis.strategy.killzones (docs/reglas/01-killzones.md, sección 7)."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from mantis.data.timezones import MarketClock
from mantis.strategy.killzones import Killzone, killzone_for, validate_killzones

NY = ZoneInfo("America/New_York")
CLOCK = MarketClock(tz=NY, rollover=time(17, 0))

LONDON = Killzone("london", time(2, 0), time(5, 0))
NEW_YORK = Killzone("new_york", time(7, 0), time(10, 0))
ASIA = Killzone("asia", time(20, 0), time(0, 0))
ACTIVE = (LONDON, NEW_YORK)

M5 = timedelta(minutes=5)
H1 = timedelta(hours=1)
H4 = timedelta(hours=4)

# Miércoles en invierno (UTC-5), en verano (UTC-4) y en la brecha de marzo.
WINTER = (2026, 1, 14)
SUMMER = (2026, 7, 15)
GAP = (2026, 3, 18)


def ny(day: tuple[int, int, int], hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(*day, hour, minute, second, tzinfo=NY)


# --- Ejemplos de la sección 4 -------------------------------------------------

SECTION_4 = [
    (7, 0, M5, "new_york"),  # borde de inicio incluido
    (9, 55, M5, "new_york"),  # cierra justo en el fin
    (10, 0, M5, None),  # empieza en el fin
    (6, 55, M5, None),  # termina en el inicio
    (9, 0, H1, "new_york"),  # H1 completa dentro
    (8, 0, H4, None),  # más larga que la ventana
    (2, 0, M5, "london"),
    (4, 55, M5, "london"),
    (5, 0, M5, None),
    (12, 0, M5, None),  # fuera de toda killzone
]


@pytest.mark.parametrize("day", [WINTER, SUMMER, GAP], ids=["winter", "summer", "gap"])
@pytest.mark.parametrize(("hour", "minute", "tf", "expected"), SECTION_4)
def test_section_4_examples(
    day: tuple[int, int, int], hour: int, minute: int, tf: timedelta, expected: str | None
) -> None:
    assert killzone_for(ny(day, hour, minute), tf, ACTIVE, CLOCK) == expected


def test_same_ny_hour_is_different_utc_hour() -> None:
    """El DST lo resuelve la zona horaria: 07:00 NY es 12:00 UTC en invierno y 11:00 en verano."""
    winter = datetime(2026, 1, 14, 12, 0, tzinfo=UTC)
    summer = datetime(2026, 7, 15, 11, 0, tzinfo=UTC)
    assert killzone_for(winter, M5, ACTIVE, CLOCK) == "new_york"
    assert killzone_for(summer, M5, ACTIVE, CLOCK) == "new_york"
    assert killzone_for(summer + timedelta(hours=1, minutes=-5), M5, ACTIVE, CLOCK) == "new_york"
    assert killzone_for(winter - timedelta(minutes=5), M5, ACTIVE, CLOCK) is None


# --- Bordes al segundo ---------------------------------------------------------


@pytest.mark.parametrize(
    ("open_time", "expected"),
    [
        (ny(WINTER, 6, 59, 59), None),  # empieza un segundo antes
        (ny(WINTER, 7, 0, 0), "new_york"),
        (ny(WINTER, 9, 59, 59), None),  # su cierre pasa del fin
    ],
)
def test_edges_to_the_second(open_time: datetime, expected: str | None) -> None:
    assert killzone_for(open_time, timedelta(seconds=2), ACTIVE, CLOCK) == expected


# --- Ventana que cruza la medianoche ----------------------------------------


@pytest.mark.parametrize(
    ("open_time", "expected"),
    [
        (ny(WINTER, 20, 0), "asia"),
        (ny(WINTER, 23, 55), "asia"),  # cierra justo en 00:00
        (ny(WINTER, 19, 55), None),
        (ny((2026, 1, 15), 0, 0), None),  # 00:00 es el fin, excluido
    ],
)
def test_window_crossing_midnight(open_time: datetime, expected: str | None) -> None:
    assert killzone_for(open_time, M5, (ASIA,), CLOCK) == expected


def test_after_midnight_belongs_to_previous_day_window() -> None:
    late = Killzone("late", time(22, 0), time(2, 0))
    after_midnight = ny((2026, 1, 15), 1, 0)  # jueves 01:00, ventana del miércoles
    assert killzone_for(after_midnight, M5, (late,), CLOCK) == "late"
    assert killzone_for(ny((2026, 1, 15), 2, 0), M5, (late,), CLOCK) is None


# --- Mercado cerrado y entradas inválidas ------------------------------------


def test_closed_market_returns_none() -> None:
    saturday = ny((2026, 1, 17), 8, 0)
    assert killzone_for(saturday, M5, ACTIVE, CLOCK) is None


def test_naive_datetime_is_rejected() -> None:
    naive = ny(WINTER, 8, 0).replace(tzinfo=None)
    with pytest.raises(ValueError, match="sin zona horaria"):
        killzone_for(naive, M5, ACTIVE, CLOCK)


def test_no_killzones_returns_none() -> None:
    assert killzone_for(ny(WINTER, 8, 0), M5, (), CLOCK) is None


# --- Validación de killzones ----------------------------------------------------


def test_zero_duration_is_rejected() -> None:
    with pytest.raises(ValueError, match="no pueden ser iguales"):
        Killzone("bad", time(7, 0), time(7, 0))


def test_empty_name_is_rejected() -> None:
    with pytest.raises(ValueError, match="nombre"):
        Killzone("", time(7, 0), time(8, 0))


def test_aware_time_is_rejected() -> None:
    with pytest.raises(ValueError, match="sin tzinfo"):
        Killzone("bad", time(7, 0, tzinfo=UTC), time(8, 0))


def test_valid_set_passes() -> None:
    validate_killzones((LONDON, NEW_YORK, Killzone("london_close", time(10), time(12)), ASIA))


@pytest.mark.parametrize(
    "other",
    [
        Killzone("overlap", time(9, 0), time(11, 0)),
        Killzone("inside", time(8, 0), time(9, 0)),
        Killzone("midnight", time(23, 0), time(7, 30)),  # cruza medianoche y pisa NY
    ],
)
def test_overlap_is_rejected(other: Killzone) -> None:
    with pytest.raises(ValueError, match="se solapan"):
        validate_killzones((NEW_YORK, other))


def test_duplicate_names_are_rejected() -> None:
    with pytest.raises(ValueError, match="repetidos"):
        validate_killzones((NEW_YORK, Killzone("new_york", time(12), time(13))))
