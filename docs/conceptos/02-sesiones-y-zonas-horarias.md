# 02 · Sesiones, zonas horarias y tiempo de las velas

Las killzones y el sesgo de apertura dependen de **a qué hora** pasa algo, y el look-ahead casi siempre entra por un error de tiempo. Este documento fija cómo se mide el tiempo en Mantis.

> Las fechas de cambio de horario son reglas oficiales. Los horarios de sesiones y killzones son **valores de referencia** y van a la configuración, no al código.

---

## 1. El horario del mercado Forex

Forex no tiene una bolsa central: es una red de bancos y brókers en distintas ciudades. Opera 24 horas, 5 días a la semana.

- **Apertura semanal:** domingo a las **17:00 hora de Nueva York**.
- **Cierre semanal:** viernes a las **17:00 hora de Nueva York**.
- **Cambio de día de trading (rollover):** todos los días a las **17:00 de Nueva York**. Ahí se cobra o se paga el swap, y durante unos minutos el spread suele ampliarse mucho por la baja liquidez.

Es decir, el "día" de Forex **no** empieza a medianoche: va de 17:00 a 17:00 en Nueva York.

---

## 2. Sesiones

La liquidez se mueve con el horario laboral de los centros financieros. Las horas son aproximadas y van en hora local de cada ciudad.

| Sesión | Horario aproximado (local) | Características |
| --- | --- | --- |
| Asia (Tokio) | ~09:00–18:00 Tokio | Rango estrecho en pares europeos. Suele formar los máximos y mínimos que Londres luego "barre" |
| Londres | ~08:00–17:00 Londres | La de mayor volumen. Suele marcar la dirección del día |
| Nueva York | ~08:00–17:00 Nueva York | Alta volatilidad, sobre todo en el solapamiento con Londres y con los datos de EE. UU. (8:30 NY) |

El **solapamiento Londres–Nueva York** (aprox. 08:00–12:00 NY) concentra la mayor liquidez del día en EUR/USD y GBP/USD.

### Killzones (ICT)

Una *killzone* es una ventana dentro de una sesión en la que, según ICT, aparecen los movimientos institucionales con más probabilidad. ICT las define **en hora de Nueva York**. Las versiones que circulan varían en ±30–60 min. Una de las más citadas:

| Killzone | Hora NY (referencia) |
| --- | --- |
| Asia | 20:00–00:00 |
| Londres | 02:00–05:00 |
| Nueva York | 07:00–10:00 |
| Cierre de Londres | 10:00–12:00 |

**Para el código:** las killzones se configuran en `config/default.yaml` como horas **locales de Nueva York** (`America/New_York`), no en UTC. Así siguen el cambio de horario de EE. UU. sin tocar la configuración. Las horas exactas se fijan en la fase 0 al formalizar la regla.

---

## 3. Horario de verano (DST): el origen de casi todos los bugs

EE. UU. y Europa cambian la hora en **fechas distintas**, y Colombia no la cambia nunca.

| Región | Empieza el horario de verano | Termina | Desfase invierno → verano |
| --- | --- | --- | --- |
| EE. UU. (Nueva York) | 2.º domingo de marzo | 1.er domingo de noviembre | UTC−5 → UTC−4 |
| Europa (Londres) | Último domingo de marzo | Último domingo de octubre | UTC+0 → UTC+1 |
| Colombia (Bogotá) | — | — | Siempre UTC−5 |

En 2026: EE. UU. cambió el 8 de marzo y el 1 de noviembre; Europa, el 29 de marzo y el 25 de octubre.

Por eso hay **unas 3 semanas en marzo y 1 semana entre octubre y noviembre** en las que Londres y Nueva York están a **4 horas** de distancia en lugar de 5. Una killzone guardada como "12:00 UTC" queda desplazada una hora durante esas semanas.

### El mismo instante visto desde cada zona

Tomemos la apertura de la killzone de NY (08:00 en Nueva York) en tres fechas de 2026. "Servidor" supone un bróker en GMT+2/+3 alineado con EE. UU. (sección 4).

| Fecha | Nueva York | UTC | Londres | Servidor MT5 | Bogotá |
| --- | --- | --- | --- | --- | --- |
| 15 ene (invierno) | 08:00 (UTC−5) | 13:00 | 13:00 | 15:00 | 08:00 |
| 15 mar (brecha) | 08:00 (UTC−4) | 12:00 | 12:00 | 15:00 | 07:00 |
| 15 jul (verano) | 08:00 (UTC−4) | 12:00 | 13:00 | 15:00 | 07:00 |

De esta tabla salen tres conclusiones:

1. En UTC, la killzone **se mueve** entre 12:00 y 13:00.
2. En hora del servidor **no se mueve** (15:00), pero solo con brókers alineados con EE. UU.
3. Desde Bogotá la hora local también cambia: 08:00 en invierno y 07:00 en verano.

---

## 4. La hora del servidor MT5

Cada bróker elige la zona horaria de su servidor, y MT5 muestra las velas en esa hora. La configuración más común en Forex:

- **GMT+2 en invierno y GMT+3 en verano, cambiando en las fechas de EE. UU.**

Con esa elección, las **00:00 del servidor coinciden siempre con las 17:00 de Nueva York**. El día de trading coincide con el día del calendario del servidor y la semana tiene exactamente **5 velas D1**, de lunes a viernes.

Si el bróker usa otra zona (por ejemplo GMT+0), aparece una **vela de domingo** de pocas horas y las D1 dejan de coincidir con el día de trading. Eso distorsiona el sesgo macro en D1/W1.

### Trampa específica de la API de Python

