# Documentación de Mantis

El [README principal](../README.md) es el documento maestro: qué es el proyecto, sus reglas y su roadmap. Esta carpeta explica el **porqué** y el **cómo** de cada pieza.

## Estructura

| Carpeta | Contenido |
| --- | --- |
| `conceptos/` | Conceptos de mercado explicados para alguien que programa, con lo que implican para el código. |
| `reglas/` | Definición formal de cada filtro ICT: entradas, salidas, supuestos y casos borde. Fase 0 del roadmap. |
| `decisiones/` | Registro de decisiones técnicas (ADR): contexto, opciones, decisión y consecuencias. |
| `guias/` | Pasos prácticos: instalación, configuración y diagnóstico. |

Las carpetas se crean cuando entra su primer documento.

## Índice

### Conceptos

1. [Fundamentos de Forex](conceptos/01-fundamentos-forex.md): par, bid/ask, spread, pip, punto, lote, valor del pip, margen y cálculo del tamaño de posición.
2. [Sesiones, zonas horarias y tiempo de las velas](conceptos/02-sesiones-y-zonas-horarias.md): horario del mercado, killzones, DST, hora del servidor MT5, aperturas de referencia y look-ahead.

### Reglas

1. [Killzones](reglas/01-killzones.md): ventanas horarias de Londres y Nueva York; regla de pertenencia de una vela. **Aprobada e implementada.**

### Guías

1. [Instalar MetaTrader 5](guias/01-instalar-metatrader5.md): cuenta demo, configuración para Python y diagnóstico con `scripts/check_mt5.py`.
