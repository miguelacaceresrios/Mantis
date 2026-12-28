"""Diagnóstico de la conexión con MetaTrader 5.

Uso (con MT5 abierto y la cuenta demo conectada):

    .venv\\Scripts\\python scripts\\check_mt5.py
    .venv\\Scripts\\python scripts\\check_mt5.py EURUSD GBPUSD

Solo lee información: no envía órdenes ni pide credenciales. Se conecta al
terminal que ya está abierto con la sesión iniciada.
Ver docs/guias/01-instalar-metatrader5.md.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import MetaTrader5 as mt5  # noqa: N813  (alias de la documentación oficial)

from mantis.config import load_config

DEFAULT_SYMBOLS = ("EURUSD", "GBPUSD")
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "default.yaml"
# Un tick más viejo que esto no sirve para estimar la hora del servidor.
MAX_TICK_AGE = timedelta(minutes=5)


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def check_terminal() -> bool:
    section("Terminal")
    info = mt5.terminal_info()
    if info is None:
        print(f"ERROR: sin información del terminal: {mt5.last_error()}")
        return False
    print(f"Nombre:              {info.name} (build {mt5.version()[1]})")
    print(f"Conectado al bróker: {info.connected}")
    print(f"Trading algorítmico: {info.trade_allowed}  (botón 'Algo Trading')")
    print(f"Máx. barras/gráfico: {info.maxbars}")
    return bool(info.connected)


def check_account() -> None:
    section("Cuenta")
    acc = mt5.account_info()
    if acc is None:
        print(f"ERROR: sin cuenta conectada: {mt5.last_error()}")
        return
    modes = {
        mt5.ACCOUNT_TRADE_MODE_DEMO: "DEMO",
        mt5.ACCOUNT_TRADE_MODE_CONTEST: "CONCURSO",
        mt5.ACCOUNT_TRADE_MODE_REAL: "REAL",
    }
    mode = modes.get(acc.trade_mode, f"desconocido ({acc.trade_mode})")
    print(f"Tipo:          {mode}")
    if acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_REAL:
        print("AVISO: es una cuenta REAL. Mantis debe usarse en DEMO hasta pasar la validación.")
    print(f"Servidor:      {acc.server}")
    print(f"Empresa:       {acc.company}")
    print(f"Moneda:        {acc.currency}")
    print(f"Apalancamiento: 1:{acc.leverage}")
    print(f"Balance:       {acc.balance}")


def check_symbol(name: str) -> None:
    section(f"Símbolo {name}")
    if not mt5.symbol_select(name, True):
        similar = [s.name for s in mt5.symbols_get(f"*{name}*") or ()]
        print(f"ERROR: no existe {name!r}. Parecidos: {similar or 'ninguno'}")
        return
    info = mt5.symbol_info(name)
    if info is None:
        print(f"ERROR: sin información: {mt5.last_error()}")
        return
    fields = (
        "digits", "point", "trade_tick_size", "trade_tick_value", "trade_contract_size",
        "volume_min", "volume_max", "volume_step", "spread", "spread_float",
        "currency_base", "currency_profit",
    )  # fmt: skip
    for field in fields:
        print(f"{field:20} {getattr(info, field)}")


def check_server_time(symbol: str) -> None:
    section("Hora del servidor")
    tick = mt5.symbol_info_tick(symbol)
    now = time.time()
    if tick is None:
        print(f"ERROR: sin tick de {symbol}: {mt5.last_error()}")
        return
    # tick.time es la hora de pared del servidor codificada como si fuera UTC.
    gap = timedelta(seconds=tick.time - now)
    observed = timedelta(hours=round(gap.total_seconds() / 3600))
    age = observed - gap
    if age > MAX_TICK_AGE:
        print(f"No se puede estimar: el último tick tiene {age} de antigüedad.")
        print("Hay que correrlo con el mercado abierto (domingo 17:00 a viernes 17:00 NY).")
        return

    rule = load_config(CONFIG_PATH).server_time.to_rule()
    now_utc = datetime.now(UTC)
    anchor_offset = now_utc.astimezone(rule.anchor_tz).utcoffset() or timedelta(0)
    expected = anchor_offset + rule.offset

    print(f"Desfase observado:   UTC{observed.total_seconds() / 3600:+.0f}")
    print(f"Desfase según config: UTC{expected.total_seconds() / 3600:+.0f}")
    if observed == expected:
        print("OK: coincide con config/default.yaml (server_time).")
    else:
        print("NO COINCIDE: hay que ajustar server_time en config/default.yaml.")


def main(symbols: list[str]) -> int:
    if not mt5.initialize():
        print(f"ERROR: no se pudo conectar con MT5: {mt5.last_error()}")
        print("¿Está MT5 abierto y con la sesión iniciada?")
        return 1
    try:
        if not check_terminal():
            print("El terminal no está conectado al bróker.")
            return 1
        check_account()
        for symbol in symbols:
            check_symbol(symbol)
        check_server_time(symbols[0])
    finally:
        mt5.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or list(DEFAULT_SYMBOLS)))