`copy_rates_*` y `copy_ticks_*` devuelven el campo `time` como segundos Unix, lo que **parece** UTC. **No lo es:** es la hora del servidor codificada como si fuera UTC. Si se convierte directamente con `pd.to_datetime(time, unit="s", utc=True)`, todo queda desplazado 2 o 3 horas, y además ese desplazamiento cambia con el DST.

### Cómo convertir correctamente

Si el bróker sigue la convención GMT+2/+3 alineada con EE. UU., se cumple siempre que:

```
hora_servidor = hora_Nueva_York + 7 h
```

Entonces la conversión es:

1. Interpretar `time` como un reloj de pared "naive" del servidor.
2. Restar 7 horas para obtener la hora de pared de Nueva York.
3. Localizar en `America/New_York` y convertir a UTC.

Los cambios de hora de NY ocurren el domingo a las 02:00 NY (09:00 del servidor), con el mercado **cerrado**. Por eso no hay horas ambiguas ni inexistentes en los datos.

**Para el código (propuesta):**

- La regla de conversión del servidor va en la configuración, por bróker. No se supone.
- Al arrancar en vivo se **verifica**: la hora del último tick (`symbol_info_tick().time`, en hora del servidor) se compara con la hora UTC del sistema. Si el desfase observado no coincide con la regla configurada, el bot no arranca.
- Para el histórico, un test valida la regla con los datos: en un bróker alineado con NY, la primera vela de cada semana debe caer en lunes 00:00 del servidor y no debe haber velas de sábado ni de domingo.
- Los brókers a veces cambian su política horaria. La validación corre sobre **todo** el histórico, no sobre una muestra.

---

## 5. Tres "aperturas" distintas

El filtro de sesgo de apertura compara el precio con una apertura de referencia. Hay que distinguir tres:

| Apertura | Momento | En servidor GMT+2/+3 alineado con NY |
| --- | --- | --- |
| **Diaria** (del día de trading) | 17:00 NY del día anterior | 00:00 del servidor = open de la vela D1 |
| **Midnight NY** (ICT) | 00:00 NY | 07:00 del servidor |
| **Semanal** | Domingo 17:00 NY | Lunes 00:00 del servidor = open de la vela W1 |

La apertura **midnight NY** no coincide con ninguna vela D1 del bróker. Hay que calcularla desde velas intradía: es el open de la primera vela cuyo inicio sea ≥ 00:00 NY.

---

## 6. Tiempo de las velas y look-ahead

### El timestamp de una vela es su apertura

En MT5 (y por defecto en pandas), una vela M5 con `time = 10:00` cubre `[10:00, 10:05)` y **cierra a las 10:05**. Su `close`, su `high` y su `low` no se conocen hasta las 10:05.

> Regla: una vela solo se usa cuando `apertura + duración ≤ ahora`.

### La última vela devuelta está abierta

`copy_rates_from_pos(symbol, tf, 0, n)` incluye en la posición 0 la vela **en formación**. Si se procesa, la señal se calcula con un `close` que todavía va a cambiar. En vivo se descarta siempre la última vela, salvo que se verifique que ya cerró.

### El resample es una fuente silenciosa de look-ahead

Al convertir M5 a H1 con `df.resample("1h")`, pandas etiqueta la barra con su **inicio**: la H1 "10:00" contiene datos hasta las 10:59:59. Si en el backtest esa H1 se une a las velas M5 por la etiqueta, la M5 de las 10:05 "ve" el cierre de las 11:00.

**Para el código:** toda serie agregada se indexa por su **hora de cierre** antes de unirla con otra temporalidad, y un test lo verifica.

### Cuándo se conoce cada nivel

| Nivel | Disponible desde |
| --- | --- |
| Apertura diaria / semanal / midnight NY | El cierre de la primera vela de ese período |
| Máximo/mínimo **del día en curso** | Solo el acumulado hasta la última vela cerrada |
| Máximo/mínimo/cierre del **día anterior** | El cierre del día (17:00 NY) |
| Sesgo D1/W1 | El cierre de la vela D1/W1 que lo define |

Ejemplo de bug típico: calcular el sesgo diario con el `close` de la D1 de **hoy** y usarlo en las velas M5 de hoy. En vivo ese valor no existe hasta las 17:00 NY.

---

## 7. Convenciones de Mantis

1. **Internamente, todo en UTC y `tz-aware`.** Nunca se usan datetimes "naive". Ruff (`DTZ`) lo marca como error.
2. **La hora del servidor solo existe en la capa `data/`**, que la convierte a UTC al leer. Ningún otro módulo conoce la hora del servidor.
3. **Las reglas de mercado se expresan en hora de Nueva York** (killzones, aperturas, día de trading) y se convierten a UTC al evaluarlas, con `zoneinfo`.
4. **Bogotá solo para mostrar:** Telegram, reportes y logs pensados para lectura humana.
5. **Windows no trae la base de datos de zonas horarias IANA.** `zoneinfo.ZoneInfo("America/New_York")` falla sin el paquete `tzdata`, que va como dependencia explícita.

---

## 8. Decisiones abiertas

| # | Decisión | Propuesta | Depende de |
| --- | --- | --- | --- |
| 1 | Regla horaria del servidor | Configurable por bróker, validada al arrancar y sobre el histórico | Elegir bróker |
| 2 | Horas exactas de las killzones | En config, en hora NY; se fijan en la fase 0 | Formalizar la regla |
| 3 | Límite del día de trading | 17:00 NY. Construir D1/W1 desde velas intradía en lugar de usar las D1 del bróker, para no depender de su zona horaria | — |
| 4 | Cuándo una vela pertenece a una killzone | Si el intervalo completo `[apertura, cierre)` está dentro de la ventana. La decisión se toma al cierre | — |
