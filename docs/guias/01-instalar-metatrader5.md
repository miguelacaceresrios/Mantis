# Guía 01 · Instalar MetaTrader 5 y conectarlo con Mantis

Al terminar esta guía tendrás MT5 con una cuenta **demo**, configurado para que Python lo pueda leer, y sabrás si tu bróker cumple lo que Mantis necesita.

> Solo Windows. El paquete `MetaTrader5` de Python no funciona en macOS ni en Linux.

---

## 1. Descargar MT5

Hay dos caminos:

| Opción | Ventaja | Desventaja |
| --- | --- | --- |
| **Desde la web de tu bróker** (recomendado) | Ya trae configurados los servidores del bróker | Hay que haber elegido bróker |
| Desde la web oficial de MetaQuotes (`metatrader5.com`) | No depende del bróker | Hay que buscar el servidor del bróker a mano |

Descarga **solo** desde la web oficial del bróker o de MetaQuotes. Hay instaladores falsos con malware que circulan en anuncios y grupos.

## 2. Instalar

1. Ejecuta el instalador y acepta la ruta por defecto (algo como `C:\Program Files\<Bróker> MetaTrader 5\`).
2. Si piensas instalar varios terminales (varios brókers), cada uno va en su propia carpeta. Anota la ruta del `terminal64.exe`: va en `MANTIS_MT5_PATH` del `.env`.

## 3. Abrir una cuenta demo

Normalmente, al abrir MT5 por primera vez aparece el asistente "Abrir una cuenta". Si no:

1. Menú **Archivo → Abrir una cuenta**.
2. Busca el nombre de tu bróker y elige su servidor **Demo** (suele llamarse `<Bróker>-Demo`).
3. Elige **"Abrir una cuenta demo para operar con dinero virtual"**.
4. Datos sugeridos:
   - **Tipo de cuenta:** la misma que usarías en real (Standard o ECN/RAW). Si no, los costos de la demo no se parecen a los reales.
   - **Moneda:** USD.
   - **Depósito:** un monto parecido al que usarías en real. Una demo de 100 000 USD con un plan real de 500 USD da una idea equivocada del tamaño de lote.
   - **Apalancamiento:** el que te ofrecería el bróker en real.
5. **Guarda** el login, la contraseña y el nombre del servidor. Algunos brókers crean la demo desde su web en lugar de desde MT5; da igual, luego inicias sesión con **Archivo → Iniciar sesión en la cuenta de trading**.

Confirma que estás conectado: abajo a la derecha debe verse la velocidad de conexión (por ejemplo `25 / 3 kb`) y no "Sin conexión".

## 4. Configurar MT5 para Mantis

### Trading algorítmico

1. **Herramientas → Opciones → Asesores Expertos**.
2. Marca **"Permitir trading algorítmico"**.
3. En la barra superior, el botón **Algo Trading** debe estar en verde.

Sin esto, Python puede leer datos pero **no** puede enviar órdenes. Por ahora solo vamos a leer, pero conviene dejarlo listo.

### Histórico disponible

1. **Herramientas → Opciones → Gráficos**.
2. **Máx. barras en el gráfico:** `Unlimited` (ilimitado).

Python solo puede descargar las barras que el terminal tiene cargadas, hasta este límite. Si se deja bajo, el histórico llega recortado sin avisar.

### Símbolos visibles

1. Abre **Ver → Observación del mercado** (`Ctrl+M`).
2. Clic derecho → **Mostrar todo**.
3. Busca **EURUSD** y **GBPUSD** y fíjate en el **nombre exacto**. Algunos brókers agregan sufijos (`EURUSD.m`, `EURUSDz`), y ese nombre es el que irá en la config.

## 5. Conectar Python

Desde la carpeta del proyecto (`Mantis`), con MT5 **abierto** y la demo conectada:

```powershell
# Una sola vez: instala el paquete MetaTrader5 en el entorno del proyecto
.venv\Scripts\python -m pip install -e ".[mt5]"

# Diagnóstico: solo lee, no envía órdenes ni pide contraseñas
.venv\Scripts\python scripts\check_mt5.py
```

Si tu bróker usa sufijos, pasa los nombres exactos:

```powershell
.venv\Scripts\python scripts\check_mt5.py EURUSD.m GBPUSD.m
```

> Ejecútalo con el **mercado abierto** (de domingo 17:00 a viernes 17:00, hora de Nueva York; en Bogotá, de domingo 16:00 o 17:00, según la época del año, a viernes a la misma hora). Si no, no se puede medir la hora del servidor.

## 6. Cómo leer el resultado

| Sección | Qué revisar | Si falla |
| --- | --- | --- |
| **Terminal** | `Conectado al bróker: True` | Revisa usuario, contraseña y servidor en MT5 |
| | `Trading algorítmico: True` | Activa el botón Algo Trading (sección 4) |
| | `Máx. barras/gráfico` muy alto | Ajusta el límite (sección 4) y reinicia MT5 |
| **Cuenta** | `Tipo: DEMO` | Si dice REAL, detente: cambia a la cuenta demo |
| **Símbolo** | Que exista y muestre sus datos | El script sugiere nombres parecidos; usa el exacto |
| **Hora del servidor** | `OK: coincide con config/default.yaml` | Si no coincide, **me pasas la salida** y ajustamos la regla |

Los datos del símbolo (`digits`, `point`, `trade_tick_value`, `volume_step`…) son los que se explican en [conceptos/01](../conceptos/01-fundamentos-forex.md#resumen-datos-de-symbol_info-que-usará-mantis).

**Mándame la salida completa del script** (no contiene contraseñas). Con ella se cierran las decisiones de hora del servidor y nombres de símbolos.

## 7. Errores comunes

| Mensaje | Causa probable |
| --- | --- |
| `IPC initialize failed, MetaTrader 5 x64 not found` | MT5 no está instalado o no está abierto |
| `IPC timeout` | MT5 se está abriendo o está bloqueado por un diálogo; espera y repite |
| `Authorization failed` | Credenciales o servidor incorrectos |
| `No se puede estimar: el último tick tiene…` | Mercado cerrado (fin de semana o festivo) |
| Hay varios MT5 instalados y se conecta al equivocado | Define `MANTIS_MT5_PATH` con la ruta del `terminal64.exe` correcto |

## 8. Seguridad

- Usa **solo la cuenta demo** hasta cumplir los criterios del [README](../../README.md#criterios-para-pasar-a-real).
- Las credenciales van en `.env`, que nunca se sube a git. Nunca en el código ni en la config.
- MT5 tiene una "contraseña de inversor" de solo lectura. Para Mantis no sirve (no permite operar), pero es la que deberías compartir si alguna vez alguien necesita ver tu cuenta.
