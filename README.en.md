# albion-trade-suite

[Español](README.md) | **English**

[![License: MIT](https://img.shields.io/badge/License-MIT-c9a66b.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](#prerequisites)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](#system-architecture)
[![SQLite](https://img.shields.io/badge/Cache-SQLite-003B57.svg)](#system-architecture)

A **100% local, responsive, zero-cloud** web dashboard for **Albion Online** to track market prices, cross-city arbitrage, crafting/refining margins, mount breeding & saddling profits, gold rates, and PvP builds.

> [!IMPORTANT]
> **Legal Notice / Disclaimer:** This is an **unofficial** community project. **It is not affiliated with, endorsed by, or connected to Sandbox Interactive GmbH.** *Albion Online*, its trademarks, item names, internal game data, and icons belong to Sandbox Interactive GmbH.
> This tool **only queries public read-only web APIs** (it does not read game memory, modify game files, inject code, or automate in-game actions).

---

## Table of Contents

1. [What does this app do?](#what-does-this-app-do)
2. [Beginner-Friendly Quick Start (Step-by-Step)](#beginner-friendly-quick-start-step-by-step)
3. [System Architecture](#system-architecture)
4. [Project Structure](#project-structure)
5. [Technical Decisions & Resilience](#technical-decisions--resilience)
6. [Local API Reference](#local-api-reference)
7. [Automated Tests](#automated-tests)
8. [Troubleshooting](#troubleshooting)
9. [Roadmap (Desktop / Standalone App)](#roadmap-desktop--standalone-app)

---

## What does this app do?

| Module | What problem it solves | How it works |
| :--- | :--- | :--- |
| **1. Bilingual Search & 8-Market Inspector** | Look up any item (gear, resources, **food, potions, and artifacts**) without memorizing internal IDs (`T6_2H_AXE_AVALON@2`). | Search by natural name in **English (`EN-US`)** or **Spanish (`ES-ES`)** with one-click **recent searches**, and pick **Tier (`T4`–`T8`)**, **Enchantment (`.0`–`.4`)**, and **Quality (`Q1`–`Q5`)** using tactile buttons. Shows `Sell Min`, `Sell Max`, `Buy Max`, *Spread %*, best-sell comparison including **Black Market**, `Q1–Q5` matrix, and price history. |
| **2. Arbitrage Scanner & Map v2** | Find verifiable profitable routes (**Royal → Black Market Instant / Sell Order**, **Royal → Caerleon**, or **Royal → Royal**, with optional **Brecilien** origin). | Computes unit net profit (`+X s/u`) after real taxes (`4%` Premium / `8%` non-Premium with `0%` setup fee on `bm_instant`; `6.5%` / `10.5%` including `2.5%` setup fee on `bm_order` and royal markets), **7d-Average Profit**, and price-drop cushion (`Aguanta ~X%` / break-even). Strictly matches **same quality (`Q1–Q4`, including Excellent)**, groups profitable qualities per item, balances **Tiers (`T4–T8`)**, **enchantments (`.0–.3`)**, and **A–Z** sampling alongside diversified multi-category pre-history selection (`320` routes), caps prudent batch sizes without AODP REST order-book depth (max **5 units** on instant sell and **20 units** on posted orders, ≤25% 7d daily sales), supports **Deep Scan** (`2,600` items), **Full Snapshot**, **batch-profit** sorting, **Include Brecilien** toggle, **price traps (`>1.9x` 7d avg)** detection, and freshness/trust badges. |
| **3. Crafting, Refining & Mounts** | Check live profitability for crafting gear, consumables, refining, or raising mounts. | Extracts **thousands of official recipes** from `ao-bin-dumps` into SQLite with **live automatic recalculation** on any input edit. **Crafting/Refining:** applies `RRR %`, station nutrition fee, `Silver / Focus`, and journal returns. **Mounts:** compares full breeding cycle (**Breed + Saddle** in pasture/kennel + food + offspring return with/without focus) vs. **Saddle only** from a grown animal, showing profit per island day. |
| **4. Gold Pulse & Watchlist** | Track Silver ↔ Gold exchange trends and monitor target prices. | Queries gold history, stores snapshots in local SQLite, and evaluates user-defined price alerts. |
| **5. PvP Builds by Group Size** | Inspect winning PvP builds per content type. | Classifies **Gameinfo** kill events into **Solo (`1`)**, **Small Scale (`2–7`)**, **Medium Scale (`8–20`)**, and **ZvZ (`20+`)**. Falls back cleanly to SQLite cache or shows an explicit status banner if the official PvP API is down. |

---

## Beginner-Friendly Quick Start (Step-by-Step)

No advanced programming knowledge or external database setup required—everything runs locally on your machine.

### Prerequisites

* **Python 3.11 or higher** ([download Python](https://www.python.org/downloads/)).
  * *Windows tip:* check **"Add python.exe to PATH"** during installation.
* **Git** ([download Git](https://git-scm.com/downloads)) or download the repository ZIP.
* Internet connection to query public market APIs and official item icons.

### Step 1: Clone the repository

Open a terminal (**PowerShell** or **CMD** on Windows; **Terminal** on Linux/macOS):

```bash
git clone https://github.com/Nsdominguezr/albion-trade-suite.git
cd albion-trade-suite
```

### Step 2: Create a virtual environment and install dependencies

#### Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
*(If PowerShell blocks script execution, use CMD and run `.venv\Scripts\activate.bat`)*.

### Step 3: Start the app (1-click or manual)

* **Quick launch (auto-creates `.venv`, installs packages, and enables Wi-Fi access):**
  * **Linux / macOS:** `./start.sh`
  * **Windows:** double-click `start.bat`
* **Manual launch (with `.venv` active):**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000
  ```
* **Install in your OS App Launcher (no terminal needed afterwards):**
  * **Linux (Arch / CachyOS Niri / Ubuntu / Fedora):** `./install_app.sh` *(registers `~/.local/share/applications/albion-trade-suite.desktop`)*
  * **Windows:** right-click → Run with PowerShell on `install_app.ps1` *(adds Start Menu & Desktop shortcuts without a console window)*
* **Manual Desktop App mode:**
  ```bash
  pip install -r requirements-desktop.txt
  python desktop.py
  ```

### Step 4: Open on PC, Phone (Wi-Fi), or install as PWA

1. On your PC open: **`http://127.0.0.1:8000`** *(or use `python desktop.py` for a native window)*.
2. **On your phone over Wi-Fi:** click **`Móvil (Wi-Fi)`** in the top bar and scan the **QR code** with your phone on the same Wi-Fi network.
3. **Install as App (PWA):** in Chrome, Brave, or Edge (PC or Android), click **"Install Albion Trade Suite"** for a dedicated app icon and standalone window.

### Running 100% on Android (No PC required, via Termux)

1. Install **[Termux](https://f-droid.org/packages/com.termux/)** *(recommended from F-Droid or official GitHub releases)*.
2. Inside Termux run:
   ```bash
   pkg update && pkg upgrade -y
   pkg install -y python git
   git clone https://github.com/Nsdominguezr/albion-trade-suite.git
   cd albion-trade-suite
   ./start.sh
   ```
3. Open Chrome/Brave on Android, go to **`http://127.0.0.1:8000`**, and tap **"Install app / Add to Home screen"**.

---

## System Architecture

The application uses a **Local-First** modular monolith (Python FastAPI BFF + static SPA + embedded SQLite):

```mermaid
flowchart LR
    subgraph CLIENT["Local / LAN Client"]
        DESK["Desktop Launcher<br/>(desktop.py · PyWebView/App)"] --> UI
        UI["Frontend SPA<br/>(index.html + app.js)<br/>PWA / LAN QR"] <--> SW["Service Worker (sw.js)<br/>Shell Network-First · Icons Cache-First"]
    end

    UI -->|HTTP REST JSON| API["FastAPI Server<br/>(app/main.py · lifespan)"]
    API --> SVC["Domain Services<br/>(app/services.py)<br/>BM Arbitrage · Crafting · Mounts · Builds"]
    SVC <--> DB[("Local SQLite<br/>data/albion_local.db<br/>Catalog + Recipes + Caches + Watchlist")]
    SVC --> CLI["Async HTTP Clients<br/>(app/clients.py · gzip · Semaphore 4)"]
    CLI <-->|Cache Read-Through + Stale Fallback| DB

    CLI -->|Prices, History, Gold + 429 Retry| AODP["Albion Online Data Project<br/>west / europe / east"]
    CLI -->|ES/EN Catalog + Official Recipes| DUMP["ao-data/ao-bin-dumps<br/>formatted/items.json + items.json"]
    CLI -->|PvP Events · 5s Timeout + Cache Fallback| GI["Albion Gameinfo API<br/>(Official)"]
    SW -->|Cached PNG Sprites| RND["render.albiononline.com"]
```

---

## Project Structure

```text
albion-trade-suite/
├── app/
│   ├── __init__.py       # Package initialization
│   ├── db.py             # SQLite schema, connection manager, bilingual search & caches
│   ├── clients.py        # Async HTTP clients (AODP, ao-bin-dumps, Gameinfo) with Semaphore(4)
│   ├── services.py       # Business logic: taxes, BM arbitrage, crafting, mounts & PvP builds
│   └── main.py           # FastAPI entry point, lifespan startup, LAN QR & REST endpoints
├── static/
│   ├── index.html        # Responsive web UI (Sober Glassmorphism + Neumorphism)
│   ├── app.js            # Client logic, Canvas charts & interactive SVG map
│   ├── manifest.json     # PWA manifest for desktop & mobile installation
│   ├── sw.js             # Service Worker (Network-First shell / Cache-First sprites)
│   └── icon.svg          # App vector icon
├── tests/
│   ├── __init__.py
│   └── test_suite.py     # Unit & integration tests (TestClient + isolated SQLite)
├── data/                 # (Runtime generated, gitignored) albion_local.db & metadata
├── desktop.py            # Native desktop window launcher (PyWebView / Chromium --app)
├── install_app.sh        # Linux desktop launcher installer (CachyOS/Niri/etc.)
├── install_app.ps1       # Windows consoleless shortcut installer
├── start.sh              # One-click launch script (Linux / macOS / Android Termux)
├── start.bat             # One-click launch script (Windows)
├── .gitignore            # Excludes .venv/, data/, *.db, __pycache__/ & local caches
├── LICENSE               # MIT License for source code
├── requirements.txt      # Core dependencies (FastAPI, Uvicorn, HTTPX, QRCode, Pytest)
├── requirements-desktop.txt # Optional dependencies for native window / binary builds
├── README.md             # Spanish documentation
└── README.en.md          # English documentation
```

---

## Technical Decisions & Resilience

1. **Object-family grouping (`family_key`) instead of raw IDs:**
   The regex `^T([1-8])_(.+?)(?:_LEVEL([1-4]))?(?:@([1-4]))?$` in `app/clients.py` groups both gear (`T6_2H_AXE_AVALON@2`) and enchanted refined resources (`T5_METALBAR_LEVEL1@1`) so users never have to type tiers or `@` suffixes.
2. **AODP rate-limit compliance (`100 req/min`, `300 req/5min`):**
   * Requests always send `Accept-Encoding: gzip, deflate, br`.
   * Item IDs are batched per request with bounded concurrency (`asyncio.Semaphore(4)`), automatic HTTP `429` retry, and stale-cache fallback on network errors.
   * Responses are cached in SQLite (`90s` inspector, `120s`–`300s` arbitrage scan, `300s` gold, `900s`–`3600s` history).
3. **Graceful degradation for Gameinfo PvP API:**
   Calls use a short `5.0s` timeout and catch failures in `GameinfoUnavailableError`:
   * If cached builds exist in `pvp_builds_cache`, returns `status: "stale_cache"` with a notice.
   * If no cache exists yet, returns `status: "unavailable"` with an explicit message without impacting market, arbitrage, or crafting features.
4. **Zero proprietary assets committed to Git:**
   Neither `ao-bin-dumps` JSON files nor item PNG sprites are committed to the repository; they are fetched dynamically at runtime.

---

## Local API Reference

Interactive Swagger docs are available at **`http://127.0.0.1:8000/docs`** while running.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server health, default server (`west`), and indexed catalog item count. |
| `GET` | `/api/network-info` | Detects local LAN IP and generates SVG QR code for Wi-Fi mobile access. |
| `POST` | `/api/catalog/sync` | Forces re-download and bilingual indexing from `ao-bin-dumps`. |
| `GET` | `/api/search?q={text}&limit=20` | Searches item families across `ES-ES` and `EN-US`. |
| `GET` | `/api/item/{family_key}` | Params: `tier`, `enchant`, `quality` (`1..5`), `server` (`west`/`europe`/`east`). |
| `GET` | `/api/arbitrage` | Params: `server`, `premium`, `tier`, `max_age` (`720` = 12h default in UI), `strategy` (`bm_instant`/`bm_order`/`caerleon_sell`/`royal_to_royal`/`all`), `category`, `buy_mode` (`direct`/`buy_order`), `budget`, `min_vol`, `reliable_only`, `deep_scan`, and `include_brecilien`. |
| `POST` / `GET` | `/api/arbitrage/snapshot` · `/snapshot/status` | Triggers background **Full Catalog Snapshot** (`5,601` T4–T8 gear items) into SQLite cache (`15 min` TTL) and reports live progress. |
| `GET` / `POST` | `/api/crafting/recipes` · `/search` · `/variants/{family_key}` · `/calculate` | Lists featured recipes, searches thousands of official `items.json` recipes, fetches variants, and computes live margins (`rrr_pct`, `station_fee_per_100`, journals). |
| `GET` / `POST` | `/api/mounts/recipes` · `/search` · `/calculate` | Lists mount shortcuts, searches any craftable mount, and computes profit (`flow`: `full` or `saddler`, `use_focus`, `qty`). |
| `GET` | `/api/gold?server=west&count=48` | Gold exchange history backed by local SQLite. |
| `GET` / `POST` / `DELETE` | `/api/watchlist` · `/{id}` | Manage and evaluate local watchlist alerts. |
| `GET` | `/api/builds?server=west&content_type=solo` | PvP builds (`solo`, `small`, `medium`, `zvz`) with graceful fallback. |

---

## Automated Tests

Tests run deterministically offline using an isolated temporary directory (`ALBION_DATA_DIR`) and HTTP mocks (`14 passed`):

```bash
pytest -v
```

They cover `UniqueName` parsing, bilingual `ES-ES` + `EN-US` search, tax calculations (including Black Market instant vs `2.5%` sell-order setup fee), bulk SQLite caching, background **Full Snapshot**, balanced `.0–.3` / `A–Z` candidate sampling, multi-category diversity and `include_brecilien` toggle, dynamic crafting and mount recipe extraction/math, **Arbitrage v2**, watchlist CRUD, FastAPI routes, and Gameinfo outage fallback.

---

## Troubleshooting

* **Search only shows a few starter items:** If the first startup ran offline or GitHub timed out, click **`Catálogo`** in the top bar (or `POST /api/catalog/sync`) to fetch the full catalog and crafting recipes.
* **Missing prices or Arbitrage shows `0 routes`:** AODP is crowdsourced (updated when players running `albiondata-client` browse in-game markets), and during off-peak hours Black Market scans can exceed 3h–12h. Use the age selector (`12h` / `24h`), enable **`Escaneo profundo`**, or click **`Ampliar a 24h + Escaneo profundo`**.
* **Port `8000` already in use:** Run `uvicorn app.main:app --port 8080`.
* **Reset local cache:** Stop the server and delete the `data/` directory.

---

## Roadmap (Desktop / Standalone App)

- [x] **PWA Support (PC & Mobile installable):** `static/manifest.json` and `static/sw.js` ready to install from any modern browser.
- [x] **Desktop Window Launcher (`desktop.py`):** Standalone native window via **PyWebView** with optional **PyInstaller** support (`requirements-desktop.txt`).
- [x] **One-click launch scripts + Wi-Fi QR:** `start.bat` (Windows), `start.sh` (Linux/macOS/Termux), and **`Móvil (Wi-Fi)`** QR modal.
- [ ] **GitHub Actions Releases:** Automated `.exe` (Windows) and Linux binary builds on tag release.
