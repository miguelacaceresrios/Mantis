# Mantis
 
> Bot de trading algorítmico para Forex sobre MetaTrader 5, basado en confluencia de sesgos (macro, apertura, SMT) y ventanas horarias de alta liquidez.
 
![status](https://img.shields.io/badge/estado-proyecto%20futuro-lightgrey)
![python](https://img.shields.io/badge/python-3.12-blue)
![platform](https://img.shields.io/badge/plataforma-MT5%20%7C%20Windows-informational)
![license](https://img.shields.io/badge/licencia-TBD-lightgrey)
 
**Mantis** es un sistema que espera quieto y solo ataca cuando varias condiciones se alinean, como la mantis religiosa. No predice el mercado: aplica reglas deterministas, mide su ventaja estadística y ejecuta con gestión de riesgo estricta.
 
> ⚠️ **Estado:** en planeación. Nada en este repositorio debe usarse con dinero real hasta superar las fases de validación descritas abajo.
 
---
 
## Tabla de contenido
 
- [Objetivos](#objetivos)
- [Cómo funciona](#cómo-funciona)
- [Arquitectura](#arquitectura)
- [Stack](#stack)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Gestión de riesgo](#gestión-de-riesgo)
- [Backtesting y validación](#backtesting-y-validación)
- [Notificaciones](#notificaciones)
- [Roadmap](#roadmap)
- [Criterios para pasar a real](#criterios-para-pasar-a-real)
- [Glosario](#glosario)
- [Aviso legal](#aviso-legal)
---
 
## Objetivos
 
- Pasar conceptos discrecionales (ICT / Smart Money) a **reglas reproducibles y testeables**.
- Hacer **backtests honestos**: con spread, comisión y slippage, y sin *look-ahead bias*.
- Que la ejecución en vivo sea **robusta**: tolerante a reinicios, desconexiones y rechazos del bróker.
- Que el riesgo sea **configurable y auditable** en cada operación.
- Que la **trazabilidad** sea completa: cada señal y cada orden quedan registradas con su contexto.
### No objetivos
 
- Prometer rentabilidad.
- Usar martingala, grid sin stop o cualquier esquema que esconda riesgo de ruina.
- Usar "IA" de caja negra para decidir entradas en esta primera versión.
---
 
## Cómo funciona
 
Cada vela cerrada pasa por una cadena de filtros. Solo se genera una señal si hay **confluencia** suficiente.
 
```
Datos MT5 ──► Sesgo Macro ──► Sesgo de Apertura ──► SMT ──► Killzone ──► Estructura ──► Señal
                (D1/W1)        (D/W/Midnight NY)   (correlación)  (horario)   (BOS/FVG)
                                                                                  │
                                                       Gestión de riesgo ◄────────┘
                                                              │
                                                       Ejecución MT5 ──► Telegram + DB
```
 
| Filtro | Pregunta que responde |
|---|---|
| **Sesgo Macro** | ¿Cuál es la tendencia de fondo en temporalidades altas? |
| **Sesgo de Apertura** | ¿El precio está por encima o por debajo de una apertura clave? |
| **SMT** | ¿Hay divergencia entre pares correlacionados (EUR/USD vs GBP/USD o DXY)? |
| **Killzone** | ¿Estamos en una ventana horaria de alta liquidez (Londres o Nueva York)? |
| **Estructura** | ¿Hay ruptura de estructura o un desequilibrio (FVG) que justifique la entrada? |
 
### Grados de señal
 
| Grado | Condición (tentativa) |
|---|---|
| `Standard` | Macro + Apertura + Killzone alineados |
| `Premium` | Lo de Standard + SMT a favor |
| `A+` | Lo de Premium + confirmación de estructura en LTF |
 
El grado puede modular el riesgo; por ejemplo, 0.25% / 0.5% / 0.75%.
 
---
 
## Arquitectura
 
```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  data/       │───►│  strategy/   │───►│  risk/       │
│  feed MT5    │    │  filtros     │    │  sizing, SL  │
└──────────────┘    └──────────────┘    └──────┬───────┘
                                               │
┌──────────────┐    ┌──────────────┐    ┌──────▼───────┐
│  notify/     │◄───│  storage/    │◄───│  execution/  │
│  Telegram    │    │  SQLite/PG   │    │  órdenes MT5 │
└──────────────┘    └──────────────┘    └──────────────┘
```
 
**Principios:**
 
- La lógica de estrategia es **pura**: no hace I/O, así que el mismo código corre en backtest y en vivo.
- La ejecución es **idempotente**: al reiniciar, reconcilia el estado con las posiciones abiertas en MT5.
- Toda la configuración está en archivos versionados. No hay "números mágicos" en el código.
---
 
## Stack
 
| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Conexión al bróker | `MetaTrader5` (paquete oficial, solo Windows) |
| Datos y cálculo | `pandas`, `numpy` |
| Backtesting | `vectorbt` / `backtesting.py` (por evaluar) |
| Persistencia | SQLite (dev) → PostgreSQL (prod) |
| Notificaciones | `python-telegram-bot` |
| Configuración | `pydantic-settings` + YAML |
| Logs | `structlog` |
| Tests | `pytest` |
| Infra | VPS Windows cercano al servidor del bróker |
| Producción (opcional) | Port del núcleo a EA en **MQL5** |
 
---
 
## Estructura del proyecto
 
```
mantis/
├── config/
│   ├── default.yaml          # parámetros de estrategia y riesgo
│   └── symbols.yaml          # pares, sesiones, correlaciones
├── mantis/
│   ├── data/                 # feed MT5, histórico, zonas horarias
│   ├── strategy/
│   │   ├── bias_macro.py
│   │   ├── bias_open.py
│   │   ├── smt.py
│   │   ├── killzones.py
│   │   ├── structure.py      # BOS, FVG, order blocks
│   │   └── confluence.py     # combina filtros y asigna grado
│   ├── risk/                 # sizing, límites diarios, exposición
│   ├── execution/            # envío de órdenes, reconciliación
│   ├── storage/              # modelos y repositorio de operaciones
│   ├── notify/               # mensajes de Telegram
│   └── main.py
├── backtest/
│   ├── engine.py
│   ├── costs.py              # spread, comisión, slippage
│   └── reports/
├── research/                 # notebooks exploratorios
├── tests/
├── .env.example
└── README.md
```
 
---
 
## Gestión de riesgo
 
| Regla | Valor por defecto |
|---|---|
| Riesgo por operación | 0.5% del balance |
| Pérdida máxima diaria | 2% → el bot se detiene hasta el día siguiente |
| Pérdida máxima semanal | 4% |
| Operaciones simultáneas | 2 |
| Exposición correlacionada | No abrir la misma dirección en pares con correlación > 0.8 |
| Stop loss | Obligatorio en toda orden, sin excepción |
| Noticias de alto impacto | No operar ±15 min (calendario económico) |
 
El tamaño de lote se calcula a partir de la distancia al SL, el valor del pip y el % de riesgo configurado.
 
---
 
## Backtesting y validación
 
Un backtest rentable **no** demuestra nada por sí solo. El proceso es este:
 
1. **Datos:** mínimo 5 años de M1/M5 con los spreads reales del bróker objetivo.
2. **Costos:** spread variable, comisión por lote y slippage aleatorio en cada operación.
3. **Sin look-ahead:** solo se usan velas cerradas, y los niveles diarios solo cuando ya son conocidos.
4. **Out-of-sample:** 70% de los datos para diseñar y 30% que no se toca hasta el final.
5. **Walk-forward:** reoptimizaciones en ventanas móviles.
6. **Monte Carlo:** reordenar operaciones para estimar el drawdown en el peor caso.
7. **Sensibilidad:** los resultados no deben colapsar si un parámetro se mueve ±10%.
### Métricas reportadas
 
`nº operaciones` · `win rate` · `R:R promedio` · `profit factor` · `expectancy (R)` · `max drawdown` · `racha perdedora máxima` · `Sharpe` · `retorno/drawdown`
 
---
 
## Notificaciones
 
Mensajes a Telegram al generar una señal, al ejecutar, al cerrar y ante errores críticos.
 
```
🦗 MANTIS · SEÑAL
Par: EUR/USD   Decisión: VENDER   Grado: Premium
Macro: BAJISTA · Apertura: BAJISTA · SMT: BAJISTA
Killzone: Nueva York
Riesgo: 0.5% · SL: 12.4 pips · TP: 2R
```
 
---
 
## Roadmap
 
- [ ] **Fase 0 — Investigación:** formalizar cada concepto ICT como regla y documentar sus supuestos
- [ ] **Fase 1 — Datos:** conexión MT5, descarga de histórico, normalización de zonas horarias y DST
- [ ] **Fase 2 — Estrategia:** implementar los filtros con tests unitarios
- [ ] **Fase 3 — Backtest:** motor con costos reales y reportes de métricas
- [ ] **Fase 4 — Validación:** out-of-sample, walk-forward y Monte Carlo
- [ ] **Fase 5 — Ejecución demo:** bot en vivo en cuenta demo, reconciliación y Telegram
- [ ] **Fase 6 — Forward test:** mínimo 3 meses en demo comparando contra el backtest
- [ ] **Fase 7 — Real controlado:** cuenta pequeña o cent con riesgo reducido
- [ ] **Fase 8 (opcional):** port a MQL5, dashboard web, multi-cuenta
---
 
## Criterios para pasar a real
 
Antes de tocar dinero real deben cumplirse **todos**:
 
- [ ] ≥ 200 operaciones en backtest out-of-sample con *profit factor* > 1.3
- [ ] Drawdown máximo de Monte Carlo (percentil 95) aceptable para el capital
- [ ] ≥ 3 meses de forward test en demo con métricas dentro del rango del backtest
- [ ] Cero incidentes de ejecución sin resolver (órdenes huérfanas, duplicadas o sin SL)
- [ ] Bróker regulado elegido y costos reales verificados
---
 
## Glosario
 
| Término | Significado |
|---|---|
| **ICT** | *Inner Circle Trader*, metodología basada en liquidez y comportamiento institucional |
| **Killzone** | Ventana horaria de alta liquidez (Londres, Nueva York) |
| **SMT** | *Smart Money Technique*: divergencia entre activos correlacionados |
| **BOS** | *Break of Structure*: ruptura de un máximo o mínimo relevante |
| **FVG** | *Fair Value Gap*: desequilibrio de precio entre tres velas |
| **R** | Unidad de riesgo; 2R = ganar el doble de lo arriesgado |
| **Drawdown** | Caída desde un máximo de la curva de capital |
| **Look-ahead bias** | Usar en el backtest información que no se conocía en ese momento |
 
---
 
## Aviso legal
 
Este proyecto es de carácter educativo y experimental. El trading de divisas con apalancamiento conlleva un **alto riesgo de pérdida**. Nada en este repositorio es asesoría financiera. Los resultados pasados, simulados o reales no garantizan resultados futuros.
 
---
 
<sub>Mantis · Isometrical Digital Solutions</sub>
 
