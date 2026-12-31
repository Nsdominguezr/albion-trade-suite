# albion-trade-suite

**Español** | [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-c9a66b.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](#requisitos-previos)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](#arquitectura-del-sistema)
[![SQLite](https://img.shields.io/badge/Cache-SQLite-003B57.svg)](#arquitectura-del-sistema)

Dashboard web **100% local, responsive y sin dependencias en la nube** para analizar precios de mercado, oportunidades de arbitraje entre ciudades, rentabilidad de crafteo/refinado, cría y ensillado de monturas, cotización del oro y *builds* PvP en **Albion Online**.

> [!IMPORTANT]
> **Aviso Legal / Disclaimer:** Este es un proyecto comunitario **no oficial**. **No está afiliado, respaldado ni asociado con Sandbox Interactive GmbH.** *Albion Online*, sus marcas, nombres de objetos, datos internos e íconos pertenecen a Sandbox Interactive GmbH.
> Esta aplicación **únicamente consulta APIs web públicas de solo lectura** (no lee memoria del cliente, no modifica archivos del juego, no inyecta código ni automatiza acciones dentro del juego).

---

## Tabla de Contenidos

1. [¿Qué hace exactamente esta aplicación?](#qué-hace-exactamente-esta-aplicación)
2. [Guía rápida para principiantes (Paso a paso)](#guía-rápida-para-principiantes-paso-a-paso)
3. [Arquitectura del sistema](#arquitectura-del-sistema)
4. [Estructura del proyecto](#estructura-del-proyecto)
5. [Decisiones técnicas y resiliencia](#decisiones-técnicas-y-resiliencia)
6. [Referencia de endpoints locales (API)](#referencia-de-endpoints-locales-api)
7. [Pruebas automatizadas](#pruebas-automatizadas)
8. [Solución de problemas frecuentes](#solución-de-problemas-frecuentes)
9. [Roadmap y evolución a App de escritorio](#roadmap-y-evolución-a-app-de-escritorio)

---

## ¿Qué hace exactamente esta aplicación?

| Módulo | Qué resuelve | Cómo funciona |
| :--- | :--- | :--- |
| **1. Buscador Bilingüe & 8 Mercados** | Consultar el precio de cualquier ítem (equipo, recursos, **comidas, pociones y artefactos**) sin memorizar IDs internos (`T6_2H_AXE_AVALON@2`). | Buscas por nombre natural en **Español (`ES-ES`)** o **Inglés (`EN-US`)** con historial de **búsquedas recientes**, y eliges **Tier (`T4`–`T8`)**, **Encantamiento (`.0`–`.4`)** y **Calidad (`Q1`–`Q5`)** con botones táctiles. Muestra `Sell Min`, `Sell Max`, `Buy Max`, *Spread %*, mejor venta comparando **Black Market**, matriz `Q1–Q5` e historial. |
| **2. Escáner de Arbitraje & Mapa v2** | Detectar rutas rentables reales (**Ciudad Real → Black Market Venta ya / Publicar orden**, **→ Caerleon** o **entre Ciudades Reales**, con soporte opcional de **Brecilien**). | Calcula ganancia neta unitaria (`+X s/u`) descontando impuestos (`4%` Premium / `8%` sin Premium y `0%` *setup fee* en `bm_instant`; `6.5%` / `10.5%` con `2.5%` *setup fee* en `bm_order` y ciudades reales), **Profit a Media 7d** y margen de aguante (`Aguanta ~X%` / *breakeven*). Empareja **estrictamente misma calidad (`Q1–Q4`, incluye Excelente)**, agrupa calidades por ítem, equilibra **Tiers (`T4–T8`)**, **encantamientos (`.0–.3`)** y muestreo **A–Z** junto con selección diversificada multi-categoría (`320` rutas pre-historial), acota lotes prudentes sin profundidad de libro en AODP REST (máx. **5 uds** en venta instantánea y **20 uds** en órdenes publicadas, ≤25% vol/día), incluye **Escaneo profundo** (`2,600` ítems), **Snapshot completo**, orden por **ganancia de lote**, toggle **Incluir Brecilien**, detección de **precios trampa (`>1.9x` media 7d)** y frescura/confianza. |
| **3. Crafteo, Refinado & Monturas** | Saber en tiempo real si ganas silver fabricando equipo, consumibles, refinando o criando monturas. | Extrae **miles de recetas oficiales** de `ao-bin-dumps` en SQLite con recálculo **automático en vivo** al editar valores. **Crafteo/Refinado:** aplica `RRR %`, tarifa de puesto, `Silver / Focus` y retorno de diarios (*journals*). **Monturas:** compara el ciclo completo (**Cría + Ensillar montura** en pastizal/perrera + comida + devolución de cría con/sin foco) contra **Solo ensillar** comprando el animal adulto, mostrando beneficio por día de isla. |
| **4. Pulso del Oro & Watchlist** | Seguir el tipo de cambio Silver ↔ Gold y vigilar precios objetivos. | Consulta el histórico del oro, lo respalda en SQLite local y evalúa alertas creadas por ti. |
| **5. Builds PvP por tamaño de grupo** | Ver qué *builds* están ganando peleas según el contenido. | Clasifica eventos de **Gameinfo** en **Solo (`1`)**, **Grupo Chiquito (`2–7`)**, **Grupo Medio (`8–20`)** y **ZvZ (`20+`)**. Si la API oficial está caída, usa la caché local o muestra un aviso claro sin afectar el resto de la app. |

---

## Guía rápida para principiantes (Paso a paso)

No necesitas conocimientos avanzados de programación ni bases de datos externas. Todo corre en tu propio computador.

### Requisitos previos

* **Python 3.11 o superior** instalado ([descargar Python](https://www.python.org/downloads/)).
  * *En Windows:* durante la instalación marca la casilla **"Add python.exe to PATH"**.
* **Git** instalado ([descargar Git](https://git-scm.com/downloads)) o descargar el ZIP del repositorio.
* Conexión a internet para consultar las APIs públicas de precios e íconos.

### Paso 1: Descargar el proyecto

Abre una terminal (en Windows: **PowerShell** o **CMD**; en Linux/macOS: **Terminal**) y ejecuta:

```bash
git clone https://github.com/Nsdominguezr/albion-trade-suite.git
cd albion-trade-suite
```

### Paso 2: Crear el entorno aislado e instalar dependencias

Esto evita ensuciar tu sistema con paquetes globales:

#### En Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### En Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(Si PowerShell bloquea scripts, usa CMD normal y ejecuta `.venv\Scripts\activate.bat`)*.

### Paso 3: Iniciar la aplicación (modo fácil en 1 clic o manual)

* **Opción rápida (crea el entorno, instala dependencias y habilita Wi-Fi automáticamente):**
  * **Linux / macOS:** `./start.sh`
  * **Windows:** doble clic en `start.bat`
* **Opción manual (con `.venv` activado):**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000
  ```
* **Instalar en tu menú/bóveda de aplicaciones (sin abrir terminal después):**
  * **Linux (Arch / CachyOS Niri / Ubuntu / Fedora):** `./install_app.sh` *(crea el lanzador en `~/.local/share/applications/` con su ícono)*
  * **Windows:** clic derecho → Ejecutar con PowerShell en `install_app.ps1` *(crea acceso directo sin consola en Menú Inicio y Escritorio)*
* **Modo App de Escritorio manual:**
  ```bash
  pip install -r requirements-desktop.txt
  python desktop.py
  ```

### Paso 4: Abrir en PC, Celular (Wi-Fi) o instalar como App (PWA)

1. En tu PC entra a: **`http://127.0.0.1:8000`** *(o usa `python desktop.py` para abrirla como ventana propia)*.
2. **En tu celular por Wi-Fi:** pulsa el botón **`Móvil (Wi-Fi)`** arriba a la derecha, escanea el **código QR** con tu teléfono (conectado al mismo Wi-Fi) y úsalo desde el móvil.
3. **Instalar como App (PWA):** en Chrome, Brave o Edge (PC o Android), pulsa **"Instalar Albion Trade Suite"** para tener ícono y ventana independiente.

### ¿Y si no tienes PC? (100% en Android vía Termux)

Puedes correr todo el proyecto directamente dentro de tu teléfono Android sin necesidad de PC:

1. Instala **[Termux](https://f-droid.org/packages/com.termux/)** *(recomendado desde F-Droid o GitHub oficial, no la versión antigua de Play Store)*.
2. Dentro de Termux ejecuta:
   ```bash
   pkg update && pkg upgrade -y
   pkg install -y python git
   git clone https://github.com/Nsdominguezr/albion-trade-suite.git
   cd albion-trade-suite
   ./start.sh
   ```
3. Abre Chrome o Brave en tu Android, entra a **`http://127.0.0.1:8000`** y pulsa **"Añadir a pantalla de inicio / Instalar app"**.

---

## Arquitectura del sistema

La aplicación sigue una arquitectura monolítica modular **Local-First** (Backend BFF en Python + SPA estática + SQLite embebido):

```mermaid
flowchart LR
    subgraph CLIENT["Cliente Local / LAN"]
        DESK["Desktop Launcher<br/>(desktop.py · PyWebView/App)"] --> UI
        UI["Frontend SPA<br/>(index.html + app.js)<br/>PWA / QR Wi-Fi"] <--> SW["Service Worker (sw.js)<br/>Shell Network-First · Icons Cache-First"]
    end

    UI -->|HTTP REST JSON| API["FastAPI Server<br/>(app/main.py · lifespan)"]
    API --> SVC["Servicios de Dominio<br/>(app/services.py)<br/>Arbitraje BM · Crafteo · Monturas · Builds"]
    SVC <--> DB[("SQLite Local<br/>data/albion_local.db<br/>Catálogo + Recetas + Cachés + Watchlist")]
    SVC --> CLI["Clientes HTTP Async<br/>(app/clients.py · gzip · Semaphore 4)"]
    CLI <-->|Cache Read-Through + Stale Fallback| DB

    CLI -->|Precios, Historial, Oro + Retry 429| AODP["Albion Online Data Project<br/>west / europe / east"]
    CLI -->|Catálogo ES/EN + Recetas Oficiales| DUMP["ao-data/ao-bin-dumps<br/>formatted/items.json + items.json"]
    CLI -->|Eventos PvP · Timeout 5s + Cache Fallback| GI["Albion Gameinfo API<br/>(Oficial)"]
    SW -->|Sprites PNG cacheados| RND["render.albiononline.com"]
```

### Flujo de una consulta de objeto

1. El usuario escribe el nombre en español o inglés en la barra superior (`GET /api/search?q=Rompereinos`).
2. `app/db.py` consulta el índice `items_catalog` en SQLite y agrupa todas las variantes bajo su `family_key` (`2H_AXE_AVALON`), devolviendo los Tiers y Encantamientos disponibles.
3. Al elegir Tier, Encantamiento o Calidad (`GET /api/item/2H_AXE_AVALON?tier=6&enchant=2&quality=2`), `app/services.py` verifica la caché `price_cache` (TTL `90s`).
4. Si la caché expiró, `app/clients.py` consulta en un solo lote a AODP solicitando las 8 ubicaciones y las 5 calidades (`Q1..Q5`) con cabecera `Accept-Encoding: gzip, deflate, br`.
5. El backend limpia valores nulos (`0` o fechas `0001-01-01`), calcula *Spreads*, mejores ciudades de compra/venta y matriz de calidades, y responde al navegador.

---

## Estructura del proyecto

```text
albion-trade-suite/
├── app/
│   ├── __init__.py       # Inicialización del paquete Python
│   ├── db.py             # Esquema SQLite, gestión de conexiones, búsqueda bilingüe y cachés
│   ├── clients.py        # Clientes HTTP asíncronos (AODP, ao-bin-dumps, Gameinfo) con Semaphore(4)
│   ├── services.py       # Reglas de negocio: impuestos, arbitraje BM, crafteo, monturas y builds PvP
│   └── main.py           # Punto de entrada FastAPI, ciclo lifespan, LAN QR y definición de rutas REST
├── static/
│   ├── index.html        # Interfaz web responsive (Glassmorphism + Neuromorfismo sobrio)
│   ├── app.js            # Lógica reactiva del cliente, gráficas Canvas y mapa SVG interactivo
│   ├── manifest.json     # Manifiesto PWA para instalar como app en PC y móvil
│   ├── sw.js             # Service Worker (Network-First para shell / Cache-First para sprites)
│   └── icon.svg          # Ícono vectorial de la aplicación
├── tests/
│   ├── __init__.py
│   └── test_suite.py     # Pruebas unitarias y de integración (TestClient + SQLite aislado)
├── data/                 # (Generado en ejecución, ignorado en Git) albion_local.db y metadatos
├── desktop.py            # Lanzador de ventana nativa de escritorio (PyWebView / Chromium --app)
├── install_app.sh        # Instalador de lanzador de escritorio en Linux (CachyOS/Niri/etc.)
├── install_app.ps1       # Instalador de acceso directo sin consola en Windows
├── start.sh              # Script de inicio en 1 clic (Linux / macOS / Termux Android)
├── start.bat             # Script de inicio en 1 clic (Windows)
├── .gitignore            # Excluye .venv/, data/, *.db, __pycache__/ y cachés locales
├── LICENSE               # Licencia MIT del código fuente
├── requirements.txt      # Dependencias base (FastAPI, Uvicorn, HTTPX, QRCode, Pytest)
├── requirements-desktop.txt # Dependencias opcionales para ventana nativa / compilación
├── README.md             # Documentación en español
└── README.en.md          # Documentación en inglés
```

---

## Decisiones técnicas y resiliencia

1. **Agrupación por familias (`family_key`) en lugar de IDs planos:**
   La expresión regular `^T([1-8])_(.+?)(?:_LEVEL([1-4]))?(?:@([1-4]))?$` en `app/clients.py` normaliza tanto equipo (`T6_2H_AXE_AVALON@2`) como recursos refinados encantados (`T5_METALBAR_LEVEL1@1`) bajo una misma familia para que el usuario jamás tenga que teclear tiers ni `@`.
2. **Respeto estricto a los límites de AODP (`100 req/min`, `300 req/5min`):**
   * Todas las peticiones incluyen `Accept-Encoding: gzip, deflate, br` (requisito de AODP para evitar el estrangulamiento de 1 petición cada 5 minutos).
   * Los ítems se agrupan en lotes separados por coma con concurrencia acotada (`asyncio.Semaphore(4)`), reintento automático ante HTTP `429` y respaldo *stale* si falla la red.
   * Las respuestas se cachean en SQLite (`90s` inspector, `120s`–`300s` escaneo de arbitraje, `300s` oro, `900s`–`3600s` historial).
3. **Degradación elegante ante fallos de Gameinfo:**
   La API pública de killboards (`gameinfo.albiononline.com`) suele sufrir latencia o errores `502`/`504`. Por diseño, las llamadas usan *timeout* corto de `5.0s` y capturan cualquier error en `GameinfoUnavailableError`:
   * Si existe caché previa en `pvp_builds_cache`, devuelve `status: "stale_cache"` con un aviso visible.
   * Si nunca se ha podido consultar antes, devuelve `status: "unavailable"` con mensaje explícito y **nunca bloquea** los módulos de mercado, arbitraje o crafteo.
4. **Cero *assets* propietarios en el repositorio:**
   Ni el dump de `ao-bin-dumps` ni los *sprites* de objetos se almacenan en Git; se descargan o referencian dinámicamente en ejecución.

---

## Referencia de endpoints locales (API)

Una vez levantado el servidor, FastAPI expone documentación interactiva Swagger en **`http://127.0.0.1:8000/docs`**.

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Estado del servidor, región por defecto (`west`) y cantidad de ítems indexados. |
| `GET` | `/api/network-info` | Detecta la IP LAN local y genera el código QR SVG para abrir la app desde el celular por Wi-Fi. |
| `POST` | `/api/catalog/sync` | Fuerza la descarga y reindexado bilingüe desde `ao-bin-dumps`. |
| `GET` | `/api/search?q={texto}&limit=20` | Busca familias de objetos en `ES-ES` y `EN-US`. |
| `GET` | `/api/item/{family_key}` | Parámetros `tier`, `enchant`, `quality` (`1..5`), `server` (`west`/`europe`/`east`). |
| `GET` | `/api/arbitrage` | Parámetros `server`, `premium`, `tier`, `max_age` (`720` = 12h por defecto en UI), `strategy` (`bm_instant`/`bm_order`/`caerleon_sell`/`royal_to_royal`/`all`), `category`, `buy_mode` (`direct`/`buy_order`), `budget`, `min_vol`, `reliable_only`, `deep_scan` e `include_brecilien`. |
| `POST` / `GET` | `/api/arbitrage/snapshot` · `/snapshot/status` | Lanza en segundo plano el **Snapshot completo** (`5,601` ítems T4–T8) hacia caché SQLite (`15 min`) y reporta progreso. |
| `GET` / `POST` | `/api/crafting/recipes` · `/search` · `/variants/{family_key}` · `/calculate` | Lista destacadas, busca entre miles de recetas oficiales (`items.json`), consulta variantes y calcula margen en vivo (`rrr_pct`, `station_fee_per_100`, diarios). |
| `GET` / `POST` | `/api/mounts/recipes` · `/search` · `/calculate` | Lista atajos, busca cualquier montura crafteable y calcula rentabilidad (`flow`: `full` o `saddler`, `use_focus`, `qty`). |
| `GET` | `/api/gold?server=west&count=48` | Histórico del oro con respaldo en SQLite. |
| `GET` / `POST` / `DELETE` | `/api/watchlist` · `/{id}` | Gestión y evaluación de alertas locales. |
| `GET` | `/api/builds?server=west&content_type=solo` | Builds PvP (`solo`, `small`, `medium`, `zvz`) con manejo de indisponibilidad. |

---

## Pruebas automatizadas

Las pruebas usan un directorio temporal aislado (`ALBION_DATA_DIR`) y *mocks* de red para ejecutarse de forma determinista y sin consumir cuota de las APIs externas (`14 passed`):

```bash
# Con el entorno virtual activado:
pytest -v
```

Cubren parseo de `UniqueName`, búsqueda bilingüe `ES-ES` + `EN-US`, tasas de impuestos (incluyendo exención de *setup fee* en `bm_instant` y `2.5%` en `bm_order`), caché SQLite masiva, **Snapshot completo** en segundo plano, muestreo equilibrado `.0–.3` / `A–Z`, diversificación multi-categoría y toggle `include_brecilien`, extracción dinámica y cálculo de recetas de crafteo y monturas, **Arbitraje v2**, CRUD de watchlist, rutas HTTP de FastAPI y el comportamiento ante caída de Gameinfo.

---

## Solución de problemas frecuentes

* **La búsqueda devuelve pocos objetos al arrancar:** Si en el primer arranque no tenías internet o GitHub estuvo lento, la app cargó un catálogo mínimo de respaldo. Pulsa el botón **`Catálogo`** en la parte superior derecha (o llama a `POST /api/catalog/sync`) para descargar los miles de objetos y recetas completos.
* **Un ítem aparece sin precio o Arbitraje devuelve `0 rutas`:** Recuerda que AODP funciona por *crowdsourcing* (jugadores con `albiondata-client` mirando ese mercado) y en horarios valle el Black Market puede superar las 3h–12h sin escaneos recientes. Usa el filtro de antigüedad (`12h` / `24h`), activa **`Escaneo profundo`** o pulsa **`Ampliar a 24h + Escaneo profundo`**.
* **Puerto `8000` ocupado:** Inicia el servidor en otro puerto con `uvicorn app.main:app --port 8080`.
* **Resetear la caché local:** Detén el servidor y borra la carpeta `data/`; al volver a iniciar se reconstruirá limpia.

---

## Roadmap y evolución a App de escritorio

Actualmente el proyecto corre como aplicación web local servida por FastAPI, pero su arquitectura desacoplada permite empaquetarlo como **aplicación instalable** para distribuir en *GitHub Releases* sin reescribir la lógica:

- [x] **Modo PWA (Instalable en PC y Móvil):** `static/manifest.json` y `static/sw.js` listos para instalar desde el navegador.
- [x] **Lanzador nativo de escritorio (`desktop.py`):** Ventana propia con **PyWebView** y soporte opcional de **PyInstaller** (`requirements-desktop.txt`).
- [x] **Scripts de arranque en 1 clic + QR Wi-Fi:** `start.bat` (Windows), `start.sh` (Linux/macOS/Termux) y modal **`Móvil (Wi-Fi)`**.
- [ ] **GitHub Actions Releases:** Compilación automática de `.exe` (Windows) y binario Linux al crear un tag.
