# 01 · Fundamentos de Forex

Lo mínimo necesario para entender cómo se mide el precio, cuánto cuesta operar y cuánto se arriesga en cada operación. Cada sección cierra con lo que implica para el código.

> Las cifras de los ejemplos son **ilustrativas**. Los valores reales (spread, tamaño de contrato, step de volumen) se leen del bróker en tiempo de ejecución.

---

## 1. Par de divisas

Un par como `EUR/USD` indica cuántas unidades de la segunda moneda cuesta una unidad de la primera.

- **Base:** la primera (`EUR`). Es lo que compras o vendes.
- **Cotizada:** la segunda (`USD`). Es la moneda en la que se expresa el precio y en la que se generan las ganancias o pérdidas.

Si `EUR/USD = 1.08500`, un euro cuesta 1.085 dólares.

- **Comprar (long)** apuesta a que la base se aprecie frente a la cotizada.
- **Vender (short)** apuesta a lo contrario. En Forex vender en corto no tiene ningún costo especial: es simétrico a comprar.

**Para el código:** en MT5 el par es un *símbolo* (`"EURUSD"`, a veces con sufijo del bróker: `"EURUSD.m"`, `"EURUSDz"`). El nombre exacto **no se supone**: va en `config/symbols.yaml`.

---

## 2. Bid, ask y spread

Siempre hay dos precios:

| Precio | Qué es | Quién lo usa |
| --- | --- | --- |
| **Bid** | Lo que el mercado te paga si vendes | Abres un short / cierras un long |
| **Ask** | Lo que pagas si compras | Abres un long / cierras un short |

**Spread** = `ask − bid`. Es el costo implícito de cada operación: un long abierto y cerrado al instante pierde exactamente el spread. El spread **varía**: se amplía en baja liquidez, en el rollover diario y alrededor de noticias.

**Para el código:**

- Las velas de MT5 se construyen con el **bid**. Un long entra al ask (bid + spread) y su SL/TP se ejecuta contra el bid. Un short entra al bid y su SL/TP se ejecuta contra el **ask**. Por eso un backtest que trabaja solo con velas bid y no suma el spread a los shorts subestima sus pérdidas. Esto lo resuelve `backtest/costs.py`.
- El spread de cada vela viene en la columna `spread` de `copy_rates_*`, en puntos. Es el dato que usaremos para el spread variable.

---

## 3. Punto y pip

| Unidad | Definición | EUR/USD (5 decimales) | USD/JPY (3 decimales) |
| --- | --- | --- | --- |
| **Punto** (`point`) | Mínimo cambio de precio que publica el bróker | 0.00001 | 0.001 |
| **Pip** | Convención del mercado; en brókers de 5 y 3 decimales vale 10 puntos | 0.0001 | 0.01 |

Ejemplo: si EUR/USD pasa de 1.08500 a 1.08624, se movió 124 puntos = 12.4 pips.

El pip es una convención y no es uniforme: en oro, índices o cripto cada bróker lo define distinto. El punto, en cambio, lo publica el bróker para cada símbolo y no admite interpretación.

**Para el código (propuesta):**

- La unidad interna es el **punto**, como entero. Los pips solo aparecen en la presentación: logs, Telegram y reportes.
- `point` y `digits` (cantidad de decimales del precio) se leen de `mt5.symbol_info(symbol)`. No se derivan del nombre del par.

---

## 4. Lote

El volumen de una orden se expresa en **lotes**.

| Nombre | Lotes | Unidades de la base (contrato típico de Forex) |
| --- | --- | --- |
| Estándar | 1.00 | 100 000 |
| Mini | 0.10 | 10 000 |
| Micro | 0.01 | 1 000 |

Cada símbolo tiene tres límites de volumen definidos por el bróker:

- `volume_min`: el lote mínimo (habitualmente 0.01).
- `volume_max`: el lote máximo.
- `volume_step`: el incremento permitido (habitualmente 0.01). Una orden de 0.403 lotes se rechaza si el step es 0.01.

Las cuentas **cent** expresan el balance en centavos: 1 000 "USC" equivalen a 10 USD reales. Sirven para operar en real con montos muy pequeños (fase 7 del roadmap).

**Para el código:** `trade_contract_size`, `volume_min`, `volume_max` y `volume_step` se leen de `symbol_info`. Nunca se suponen iguales a 100 000 o a 0.01.

---

## 5. Valor del pip (y del tick)

Es cuánto dinero gana o pierde **1 lote** cuando el precio se mueve 1 pip.

- Si la moneda **cotizada es la de la cuenta** (por ejemplo `EUR/USD` en una cuenta en USD), el valor es fijo: `100 000 × 0.0001 = 10 USD` por pip y por lote.
- Si **no lo es** (por ejemplo `USD/JPY` en una cuenta en USD), el valor nace en JPY (`100 000 × 0.01 = 1 000 JPY`) y hay que convertirlo a USD al tipo de cambio del momento. Por lo tanto **cambia con el precio**.

