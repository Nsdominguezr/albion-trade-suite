"""Servidor web local FastAPI para Albion Trade Suite."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import socket
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import qrcode

from app import clients, db, services

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa SQLite y carga el catálogo bilingüe ES/EN al arrancar."""
    db.init_db()
    await clients.ensure_catalog_loaded(force=False)
    try:
        yield
    finally:
        await clients.close_http_client()


app = FastAPI(
    title="Albion Trade Suite (Local)",
    description="Dashboard local no oficial de mercado, arbitraje, crafteo, monturas y builds para Albion Online.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=500)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class WatchlistCreate(BaseModel):
    server: str = "west"
    item_id: str = Field(min_length=2)
    item_name: str = Field(min_length=1)
    city: str = "Black Market"
    condition: Literal["above", "below"] = "above"
    target_price: int = Field(gt=0)


class CraftingCalcRequest(BaseModel):
    recipe_key: str = "bag_t4"
    output_id: str | None = None
    quality: int = Field(1, ge=1, le=5)
    server: str = "west"
    premium: bool = True
    rrr_pct: float = 36.7
    qty: int = 40
    station_fee_per_100: int = 420
    use_journals: bool = True


class MountCalcRequest(BaseModel):
    mount_key: str = "swiftclaw_t5"
    output_id: str | None = None
    server: str = "west"
    premium: bool = True
    flow: Literal["full", "saddler"] = "full"
    use_focus: bool = True
    qty: int = 10
    station_fee_per_100: int = 400


@app.get("/")
async def index():
    """Sirve la interfaz web principal si existe."""
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse("<h1>Albion Trade Suite Backend OK</h1><p>Frontend pendiente de instalar en static/index.html.</p>")


@app.get("/sw.js")
async def service_worker():
    """Expone el Service Worker en la raíz para habilitar instalación PWA."""
    sw_file = STATIC_DIR / "sw.js"
    if sw_file.exists():
        return FileResponse(sw_file, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="sw.js no encontrado.")


def detect_lan_ip() -> str:
    """Detecta la IP local de red LAN sin enviar tráfico externo real."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def build_qr_svg(url: str) -> str:
    """Genera un código QR vectorial SVG nítido sin dependencias externas."""
    qr = qrcode.QRCode(border=2, box_size=1)
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    size = len(matrix)
    rects = [
        f'<rect x="{x}" y="{y}" width="1" height="1"/>'
        for y, row in enumerate(matrix)
        for x, cell in enumerate(row)
        if cell
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'class="w-44 h-44 rounded-xl bg-white p-2 text-slate-900" shape-rendering="crispEdges">'
        f'<rect width="{size}" height="{size}" fill="#ffffff"/>'
        f'<g fill="#0c1016">{"".join(rects)}</g></svg>'
    )


@app.get("/api/network-info")
async def network_info(request: Request):
    """Devuelve la URL de red local (Wi-Fi) y su código QR para abrir desde el celular."""
    lan_ip = detect_lan_ip()
    port = request.url.port or 8000
    lan_url = f"http://{lan_ip}:{port}"
    return {
        "lan_ip": lan_ip,
        "port": port,
        "lan_url": lan_url,
        "qr_svg": build_qr_svg(lan_url),
    }


@app.get("/api/health")
async def health():
    """Estado de salud del backend y tamaño del catálogo y recetas indexadas."""
    return {
        "status": "ok",
        "default_server": "west",
        "catalog_items": db.count_catalog_items(),
        "crafting_recipes": db.count_crafting_recipes(),
    }


@app.post("/api/catalog/sync")
async def sync_catalog():
    """Fuerza la descarga y reindexado bilingüe desde ao-bin-dumps."""
    return await clients.ensure_catalog_loaded(force=True)


@app.get("/api/search")
async def search_items(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=50)):
    """Busca familias de objetos en español o inglés sin requerir Tier ni Encantamiento."""
    return {"query": q, "results": db.search_families(q, limit=limit)}


@app.get("/api/item/{family_key}")
async def inspect_item(
    family_key: str,
    tier: int | None = None,
    enchant: int | None = None,
    quality: int = Query(1, ge=1, le=5),
    server: str = "west",
):
    """Devuelve precios en los 8 mercados, matriz Q1-Q5 e historial de 7 días."""
    try:
        return await services.get_item_market_view(
            family_key=family_key,
            tier=tier,
            enchant=enchant,
            quality=quality,
            server=server,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error consultando AODP: {exc}") from exc


@app.get("/api/arbitrage")
async def get_arbitrage(
    server: str = "west",
    premium: bool = True,
    tier: int | None = Query(None, ge=4, le=8),
    max_age: int = Query(180, ge=1, le=10080),
    strategy: Literal["bm_instant", "bm_order", "caerleon_sell", "royal_to_royal", "all"] = "bm_instant",
    category: Literal["all", "weapons", "armor", "bags"] = "all",
    buy_mode: Literal["direct", "buy_order"] = "direct",
    budget: int = Query(2_000_000, ge=10_000, le=500_000_000),
    max_weight: float = Query(1250.0, ge=10.0, le=50_000.0),
    min_vol: float = Query(0.0, ge=0.0, le=10000.0),
    reliable_only: bool = False,
    deep_scan: bool = False,
    include_brecilien: bool = False,
):
    """Escanea rutas rentables con liquidez 7d, detección de anomalías y cálculo de lote."""
    try:
        items = await services.scan_arbitrage(
            server=server,
            premium=premium,
            tier_filter=tier,
            max_age_minutes=max_age,
            strategy=strategy,
            category=category,
            buy_mode=buy_mode,
            budget=budget,
            max_weight=max_weight,
            min_daily_vol=min_vol,
            reliable_only=reliable_only,
            deep_scan=deep_scan,
            include_brecilien=include_brecilien,
        )
        snapshot = services.get_arbitrage_snapshot_status(server)
        return {
            "server": clients.validate_server(server),
            "premium": premium,
            "strategy": strategy,
            "category": category,
            "buy_mode": buy_mode,
            "deep_scan": deep_scan,
            "snapshot": snapshot,
            "results": items,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error consultando arbitraje en AODP: {exc}") from exc


@app.post("/api/arbitrage/snapshot")
async def start_arbitrage_snapshot(server: str = "west"):
    """Inicia en segundo plano el escaneo completo de todo el equipo T4-T8 (5,601 ítems)."""
    try:
        return await services.start_arbitrage_snapshot(server=server)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/arbitrage/snapshot/status")
async def arbitrage_snapshot_status(server: str = "west"):
    """Devuelve progreso y vigencia del snapshot completo de arbitraje."""
    try:
        return services.get_arbitrage_snapshot_status(server=server)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/crafting/recipes")
async def list_crafting_recipes():
    """Lista las recetas rápidas destacadas y el total de recetas indexadas."""
    return {"recipes": services.CRAFTING_RECIPES, "total_indexed": db.count_crafting_recipes()}


@app.get("/api/crafting/search")
async def search_crafting_recipes(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=50)):
    """Busca cualquier objeto crafteable/refinable/consumible/montura del catálogo oficial."""
    if db.count_crafting_recipes() == 0:
        await clients.ensure_recipes_loaded(force=False)
    return {"query": q, "results": db.search_craftable_families(q, limit=limit)}


@app.get("/api/crafting/variants/{family_key}")
async def get_crafting_variants(family_key: str):
    """Obtiene los Tiers y Encantamientos crafteables de una familia de objetos."""
    try:
        return await services.get_craftable_family_variants(family_key)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/crafting/calculate")
async def calc_crafting(req: CraftingCalcRequest):
    """Calcula ganancia neta de crafteo/refinado con precios reales."""
    try:
        return await services.calculate_crafting(**req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/mounts/recipes")
async def list_mount_recipes():
    """Lista los atajos de monturas más comunes para cría y creación."""
    return {"mounts": services.MOUNT_RECIPES}


@app.get("/api/mounts/search")
async def search_mounts(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=50)):
    """Busca cualquier montura crafteable de Albion Online."""
    if db.count_crafting_recipes() == 0:
        await clients.ensure_recipes_loaded(force=False)
    return {"query": q, "results": db.search_craftable_mounts(q, limit=limit)}


@app.post("/api/mounts/calculate")
async def calc_mounts(req: MountCalcRequest):
    """Calcula rentabilidad de cría + armado de monturas."""
    try:
        return await services.calculate_mount_profit(**req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/gold")
async def get_gold(server: str = "west", count: int = Query(48, ge=5, le=240)):
    """Devuelve histórico y precio actual del oro."""
    return await services.get_gold_overview(server=server, count=count)


@app.get("/api/watchlist")
async def get_watchlist(server: str = "west"):
    """Lista y evalúa las alertas locales de la watchlist."""
    return {"items": await services.get_evaluated_watchlist(server=server)}


@app.post("/api/watchlist")
async def create_watchlist(entry: WatchlistCreate):
    """Guarda una nueva alerta en la watchlist SQLite."""
    item = db.add_watchlist_item(
        server=clients.validate_server(entry.server),
        item_id=entry.item_id,
        item_name=entry.item_name,
        city=entry.city,
        condition=entry.condition,
        target_price=entry.target_price,
    )
    return {"item": item}


@app.delete("/api/watchlist/{entry_id}")
async def remove_watchlist(entry_id: int):
    """Elimina una alerta de la watchlist."""
    deleted = db.delete_watchlist_item(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Alerta no encontrada.")
    return {"deleted": True}


@app.get("/api/builds")
async def get_builds(
    server: str = "west",
    content_type: Literal["solo", "small", "medium", "zvz"] = "solo",
):
    """Devuelve builds PvP clasificadas por tamaño de grupo con fallback seguro."""
    return await services.get_pvp_builds(server=server, content_type=content_type)
