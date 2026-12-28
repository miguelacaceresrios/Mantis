# Regla 01 · Killzones

**Estado:** aprobada (D1–D5 confirmadas el 2026-12-18) e implementada.
**Módulo:** `mantis/strategy/killzones.py`
**Depende de:** [conceptos/02](../conceptos/02-sesiones-y-zonas-horarias.md), `mantis.data.timezones`

---

## 1. Propósito

Filtrar por **horario**. Mantis solo busca entradas en ventanas donde, según ICT, entra el volumen institucional (Londres y Nueva York). Fuera de esas ventanas no hay señal, aunque los demás filtros estén alineados.

Es el filtro más objetivo de todos: no interpreta el precio, solo mira el reloj. Por eso es el primero que se formaliza.

---

## 2. Definición formal

### Parámetros (config)

Cada killzone tiene:

| Campo | Tipo | Ejemplo | Significado |
| --- | --- | --- | --- |
| `name` | texto | `london` | Identificador, se guarda con la señal |
| `start` | hora local | `"02:00"` | Inicio, **incluido** |
| `end` | hora local | `"05:00"` | Fin, **excluido** |

Todas las horas están en `market.timezone` (Nueva York). Si `end <= start`, la ventana cruza la medianoche; por ejemplo, Asia `20:00 → 00:00`.

### Entrada

- Una vela, dada por su hora de apertura (UTC, tz-aware) y su temporalidad (`timedelta`).
- La lista de killzones activas y el `MarketClock`.

### Salida

- El `name` de la killzone que contiene la vela, o `None` si no está en ninguna.

### Regla de pertenencia

Una vela pertenece a una killzone si su intervalo **completo** está dentro de la ventana:

```
start_kz ≤ apertura_vela   y   cierre_vela ≤ end_kz
```

donde `cierre_vela = apertura_vela + temporalidad`, y `start_kz` y `end_kz` son los instantes UTC de la ventana **en la fecha local de Nueva York** de la vela.

La regla se evalúa **al cierre** de la vela, como todos los filtros, para no usar información futura.

### Por qué "intervalo completo" y no "la apertura está dentro"

Con la regla "la apertura está dentro", una H1 que abre a las 04:00 en una killzone que termina a las 04:30 contaría como dentro aunque la mitad de la vela quede fuera. Con la regla completa el resultado no depende de cómo caigan los bordes y se comporta igual en cualquier temporalidad: una vela más larga que la ventana nunca pertenece a ella.

---

## 3. Valores por defecto propuestos

Las killzones de ICT no tienen una definición oficial única: según la fuente, varían ±30–60 min. Esta es una de las versiones más citadas, en hora de Nueva York:

| Killzone | Inicio | Fin | ¿Activa por defecto? |
| --- | --- | --- | --- |
| `london` | 02:00 | 05:00 | Sí |
| `new_york` | 07:00 | 10:00 | Sí |
| `london_close` | 10:00 | 12:00 | No |
| `asia` | 20:00 | 00:00 | No |

**[D1]** ¿Usamos estas horas como punto de partida? Después se ajustan con la prueba de sensibilidad del backtest (±10%), no a ojo.

**[D2]** ¿Activamos solo Londres y Nueva York, como dice el README?

---

## 4. Ejemplos

Killzone Nueva York: 07:00–10:00 NY.

| Vela | Apertura NY | Cierre NY | ¿Pertenece? | Motivo |
| --- | --- | --- | --- | --- |
| M5 | 07:00 | 07:05 | Sí | Borde de inicio incluido |
| M5 | 09:55 | 10:00 | Sí | Cierra justo en el fin, que está excluido |
| M5 | 10:00 | 10:05 | No | Empieza en el fin |
| M5 | 06:55 | 07:00 | No | Termina en el inicio |
| H1 | 09:00 | 10:00 | Sí | Completa dentro |
| H4 | 08:00 | 12:00 | No | Más larga que la ventana |

Con el cambio de horario no hay casos especiales: como las horas están en Nueva York, 07:00 NY es 12:00 UTC en invierno y 11:00 UTC en verano, y el código lo resuelve solo.

---

## 5. Casos borde

| Caso | Comportamiento | Motivo |
| --- | --- | --- |
| Ventana que cruza medianoche (`asia`) | Si `end <= start`, `end` cae en el día siguiente | La fecha de referencia es la de **inicio** |
| Vela en una killzone que cruza medianoche, del lado de después de las 00:00 | Pertenece a la ventana que empezó el día **anterior** | Hay que revisar la ventana de ese día también |
| Mercado cerrado (sábado, viernes ≥ 17:00) | `None` | No hay velas, pero se cubre igual |
| Dos killzones activas solapadas | Error al cargar la config | La salida es una sola; un solape haría ambiguo el resultado **[D3]** |
| Hora de la ventana inexistente o repetida por DST | No ocurre: los cambios de NY son el domingo a las 02:00, con el mercado cerrado | Si ocurriera, `timezones` lanza un error |
| Feriados (Navidad, Año Nuevo, feriados de EE. UU. o Reino Unido) | **No** se excluyen en esta regla | Es otro filtro (calendario), fuera de alcance **[D4]** |
| Temporalidades no alineadas (p. ej. M7) | No se soportan | Las temporalidades de MT5 están alineadas a la hora |

---

## 6. Supuestos

1. Las ventanas se definen en hora de Nueva York y siguen su horario de verano. **No** se ajustan al horario de Londres en las semanas de "brecha" de marzo y octubre-noviembre. Durante esas semanas, la killzone de Londres queda una hora corrida respecto a la hora local de Londres. **[D5]**
2. Las velas provienen de MT5 ya convertidas a UTC por `server_epoch_to_utc`.
3. El filtro no mira el precio ni el volumen; solo el tiempo.

---

## 7. Tests requeridos

- Todos los ejemplos de la sección 4, en invierno y en verano.
- Bordes de inicio y fin, exactos y con un segundo de diferencia.
- La ventana `asia` antes y después de la medianoche.
- Rechazo de configuraciones solapadas y de ventanas con duración cero.
- La misma vela en semanas de "brecha" (marzo) da el mismo resultado en hora NY.
- Fechas sin zona horaria lanzan un error.

---

## 8. Decisiones abiertas

| # | Pregunta | Propuesta |
| --- | --- | --- |
| D1 | Horas de cada killzone | Las de la sección 3 como punto de partida |
| D2 | Killzones activas | Solo `london` y `new_york` |
| D3 | ¿Se permiten solapes? | No, error al cargar la config |
| D4 | ¿Excluir feriados aquí? | No; se trata en un filtro de calendario aparte |
| D5 | ¿Londres sigue el DST de Londres o el de NY? | El de NY, como ICT. Revisarlo si el backtest muestra diferencias en las semanas de brecha |