MT5 ya hace esa conversión y publica, por símbolo:

- `trade_tick_size`: tamaño de un tick en precio (normalmente igual a `point`).
- `trade_tick_value`: valor en **moneda de la cuenta** de un tick para 1 lote, calculado con el tipo de cambio actual.

**Para el código:** el sizing se calcula con `trade_tick_value` y `trade_tick_size` leídos **en el momento de la orden**, no con un "valor del pip" fijo en la configuración.

---

## 6. Tamaño de posición

La regla de Mantis: el lote se elige para que, si salta el SL, la pérdida sea exactamente el % de riesgo configurado (0.5% por defecto).

```
riesgo_dinero   = balance × riesgo_pct
pérdida_x_lote  = (distancia_SL_en_precio / tick_size) × tick_value
lote_bruto      = riesgo_dinero / pérdida_x_lote
lote            = floor(lote_bruto / volume_step) × volume_step
```

Es la fórmula habitual ("riesgo / (pips de SL × valor del pip)"), pero expresada en ticks para que funcione igual en cualquier símbolo.

### Ejemplo (cifras ilustrativas)

Cuenta de 10 000 USD, riesgo de 0.5%, short en EUR/USD con SL a 12.4 pips (124 puntos), `tick_size = 0.00001`, `tick_value = 1 USD` y `volume_step = 0.01`.

```
riesgo_dinero  = 10 000 × 0.005            = 50.00 USD
pérdida_x_lote = 124 ticks × 1 USD         = 124.00 USD
lote_bruto     = 50 / 124                  = 0.4032…
lote           = floor(0.4032… / 0.01) × 0.01 = 0.40
riesgo real    = 0.40 × 124                = 49.60 USD  (≤ 50 ✔)
```

### Por qué se redondea hacia abajo

Si se redondea al más cercano o hacia arriba, el riesgo real puede **superar** el límite configurado. Hacia abajo, el riesgo real queda siempre **igual o por debajo** de él.

### Casos borde (propuesta, pendiente de confirmar)

- Si `lote < volume_min`, **no se opera**. Subir al mínimo rompería el límite de riesgo. Pasa con SL muy amplios o cuentas pequeñas, y la señal se registra como descartada, con el motivo.
- Si `lote > volume_max`, se limita a `volume_max`. El riesgo real queda por debajo del objetivo, que es el lado seguro.
- El spread y la comisión **no** están dentro de esa pérdida. Un long sale contra el bid, así que la pérdida efectiva al tocar el SL incluye el spread de salida. Hay que decidir si el riesgo se calcula sobre la distancia al SL más el spread estimado (más conservador). Queda como decisión abierta.

---

## 7. Margen y apalancamiento

- **Margen:** dinero que el bróker retiene como garantía mientras la posición está abierta. No es un costo: se libera al cerrar.
- **Apalancamiento:** relación entre el tamaño de la posición y el margen. Con 1:30, una posición de 100 000 USD retiene unos 3 333 USD.
- **Margin call / stop out:** si las pérdidas abiertas dejan el margen libre por debajo de un umbral, el bróker cierra posiciones por su cuenta.

Un punto que suele confundir: **el apalancamiento no cambia el riesgo por operación de Mantis.** El riesgo lo fijan el lote y la distancia al SL (sección 6). El apalancamiento solo limita el tamaño máximo de posición que se puede abrir. Más apalancamiento no significa más riesgo si el sizing es correcto. Lo que sí hace es permitir el error de abrir de más.

**Para el código:** antes de enviar una orden se verifica que haya margen suficiente con `mt5.order_check` (o `mt5.order_calc_margin`). Si no lo hay, la orden no se envía y se registra el motivo.

---

## 8. Otros costos

| Costo | Qué es | Dónde se modela |
| --- | --- | --- |
| **Spread** | Diferencia entre ask y bid (sección 2) | `backtest/costs.py` |
| **Comisión** | Cobro fijo por lote negociado, típico de cuentas ECN/RAW | `backtest/costs.py`, valor según el bróker |
| **Slippage** | Diferencia entre el precio pedido y el ejecutado. Es mayor en noticias y en órdenes stop | `backtest/costs.py`, modelo aleatorio |
| **Swap** | Interés que se cobra o se paga por mantener la posición abierta al pasar el rollover diario | Relevante solo si una operación cruza la medianoche del servidor |

Ninguno de estos valores se inventa: se obtienen del bróker elegido.

---

## Resumen: datos de `symbol_info` que usará Mantis

| Campo | Uso |
| --- | --- |
| `point`, `digits` | Unidad interna de precio y redondeo al enviar órdenes |
| `trade_tick_size`, `trade_tick_value` | Cálculo del tamaño de posición |
| `trade_contract_size` | Validación y reportes |
| `volume_min`, `volume_max`, `volume_step` | Redondeo y límites del lote |
| `spread` | Spread actual (en vivo); en el histórico se usa la columna `spread` de las velas |
