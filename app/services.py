"""Lógica de negocio local: precios en 8 mercados, arbitraje, crafteo, cría de monturas, oro y builds PvP."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import math
import time
from typing import Any

from app import clients, db

CITIES = [
    "Caerleon",
    "Black Market",
    "Fort Sterling",
    "Lymhurst",
    "Bridgewatch",
    "Martlock",
    "Thetford",
    "Brecilien",
]

ARBITRAGE_UNIVERSE: list[dict[str, Any]] = [
    {"family_key": "BAG", "tier": 4, "enchant": 0, "quality": 1, "weight": 2.0},
    {"family_key": "BAG", "tier": 5, "enchant": 0, "quality": 1, "weight": 2.0},
    {"family_key": "BAG", "tier": 6, "enchant": 0, "quality": 1, "weight": 2.0},
    {"family_key": "2H_AXE_AVALON", "tier": 6, "enchant": 2, "quality": 2, "weight": 7.1},
    {"family_key": "2H_AXE_AVALON", "tier": 6, "enchant": 0, "quality": 1, "weight": 7.1},
    {"family_key": "CAPEITEM_MORGANA", "tier": 4, "enchant": 1, "quality": 2, "weight": 1.5},
    {"family_key": "CAPEITEM_MORGANA", "tier": 6, "enchant": 1, "quality": 2, "weight": 1.5},
    {"family_key": "ARMOR_PLATE_ROYAL", "tier": 6, "enchant": 1, "quality": 2, "weight": 8.6},
    {"family_key": "ARMOR_PLATE_ROYAL", "tier": 7, "enchant": 2, "quality": 3, "weight": 8.6},
    {"family_key": "POTION_HEAL", "tier": 6, "enchant": 0, "quality": 1, "weight": 0.4},
    {"family_key": "METALBAR", "tier": 5, "enchant": 1, "quality": 1, "weight": 0.5},
    {"family_key": "MOUNT_OX", "tier": 5, "enchant": 0, "quality": 1, "weight": 60.0},
    {"family_key": "MOUNT_COUGAR_KEEPER", "tier": 5, "enchant": 0, "quality": 1, "weight": 28.0},
]

CRAFTING_RECIPES: list[dict[str, Any]] = [
    {
        "key": "bag_t4",
        "name": "Bolsa del Adepto (T4)",
        "output_id": "T4_BAG",
        "target_city": "Black Market",
        "nutrition": 10.8,
        "focus_cost": 145,
        "journal_value": 260,
        "ingredients": [
            {"item_id": "T4_CLOTH", "name": "Tela Pulcra T4", "qty": 8, "fallback_price": 245},
            {"item_id": "T4_LEATHER", "name": "Cuero Trabajado T4", "qty": 8, "fallback_price": 230},
        ],
        "fallback_output_price": 3450,
    },
    {
        "key": "bar_t5",
        "name": "Lingote de Titanio (T5)",
        "output_id": "T5_METALBAR",
        "target_city": "Fort Sterling",
        "nutrition": 5.4,
        "focus_cost": 62,
        "journal_value": 0,
        "ingredients": [
            {"item_id": "T5_ORE", "name": "Mineral de Titanio T5", "qty": 3, "fallback_price": 410},
            {"item_id": "T4_METALBAR", "name": "Lingote de Acero T4", "qty": 1, "fallback_price": 580},
        ],
        "fallback_output_price": 1620,
    },
    {
        "key": "pot_t6",
        "name": "Poción Curativa Mayor (T6)",
        "output_id": "T6_POTION_HEAL",
        "target_city": "Bridgewatch",
        "nutrition": 16.2,
        "focus_cost": 195,
        "journal_value": 0,
        "ingredients": [
            {"item_id": "T6_FOXGLOVE", "name": "Dedalera Bruma T6", "qty": 72, "fallback_price": 58},
            {"item_id": "T5_EGG", "name": "Huevo de Ganso T5", "qty": 18, "fallback_price": 110},
            {"item_id": "T6_ALCOHOL", "name": "Aguardiente Calabaza T6", "qty": 18, "fallback_price": 95},
        ],
        "fallback_output_price": 6350,
    },
]

MOUNT_RECIPES: list[dict[str, Any]] = [
    {
        "key": "swiftclaw_t5",
        "name": "Garra Presta (Swiftclaw)",
        "mount_id": "T5_MOUNT_COUGAR_KEEPER",
        "baby_id": "T5_FARM_COUGAR_BABY",
        "baby_name": "Cachorro de Garra Presta",
        "grown_id": "T5_FARM_COUGAR_GROWN",
        "grown_name": "Garra Presta Adulto",
        "food_id": "T5_MEAT",
        "food_name": "Carne Cruda",
        "food_per_day": 14,
        "days": 3,
        "offspring_base": 0.72,
        "offspring_focus": 0.90,
        "focus_per_day": 650,
        "nutrition": 18.0,
        "saddler_mats": [
            {"item_id": "T5_LEATHER", "name": "Cuero Trabajado T5", "qty": 20, "fallback_price": 1150},
        ],
        "fallbacks": {"baby": 145000, "grown": 158000, "food": 480, "mount": 196000},
    },
    {
        "key": "horse_t4",
        "name": "Caballo de Montar T4",
        "mount_id": "T4_MOUNT_HORSE",
        "baby_id": "T4_FARM_HORSE_BABY",
        "baby_name": "Potro del Adepto (T4)",
        "grown_id": "T4_FARM_HORSE_GROWN",
        "grown_name": "Caballo Adulto T4",
        "food_id": "T1_CARROT",
        "food_name": "Zanahorias",
        "food_per_day": 10,
        "days": 2,
        "offspring_base": 0.80,
        "offspring_focus": 0.96,
        "focus_per_day": 420,
        "nutrition": 10.0,
        "saddler_mats": [
            {"item_id": "T4_LEATHER", "name": "Cuero Trabajado T4", "qty": 20, "fallback_price": 230},
        ],
        "fallbacks": {"baby": 13200, "grown": 19500, "food": 360, "mount": 27400},
    },
    {
        "key": "ox_t5",
        "name": "Buey de Transporte T5",
        "mount_id": "T5_MOUNT_OX",
        "baby_id": "T5_FARM_OX_BABY",
        "baby_name": "Ternero de Buey T5",
        "grown_id": "T5_FARM_OX_GROWN",
        "grown_name": "Buey Adulto T5",
        "food_id": "T5_CABBAGE",
        "food_name": "Coles",
        "food_per_day": 14,
        "days": 3,
        "offspring_base": 0.72,
        "offspring_focus": 0.90,
        "focus_per_day": 540,
        "nutrition": 16.0,
        "saddler_mats": [
            {"item_id": "T5_PLANKS", "name": "Tablones de Cedro T5", "qty": 30, "fallback_price": 980},
        ],
        "fallbacks": {"baby": 34000, "grown": 48500, "food": 430, "mount": 84500},
    },
    {
        "key": "armored_t5",
        "name": "Caballo Acorazado T5",
        "mount_id": "T5_MOUNT_ARMORED_HORSE",
        "baby_id": "T5_FARM_HORSE_BABY",
        "baby_name": "Potro Experto (T5)",
        "grown_id": "T5_FARM_HORSE_GROWN",
        "grown_name": "Caballo Adulto T5",
        "food_id": "T5_CABBAGE",
        "food_name": "Coles",
        "food_per_day": 12,
        "days": 3,
        "offspring_base": 0.72,
        "offspring_focus": 0.90,
        "focus_per_day": 540,
        "nutrition": 18.0,
        "saddler_mats": [
            {"item_id": "T5_LEATHER", "name": "Cuero T5", "qty": 20, "fallback_price": 1150},
            {"item_id": "T5_METALBAR", "name": "Lingotes T5", "qty": 10, "fallback_price": 1590},
        ],
        "fallbacks": {"baby": 31000, "grown": 46000, "food": 430, "mount": 92000},
    },
]


def calculate_tax_rate(sell_city: str, premium: bool, is_sell_order: bool | None = None) -> float:
    """Calcula impuesto de mercado (4%/8%) + 2.5% setup fee al crear orden (0% setup fee solo en venta ya al BM)."""
    market_tax = 0.04 if premium else 0.08
    if is_sell_order is None:
        is_sell_order = sell_city != "Black Market"
    setup_fee = 0.025 if is_sell_order else 0.0
    return market_tax + setup_fee


def age_minutes(iso_date: str | None) -> int | None:
    """Convierte un timestamp ISO de AODP en minutos de antigüedad, descartando fechas vacías."""
    if not iso_date or iso_date.startswith("0001-"):
        return None
    try:
        clean = iso_date.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        diff = (datetime.now(timezone.utc) - dt).total_seconds() / 60.0
        return max(0, int(round(diff)))
    except ValueError:
        return None


def _clean_price(val: Any) -> int | None:
    """Convierte 0 o valores nulos de AODP en None."""
    if val is None:
        return None
    num = int(val)
    return num if num > 0 else None


def icon_url(unique_name: str, quality: int = 1) -> str:
    """Devuelve la URL oficial del ícono en render.albiononline.com."""
    return f"{clients.RENDER_ITEM_BASE}/{unique_name}.png?quality={quality}&size=96"


def build_variant_id(family_key: str, tier: int, enchant: int) -> str:
    """Compone el UniqueName estándar cuando aún no existe en catálogo."""
    base = f"T{tier}_{family_key}"
    return f"{base}@{enchant}" if enchant > 0 else base


async def get_item_market_view(
    family_key: str,
    tier: int | None = None,
    enchant: int | None = None,
    quality: int = 1,
    server: str = "west",
) -> dict[str, Any]:
    """Obtiene ficha del objeto, precios en los 8 mercados, matriz Q1-Q5 e historial."""
    srv = clients.validate_server(server)
    variants = db.get_family_variants(family_key)
    if not variants:
        raise ValueError(f"No se encontró la familia de objeto '{family_key}'.")

    tiers = sorted({v["tier"] for v in variants})
    enchants = sorted({v["enchant"] for v in variants})

    chosen_tier = tier if (tier in tiers) else (4 if 4 in tiers else tiers[0])
    matching_tier = [v for v in variants if v["tier"] == chosen_tier]
    tier_enchants = sorted({v["enchant"] for v in matching_tier})
    chosen_ench = enchant if (enchant in tier_enchants) else tier_enchants[0]

    selected = next(
        (v for v in matching_tier if v["enchant"] == chosen_ench),
        matching_tier[0],
    )
    unique_name = selected["unique_name"]

    raw_prices = await clients.fetch_aodp_prices(
        srv,
        [unique_name],
        locations=CITIES,
        qualities=[1, 2, 3, 4, 5],
    )

    by_city_qual: dict[tuple[str, int], dict[str, Any]] = {}
    for row in raw_prices:
        city = row.get("city")
        q = int(row.get("quality") or 1)
        if city:
            by_city_qual[(city, q)] = row

    markets: list[dict[str, Any]] = []
    for city in CITIES:
        row = by_city_qual.get((city, quality), {})
        sell_min = _clean_price(row.get("sell_price_min"))
        sell_max = None if city == "Black Market" else _clean_price(row.get("sell_price_max"))
        buy_max = _clean_price(row.get("buy_price_max"))
        sell_age = age_minutes(row.get("sell_price_min_date"))
        buy_age = age_minutes(row.get("buy_price_max_date"))
        valid_ages = [a for a in (sell_age, buy_age) if a is not None]
        age = min(valid_ages) if valid_ages else None
        spread_pct = (
            round(((sell_min - buy_max) / sell_min) * 100.0, 1)
            if (sell_min and buy_max)
            else None
        )
        markets.append(
            {
                "city": city,
                "sell_min": sell_min,
                "sell_max": sell_max,
                "buy_max": buy_max,
                "spread_pct": spread_pct,
                "age_min": age,
            }
        )

    buy_candidates = [m for m in markets if m["sell_min"] is not None]
    best_buy = min(buy_candidates, key=lambda m: m["sell_min"]) if buy_candidates else None

    sell_candidates = [
        {"city": m["city"], "price": m["buy_max"] if m["city"] == "Black Market" else m["sell_min"]}
        for m in markets
        if (m["buy_max"] if m["city"] == "Black Market" else m["sell_min"]) is not None
    ]
    best_sell = max(sell_candidates, key=lambda m: m["price"]) if sell_candidates else None

    quality_matrix: list[dict[str, Any]] = []
    for city in CITIES:
        q_prices: dict[str, int | None] = {}
        has_any = False
        for q in range(1, 6):
            row = by_city_qual.get((city, q), {})
            val = _clean_price(row.get("buy_price_max")) if city == "Black Market" else _clean_price(row.get("sell_price_min"))
            q_prices[f"q{q}"] = val
            if val is not None:
                has_any = True
        if has_any:
            quality_matrix.append({"city": city, **q_prices})

    history_city = best_sell["city"] if best_sell else "Caerleon"
    history_points: list[dict[str, Any]] = []
    try:
        hist_raw = await clients.fetch_aodp_history(srv, unique_name, locations=[history_city], time_scale=24)
        for block in hist_raw:
            if int(block.get("quality") or 1) == quality or not history_points:
                history_points = [
                    {
                        "timestamp": pt.get("timestamp", "")[:10],
                        "avg_price": int(pt.get("avg_price") or 0),
                        "item_count": int(pt.get("item_count") or 0),
                    }
                    for pt in (block.get("data") or [])[-14:]
                ]
                if int(block.get("quality") or 1) == quality:
                    break
    except Exception:
        history_points = []

    return {
        "server": srv,
        "item": {
            "unique_name": unique_name,
            "family_key": family_key,
            "tier": chosen_tier,
            "enchant": chosen_ench,
            "quality": quality,
            "name_es": selected["name_es"],
            "name_en": selected["name_en"],
            "category": selected["category"],
            "desc_es": selected.get("desc_es", ""),
            "icon_url": icon_url(unique_name, quality),
        },
        "available_tiers": tiers,
        "available_enchants": tier_enchants,
        "all_family_enchants": enchants,
        "markets": markets,
        "best_buy": best_buy,
        "best_sell": best_sell,
        "quality_matrix": quality_matrix,
        "history_city": history_city,
        "history": history_points,
    }


_ROYAL_SAFE_HUBS = {"Fort Sterling", "Lymhurst", "Bridgewatch", "Martlock", "Thetford"}
_QUALITY_NAMES = {1: "Normal", 2: "Bueno", 3: "Sobresaliente", 4: "Excelente", 5: "Obra Maestra"}


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw or str(raw).startswith("0001-"):
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _summarize_7d_history(blocks: list[dict[str, Any]]) -> dict[tuple[str, int, str], dict[str, int | float]]:
    """Extrae volumen promedio diario real de los últimos 7 días y precio medio ponderado."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    stats: dict[tuple[str, int, str], dict[str, int | float]] = {}
    for blk in blocks:
        iid = str(blk.get("item_id") or "")
        qual = int(blk.get("quality") or 1)
        loc = str(blk.get("location") or "")
        if not iid or not loc:
            continue
        pts = blk.get("data") or []
        recent = []
        for p in pts:
            dt = _parse_iso_dt(p.get("timestamp"))
            if dt and dt >= cutoff and int(p.get("item_count") or 0) > 0:
                recent.append(p)
        vol_7d = sum(int(p.get("item_count") or 0) for p in recent)
        weighted_sum = sum(int(p.get("avg_price") or 0) * int(p.get("item_count") or 0) for p in recent)
        hist_avg = round(weighted_sum / vol_7d) if vol_7d > 0 else 0
        stats[(iid, qual, loc)] = {
            "vol_7d": vol_7d,
            "daily_vol": round(vol_7d / 7.0, 1),
            "hist_avg_price": hist_avg,
        }
    return stats


def _freshness_info(age_min: int) -> tuple[str, str]:
    """Clasifica la frescura del dato de precio al estilo Albion Market."""
    if age_min <= 60:
        return "fresh", "Fresco"
    if age_min <= 360:
        return "probable", "Probable"
    return "stale", "Antiguo"


SNAPSHOT_TTL_SECONDS = 900
_SNAPSHOT_JOBS: dict[str, dict[str, Any]] = {}
_SNAPSHOT_TASKS: dict[str, asyncio.Task[None]] = {}


def get_arbitrage_snapshot_status(server: str = "west") -> dict[str, Any]:
    """Devuelve el estado actual del snapshot completo (5,601 ítems) para el servidor."""
    srv = clients.validate_server(server)
    job = _SNAPSHOT_JOBS.get(srv)
    saved = db.get_cached_json("generic_cache", f"arb_snapshot:{srv}", SNAPSHOT_TTL_SECONDS)
    running = bool(job and job.get("running"))
    done_batches = int(job.get("done_batches", 0)) if job else (int(saved.get("total_batches", 0)) if saved else 0)
    total_batches = int(job.get("total_batches", 0)) if job else (int(saved.get("total_batches", 0)) if saved else 0)
    total_items = int(job.get("total_items", 0)) if job else (int(saved.get("total_items", 0)) if saved else 0)
    pct = round((done_batches / total_batches) * 100) if total_batches > 0 else (100 if saved else 0)
    return {
        "server": srv,
        "active": bool(saved),
        "running": running,
        "done_batches": done_batches,
        "total_batches": total_batches,
        "total_items": total_items,
        "pct": pct,
        "updated_at": saved.get("updated_at") if saved else None,
        "age_seconds": max(0, int(time.time() - float(saved["fetched_at"]))) if saved else None,
        "ttl_seconds": SNAPSHOT_TTL_SECONDS,
        "error": job.get("error") if job else None,
    }


async def _run_arbitrage_snapshot(srv: str) -> None:
    """Descarga en tandas controladas todo el equipo T4-T8 (.0-.3) hacia price_cache."""
    candidates = db.get_all_gear_candidates(category="all", tier=None)
    item_ids = [c["unique_name"] for c in candidates]
    if not item_ids:
        _SNAPSHOT_JOBS[srv] = {
            "running": False,
            "done_batches": 0,
            "total_batches": 0,
            "total_items": 0,
            "error": "No hay recetas indexadas en el catálogo local.",
        }
        return

    est_batches = len(clients._chunk_item_ids(item_ids, max_chars=1800))
    _SNAPSHOT_JOBS[srv] = {
        "running": True,
        "done_batches": 0,
        "total_batches": est_batches,
        "total_items": len(item_ids),
        "error": None,
    }

    def _on_progress(done: int, total: int) -> None:
        job = _SNAPSHOT_JOBS.get(srv)
        if job is not None:
            job["done_batches"] = done
            job["total_batches"] = total

    try:
        await clients.fetch_aodp_prices(
            srv,
            item_ids,
            locations=CITIES,
            qualities=[1, 2, 3, 4],
            ttl_seconds=SNAPSHOT_TTL_SECONDS,
            concurrency=3,
            batch_delay_s=0.08,
            progress_cb=_on_progress,
        )
        final_batches = _SNAPSHOT_JOBS[srv]["total_batches"]
        db.set_cached_json(
            "generic_cache",
            f"arb_snapshot:{srv}",
            {
                "fetched_at": time.time(),
                "updated_at": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
                "total_items": len(item_ids),
                "total_batches": final_batches,
            },
            server=srv,
        )
        _SNAPSHOT_JOBS[srv]["running"] = False
        _SNAPSHOT_JOBS[srv]["done_batches"] = final_batches
    except Exception as exc:
        _SNAPSHOT_JOBS[srv]["running"] = False
        _SNAPSHOT_JOBS[srv]["error"] = str(exc)


async def start_arbitrage_snapshot(server: str = "west") -> dict[str, Any]:
    """Inicia el snapshot completo en segundo plano si no hay uno corriendo para ese servidor."""
    srv = clients.validate_server(server)
    existing = _SNAPSHOT_TASKS.get(srv)
    if existing and not existing.done():
        return get_arbitrage_snapshot_status(srv)
    _SNAPSHOT_JOBS[srv] = {
        "running": True,
        "done_batches": 0,
        "total_batches": 0,
        "total_items": 0,
        "error": None,
    }
    _SNAPSHOT_TASKS[srv] = asyncio.create_task(_run_arbitrage_snapshot(srv))
    await asyncio.sleep(0)
    return get_arbitrage_snapshot_status(srv)


def _select_diverse_arbitrage_slice(
    affordable_ops: list[dict[str, Any]],
    budget: int,
    category: str,
    max_routes: int = 320,
) -> list[dict[str, Any]]:
    """Selecciona un lote amplio y diverso (por lote, unidad, ROI y categoría) sin desperdiciar cupos en calidades repetidas."""
    batch_cap = 50 if budget >= 10_000_000 else (30 if budget >= 4_000_000 else 20)
    by_unit = sorted(
        affordable_ops,
        key=lambda o: (1 if o["quality"] == 4 else 0, -o["net_profit"]),
    )
    by_batch = sorted(
        affordable_ops,
        key=lambda o: (
            1 if o["quality"] == 4 else 0,
            -(min(max(1, budget // max(1, o["buy_price"])), batch_cap) * o["net_profit"]),
        ),
    )
    by_roi = sorted(
        affordable_ops,
        key=lambda o: (1 if o["quality"] == 4 else 0, -o["roi_pct"], -o["net_profit"]),
    )

    streams: list[tuple[list[dict[str, Any]], int]] = []
    if category == "all":
        for cat_name in ("Armas y Secundarias", "Armaduras", "Bolsas y Capas"):
            streams.append(([o for o in by_batch if o["category"] == cat_name], 45))
            streams.append(([o for o in by_unit if o["category"] == cat_name], 30))
    streams.extend([(by_batch, 120), (by_unit, 90), (by_roi, 70)])

    selected: list[dict[str, Any]] = []
    seen_routes: set[tuple[str, int, str, str]] = set()
    group_counts: dict[tuple[str, str, str], int] = {}

    def _take_from(lst: list[dict[str, Any]], quota: int, max_per_group: int) -> None:
        added = 0
        for o in lst:
            if len(selected) >= max_routes or added >= quota:
                break
            rk = (o["unique_name"], o["quality"], o["buy_city"], o["sell_city"])
            gk = (o["unique_name"], o["buy_city"], o["sell_city"])
            if rk in seen_routes or group_counts.get(gk, 0) >= max_per_group:
                continue
            seen_routes.add(rk)
            group_counts[gk] = group_counts.get(gk, 0) + 1
            selected.append(o)
            added += 1

    # Pasada 1: 1 calidad por ruta (ítem, origen, destino) para maximizar ítems únicos
    for lst, quota in streams:
        _take_from(lst, quota, max_per_group=1)
        if len(selected) >= max_routes:
            return selected

    # Pasada 2 y 3: si sobra cupo, añadir segundas y restantes calidades rentables
    for cap in (2, 4):
        for lst, _quota in ((by_batch, max_routes), (by_unit, max_routes)):
            _take_from(lst, max_routes, max_per_group=cap)
            if len(selected) >= max_routes:
                return selected

    return selected


async def scan_arbitrage(
    server: str = "west",
    premium: bool = True,
    tier_filter: int | None = None,
    max_age_minutes: int = 180,
    strategy: str = "bm_instant",
    category: str = "all",
    buy_mode: str = "direct",
    budget: int = 2_000_000,
    max_weight: float = 1250.0,
    min_daily_vol: float = 0.0,
    reliable_only: bool = False,
    deep_scan: bool = False,
    include_brecilien: bool = False,
) -> list[dict[str, Any]]:
    """Escáner v2 de flipping y Black Market (venta ya y publicar orden) con Q1-Q4 e historial 7d."""
    srv = clients.validate_server(server)
    budget = max(10_000, int(budget or 2_000_000))

    snapshot_meta = db.get_cached_json("generic_cache", f"arb_snapshot:{srv}", SNAPSHOT_TTL_SECONDS)
    snapshot_active = snapshot_meta is not None
    if snapshot_active:
        db_candidates = db.get_all_gear_candidates(category=category, tier=tier_filter)
        price_ttl = SNAPSHOT_TTL_SECONDS
    else:
        cand_limit = 2600 if deep_scan else 450
        db_candidates = db.get_arbitrage_candidates(
            category=category,
            tier=tier_filter,
            limit=cand_limit,
            budget=budget,
            deep_scan=deep_scan,
        )
        price_ttl = 300 if deep_scan else 120

    item_map: dict[str, dict[str, Any]] = {}
    if db_candidates:
        for row in db_candidates:
            uname = row["unique_name"]
            item_map[uname] = {
                "unique_name": uname,
                "family_key": row["family_key"],
                "tier": int(row["tier"]),
                "enchant": int(row["enchant"]),
                "name_es": row["name_es"],
                "name_en": row["name_en"],
                "category": row["category"],
                "weight": max(0.2, float(row.get("weight") or 1.0)),
            }
    else:
        for t in ARBITRAGE_UNIVERSE:
            if tier_filter is not None and t["tier"] != tier_filter:
                continue
            variants = db.get_family_variants(t["family_key"])
            match = next(
                (v for v in variants if v["tier"] == t["tier"] and v["enchant"] == t["enchant"]),
                None,
            )
            uname = match["unique_name"] if match else build_variant_id(t["family_key"], t["tier"], t["enchant"])
            item_map[uname] = {
                "unique_name": uname,
                "family_key": t["family_key"],
                "tier": t["tier"],
                "enchant": t["enchant"],
                "name_es": match["name_es"] if match else uname,
                "name_en": match["name_en"] if match else uname,
                "category": match["category"] if match else clients.infer_category(t["family_key"]),
                "weight": max(0.2, float(t.get("weight") or 1.0)),
            }

    if not item_map:
        return []

    scan_qualities = [1, 2, 3, 4]
    raw_prices = await clients.fetch_aodp_prices(
        srv,
        list(item_map.keys()),
        locations=CITIES,
        qualities=scan_qualities,
        ttl_seconds=price_ttl,
    )

    grouped: dict[str, list[dict[str, Any]]] = {k: [] for k in item_map}
    for row in raw_prices:
        iid = row.get("item_id")
        if iid in grouped:
            grouped[iid].append(row)

    safe_hubs = _ROYAL_SAFE_HUBS | {"Brecilien"} if include_brecilien else _ROYAL_SAFE_HUBS
    buy_allowed = (
        safe_hubs
        if strategy in {"bm_instant", "bm_order", "caerleon_sell", "royal_to_royal"}
        else set(CITIES)
    )
    if strategy in {"bm_instant", "bm_order"}:
        sell_allowed = {"Black Market"}
    elif strategy == "caerleon_sell":
        sell_allowed = {"Caerleon"}
    elif strategy == "royal_to_royal":
        sell_allowed = safe_hubs
    else:
        sell_allowed = set(CITIES)

    raw_opportunities: list[dict[str, Any]] = []
    for uname, meta in item_map.items():
        all_rows = grouped.get(uname, [])
        if not all_rows:
            continue

        for q_val in scan_qualities:
            # Regla estricta: jamás cruzar calidades entre compra y venta.
            rows_q = [r for r in all_rows if int(r.get("quality") or 1) == q_val]
            if not rows_q:
                continue

            city_rows: list[dict[str, Any]] = []
            for city in CITIES:
                r = next((x for x in rows_q if x.get("city") == city), None)
                if not r:
                    continue
                sell_min = _clean_price(r.get("sell_price_min"))
                buy_max = _clean_price(r.get("buy_price_max"))
                sell_age = age_minutes(r.get("sell_price_min_date"))
                buy_age = age_minutes(r.get("buy_price_max_date"))
                if city == "Black Market":
                    best_age = sell_age if strategy == "bm_order" else buy_age
                else:
                    best_age = sell_age
                if sell_min is not None or buy_max is not None:
                    city_rows.append(
                        {
                            "city": city,
                            "sell_min": sell_min,
                            "buy_max": buy_max,
                            "sell_age": sell_age,
                            "buy_age": buy_age,
                            "age_min": best_age,
                        }
                    )

            buy_candidates: list[dict[str, Any]] = []
            for c in city_rows:
                if c["city"] not in buy_allowed:
                    continue
                if buy_mode == "buy_order":
                    if c["buy_max"] is None or c["buy_age"] is None or c["buy_age"] > max_age_minutes:
                        continue
                    raw_buy = c["buy_max"] + 1
                    eff_buy = round(raw_buy * 1.025)  # +2.5% setup fee real al poner orden de compra
                    b_age = c["buy_age"]
                else:
                    if c["sell_min"] is None or c["sell_age"] is None or c["sell_age"] > max_age_minutes:
                        continue
                    raw_buy = c["sell_min"]
                    eff_buy = c["sell_min"]
                    b_age = c["sell_age"]
                buy_candidates.append(
                    {
                        "city": c["city"],
                        "raw_buy": raw_buy,
                        "eff_buy": eff_buy,
                        "age_min": b_age,
                        "alt_direct": c["sell_min"],
                        "alt_order": round((c["buy_max"] + 1) * 1.025) if c["buy_max"] else None,
                    }
                )

            sell_candidates: list[dict[str, Any]] = []
            for c in city_rows:
                if c["city"] not in sell_allowed:
                    continue
                if c["city"] == "Black Market":
                    if strategy == "bm_order":
                        s_price = max(1, c["sell_min"] - 1) if c["sell_min"] is not None else None
                        s_age = c["sell_age"]
                        s_kind = "bm_order"
                    else:
                        s_price = c["buy_max"]
                        s_age = c["buy_age"]
                        s_kind = "bm_instant"
                else:
                    s_price = c["sell_min"]
                    s_age = c["sell_age"]
                    s_kind = "sell_order"
                if s_price is None or s_age is None or s_age > max_age_minutes:
                    continue
                tax = calculate_tax_rate(c["city"], premium, is_sell_order=(s_kind != "bm_instant"))
                net_sell_unit = round(s_price * (1.0 - tax))
                sell_candidates.append(
                    {
                        "city": c["city"],
                        "price": s_price,
                        "net_sell": net_sell_unit,
                        "tax": tax,
                        "age_min": s_age,
                        "kind": s_kind,
                        "instant_buy_max": c["buy_max"],
                    }
                )

            if not buy_candidates or not sell_candidates:
                continue

            best_buy = min(buy_candidates, key=lambda x: x["eff_buy"])
            best_sell = max(sell_candidates, key=lambda x: x["net_sell"])
            if best_buy["city"] == best_sell["city"]:
                continue

            net_profit = best_sell["net_sell"] - best_buy["eff_buy"]
            if net_profit <= 0:
                continue

            roi_pct = round((net_profit / max(1, best_buy["eff_buy"])) * 100.0, 1)
            break_even_sell = round(best_buy["eff_buy"] / max(0.01, 1.0 - best_sell["tax"]))
            cushion_pct = round(
                max(0.0, ((best_sell["price"] - break_even_sell) / max(1, best_sell["price"])) * 100.0),
                1,
            )
            worst_age = max(best_buy["age_min"], best_sell["age_min"])
            freshness_level, freshness_label = _freshness_info(worst_age)
            bm_row = next((c for c in city_rows if c["city"] == "Black Market"), None)
            cl_row = next((c for c in city_rows if c["city"] == "Caerleon"), None)

            raw_opportunities.append(
                {
                    "unique_name": uname,
                    "family_key": meta["family_key"],
                    "tier": meta["tier"],
                    "enchant": meta["enchant"],
                    "quality": q_val,
                    "quality_label": _QUALITY_NAMES.get(q_val, f"Q{q_val}"),
                    "name_es": meta["name_es"],
                    "name_en": meta["name_en"],
                    "category": meta["category"],
                    "icon_url": icon_url(uname, q_val),
                    "weight": meta["weight"],
                    "buy_city": best_buy["city"],
                    "buy_price": best_buy["eff_buy"],
                    "buy_raw_price": best_buy["raw_buy"],
                    "buy_mode": buy_mode,
                    "buy_age_min": best_buy["age_min"],
                    "alt_buy_direct": best_buy["alt_direct"],
                    "alt_buy_order": best_buy["alt_order"],
                    "sell_city": best_sell["city"],
                    "sell_price": best_sell["price"],
                    "sell_kind": best_sell["kind"],
                    "sell_age_min": best_sell["age_min"],
                    "alt_sell_bm": bm_row["buy_max"] if bm_row else None,
                    "alt_sell_bm_order": bm_row["sell_min"] if bm_row else None,
                    "alt_sell_caerleon": cl_row["sell_min"] if cl_row else None,
                    "tax_pct": round(best_sell["tax"] * 100.0, 1),
                    "break_even_sell": break_even_sell,
                    "cushion_pct": cushion_pct,
                    "net_profit": net_profit,
                    "roi_pct": roi_pct,
                    "silver_per_kg": round(net_profit / meta["weight"], 1),
                    "age_min": worst_age,
                    "freshness_level": freshness_level,
                    "freshness_label": freshness_label,
                    "cities": city_rows,
                }
            )

    if not raw_opportunities:
        return []

    # Filtra lo que sí puedes pagar con tu capital y ordena por retorno estimado sobre ese capital
    affordable_ops = [o for o in raw_opportunities if o["buy_price"] <= budget]
    if not affordable_ops:
        return []

    top_slice = _select_diverse_arbitrage_slice(affordable_ops, budget=budget, category=category, max_routes=320)
    top_ids = list(dict.fromkeys([o["unique_name"] for o in top_slice]))
    dest_locs = list(dict.fromkeys([o["sell_city"] for o in top_slice]))

    hist_stats: dict[tuple[str, int, str], dict[str, int | float]] = {}
    try:
        hist_blocks = await clients.fetch_aodp_history_batch(
            srv,
            top_ids,
            locations=dest_locs,
            qualities=scan_qualities,
            time_scale=24,
            ttl_seconds=3600,
        )
        hist_stats = _summarize_7d_history(hist_blocks)
    except Exception:
        hist_stats = {}

    final_results: list[dict[str, Any]] = []
    for o in top_slice:
        h = hist_stats.get((o["unique_name"], o["quality"], o["sell_city"]))
        hist_available = h is not None and int(h["vol_7d"]) > 0
        daily_vol = float(h["daily_vol"]) if h else 0.0
        hist_avg = int(h["hist_avg_price"]) if h else 0

        hist_avg_profit: int | None = None
        hist_avg_roi_pct: float | None = None
        if hist_avg > 0:
            hist_net_sell = round(hist_avg * (1.0 - (o["tax_pct"] / 100.0)))
            hist_avg_profit = hist_net_sell - o["buy_price"]
            hist_avg_roi_pct = round((hist_avg_profit / max(1, o["buy_price"])) * 100.0, 1)

        warnings: list[str] = []
        if not hist_available:
            warnings.append("Sin ventas recientes (7d) registradas en AODP para este destino")
        elif daily_vol < 3.0:
            warnings.append(f"Pocas ventas ({daily_vol}/día en 7d): puede tardar en venderse")

        is_anomaly = hist_avg > 0 and o["sell_price"] > hist_avg * 1.9
        if is_anomaly:
            warnings.append(f"Precio actual muy alto vs media de 7 días ({hist_avg:,} s)")
        elif hist_avg_profit is not None and hist_avg_profit <= 0:
            warnings.append(f"A media de 7 días ({hist_avg:,} s) no da ganancia ({hist_avg_profit:,} s/u): posible pico temporal")
        if o["age_min"] > 90:
            warnings.append(f"Dato con {o['age_min']} min de antigüedad (verifica in-game antes de viajar)")

        if (not hist_available) or daily_vol < 3.0 or is_anomaly or o["age_min"] > 240:
            trust_level = "risk"
            trust_label = "Precaución"
        elif daily_vol < 15.0 or (hist_avg > 0 and o["sell_price"] > hist_avg * 1.45) or o["age_min"] > 60:
            trust_level = "medium"
            trust_label = "Media"
        else:
            trust_level = "high"
            trust_label = "Confiable"

        if min_daily_vol > 0 and daily_vol < min_daily_vol:
            continue
        if reliable_only and trust_level == "risk":
            continue

        max_by_budget = math.floor(budget / o["buy_price"]) if o["buy_price"] > 0 else 0
        # Sin profundidad de libro en AODP REST: acotar venta ya a máx. 5 uds (y órdenes publicadas a máx. 20 uds)
        liq_cap = 5 if o["sell_kind"] == "bm_instant" else 20
        max_by_liq = min(liq_cap, max(1, round(daily_vol * 0.25))) if daily_vol > 0 else 1
        rec_qty = min(max_by_budget, max_by_liq)
        demand_capped = max_by_budget > max_by_liq

        trip_investment = rec_qty * o["buy_price"]
        trip_profit = rec_qty * o["net_profit"]

        final_results.append(
            {
                **o,
                "daily_vol": daily_vol,
                "hist_avg_price": hist_avg,
                "hist_avg_profit": hist_avg_profit,
                "hist_avg_roi_pct": hist_avg_roi_pct,
                "hist_available": hist_available,
                "trust_level": trust_level,
                "trust_label": trust_label,
                "warnings": warnings,
                "affordable": True,
                "max_by_budget": max_by_budget,
                "max_by_liq": max_by_liq,
                "demand_capped": demand_capped,
                "recommended_qty": rec_qty,
                "trip_investment": trip_investment,
                "trip_profit": trip_profit,
            }
        )

    trust_order = {"high": 0, "medium": 1, "risk": 2}
    if strategy == "bm_order":
        final_results.sort(
            key=lambda r: (trust_order.get(r["trust_level"], 2), -r["net_profit"], -r["trip_profit"])
        )
    else:
        final_results.sort(
            key=lambda r: (trust_order.get(r["trust_level"], 2), -r["trip_profit"], -r["net_profit"])
        )
    return final_results



def _extract_best_price(rows: list[dict[str, Any]], item_id: str, preferred_city: str | None = None, mode: str = "buy") -> tuple[int | None, str]:
    """Obtiene el menor precio de compra (sell_min) o mayor precio de venta en AODP."""
    matching = [r for r in rows if r.get("item_id") == item_id]
    if preferred_city:
        pref = [r for r in matching if r.get("city") == preferred_city]
        if pref:
            matching = pref

    best_val: int | None = None
    best_city = preferred_city or "Caerleon"
    for r in matching:
        city = str(r.get("city") or "")
        val = _clean_price(r.get("buy_price_max") if city == "Black Market" else r.get("sell_price_min"))
        if val is None:
            continue
        if best_val is None or (mode == "buy" and val < best_val) or (mode == "sell" and val > best_val):
            best_val = val
            best_city = city
    return best_val, best_city


async def get_craftable_family_variants(family_key: str) -> dict[str, Any]:
    """Devuelve todas las variantes crafteables (tier/encantamiento) disponibles para una familia."""
    variants = db.get_recipe_variants(family_key)
    if not variants:
        raise ValueError(f"No hay recetas indexadas para la familia '{family_key}'.")
    tiers = sorted({int(v["tier"]) for v in variants if int(v["tier"]) > 0})
    enchants = sorted({int(v["enchant"]) for v in variants})
    base = next((v for v in variants if int(v["enchant"]) == 0), variants[0])
    return {
        "family_key": family_key,
        "name_es": base.get("name_es") or family_key,
        "name_en": base.get("name_en") or family_key,
        "category": base.get("category") or clients.infer_category(family_key),
        "tiers": tiers,
        "enchants": enchants,
        "variants": [
            {
                "output_id": v["output_id"],
                "tier": int(v["tier"]),
                "enchant": int(v["enchant"]),
                "name_es": v.get("name_es") or v["output_id"],
                "name_en": v.get("name_en") or v["output_id"],
                "amount_crafted": int(v.get("amount_crafted") or 1),
                "focus_cost": int(v.get("focus_cost") or 0),
                "icon_url": icon_url(v["output_id"], 1),
            }
            for v in variants
        ],
    }


async def calculate_crafting(
    recipe_key: str = "bag_t4",
    server: str = "west",
    premium: bool = True,
    rrr_pct: float = 36.7,
    qty: int = 40,
    station_fee_per_100: int = 420,
    use_journals: bool = True,
    output_id: str | None = None,
    quality: int = 1,
) -> dict[str, Any]:
    """Calcula rentabilidad de crafteo/refinado (receta rápida o cualquier UniqueName oficial)."""
    dynamic_rec = db.get_recipe_by_output_id(output_id) if output_id else None
    static_rec = (
        next((r for r in CRAFTING_RECIPES if r["output_id"] == output_id), None)
        if output_id
        else next((r for r in CRAFTING_RECIPES if r["key"] == recipe_key), CRAFTING_RECIPES[0])
    )

    if output_id and not dynamic_rec and not static_rec:
        raise ValueError(f"Receta no encontrada para '{output_id}'.")

    use_dynamic = dynamic_rec is not None
    if use_dynamic:
        assert dynamic_rec is not None
        out_id = dynamic_rec["output_id"]
        out_name = dynamic_rec.get("name_es") or dynamic_rec.get("name_en") or out_id
        raw_ingredients = dynamic_rec["ingredients"]
        amount_crafted = max(1, int(dynamic_rec.get("amount_crafted") or 1))
        focus_cost = max(0, int(dynamic_rec.get("focus_cost") or 0))
        item_value = max(0, int(dynamic_rec.get("item_value") or 0))
        journal_val = static_rec["journal_value"] if static_rec else 0
        target_city_default = (
            static_rec["target_city"]
            if static_rec
            else ("Black Market" if clients.infer_category(dynamic_rec["family_key"]) in {"Armas y Secundarias", "Armaduras", "Bolsas y Capas"} else "Caerleon")
        )
        fallback_out_price = static_rec["fallback_output_price"] if static_rec else 0
        key_out = out_id
    else:
        assert static_rec is not None
        out_id = static_rec["output_id"]
        out_name = static_rec["name"]
        raw_ingredients = static_rec["ingredients"]
        amount_crafted = 1
        focus_cost = static_rec["focus_cost"]
        item_value = 0
        journal_val = static_rec["journal_value"]
        target_city_default = static_rec["target_city"]
        fallback_out_price = static_rec["fallback_output_price"]
        key_out = static_rec["key"]

    names_map = db.get_items_names_map([ing["item_id"] for ing in raw_ingredients])
    ids = [out_id] + [ing["item_id"] for ing in raw_ingredients]
    qualities = [quality] if quality in (1, 2, 3, 4, 5) else [1]
    if 1 not in qualities:
        qualities = [1, quality]
    try:
        rows = await clients.fetch_aodp_prices(server, ids, locations=CITIES, qualities=qualities)
    except Exception:
        rows = []

    qty = max(1, qty)
    rrr = max(0.0, min(0.85, rrr_pct / 100.0))
    raw_mat_cost = 0.0
    returnable_mat_cost = 0.0
    non_returnable_mat_cost = 0.0
    ingredients_out = []
    missing_items: list[str] = []

    mat_rows = [r for r in rows if int(r.get("quality") or 1) == 1] or rows
    for ing in raw_ingredients:
        iid = ing["item_id"]
        meta = names_map.get(iid) or {}
        ing_name = ing.get("name") or meta.get("name_es") or meta.get("name_en") or iid
        is_ret = bool(ing.get("returnable", True))
        live_price, src_city = _extract_best_price(mat_rows, iid, mode="buy")
        fallback_p = int(ing.get("fallback_price") or 0)
        unit_price = live_price if live_price is not None else fallback_p
        if live_price is None:
            missing_items.append(ing_name)
        subtotal = unit_price * int(ing["qty"]) * qty
        raw_mat_cost += subtotal
        if is_ret:
            returnable_mat_cost += subtotal
        else:
            non_returnable_mat_cost += subtotal
        ingredients_out.append(
            {
                "item_id": iid,
                "name": ing_name,
                "qty_per_craft": int(ing["qty"]),
                "qty_total": int(ing["qty"]) * qty,
                "unit_price": unit_price,
                "source_city": src_city if live_price is not None else ("Estimado" if fallback_p else "Sin precio AODP"),
                "is_live": live_price is not None,
                "returnable": is_ret,
                "subtotal": subtotal,
                "icon_url": icon_url(iid, 1),
            }
        )

    out_rows = [r for r in rows if int(r.get("quality") or 1) == qualities[0]] if quality > 1 else mat_rows
    if quality > 1:
        spec_out = [r for r in rows if int(r.get("quality") or 1) == quality]
        if spec_out:
            out_rows = spec_out
    out_live, out_city = _extract_best_price(out_rows, out_id, preferred_city=None, mode="sell")
    output_unit_price = out_live if out_live is not None else fallback_out_price
    if out_live is None:
        missing_items.append(out_name)

    effective_mat_cost = returnable_mat_cost * (1.0 - rrr) + non_returnable_mat_cost
    if use_dynamic:
        nutrition_equiv = float(item_value) if item_value > 0 else float(focus_cost) * 0.15
        station_cost = round((nutrition_equiv * 0.1125) * (station_fee_per_100 / 100.0) * qty)
    else:
        station_cost = round((static_rec["nutrition"] * 0.1125) * (station_fee_per_100 / 100.0) * qty * 10.0)  # type: ignore[index]

    total_cost = round(effective_mat_cost + station_cost)
    produced_qty = qty * amount_crafted
    sell_city_used = out_city if out_live is not None else target_city_default
    tax = calculate_tax_rate(sell_city_used, premium)
    net_revenue = round(output_unit_price * produced_qty * (1.0 - tax))
    journal_bonus = journal_val * qty if use_journals else 0
    net_profit = net_revenue + journal_bonus - total_cost
    margin_pct = round((net_profit / max(1, total_cost)) * 100.0, 1)
    silver_per_focus = round(net_profit / max(1, focus_cost * qty), 1) if focus_cost > 0 else 0.0

    return {
        "recipe": {
            "key": key_out,
            "name": out_name,
            "output_id": out_id,
            "family_key": (dynamic_rec["family_key"] if dynamic_rec else clients.parse_unique_name(out_id)[1]),
            "tier": (dynamic_rec["tier"] if dynamic_rec else clients.parse_unique_name(out_id)[0]),
            "enchant": (dynamic_rec["enchant"] if dynamic_rec else clients.parse_unique_name(out_id)[2]),
            "icon_url": icon_url(out_id, quality),
            "target_city": sell_city_used,
            "output_unit_price": output_unit_price,
            "is_live_output": out_live is not None,
            "amount_crafted": amount_crafted,
            "focus_cost": focus_cost,
        },
        "ingredients": ingredients_out,
        "summary": {
            "qty": qty,
            "produced_qty": produced_qty,
            "amount_crafted": amount_crafted,
            "rrr_pct": rrr_pct,
            "raw_material_cost": round(raw_mat_cost),
            "effective_material_cost": round(effective_mat_cost),
            "station_cost": round(station_cost),
            "total_cost": total_cost,
            "net_revenue": net_revenue,
            "journal_bonus": journal_bonus,
            "net_profit": net_profit,
            "margin_pct": margin_pct,
            "silver_per_focus": silver_per_focus,
            "missing_prices": missing_items,
        },
    }


_MOUNT_TIER_DEFAULTS: dict[int, tuple[int, float, float, int, str]] = {
    3: (1, 0.84, 0.98, 10, "T1_CARROT"),
    4: (2, 0.80, 0.96, 10, "T1_CARROT"),
    5: (3, 0.72, 0.90, 14, "T5_CABBAGE"),
    6: (4, 0.60, 0.80, 18, "T6_POTATO"),
    7: (5, 0.45, 0.66, 22, "T7_CORN"),
    8: (6, 0.30, 0.50, 26, "T8_PUMPKIN"),
}


async def calculate_mount_profit(
    mount_key: str = "swiftclaw_t5",
    server: str = "west",
    premium: bool = True,
    flow: str = "full",
    use_focus: bool = True,
    qty: int = 10,
    station_fee_per_100: int = 400,
    output_id: str | None = None,
) -> dict[str, Any]:
    """Calcula el profit en cría + armado de monturas (atajo rápido o cualquier montura oficial)."""
    dynamic_rec = db.get_recipe_by_output_id(output_id) if output_id else None
    static_m = (
        next((x for x in MOUNT_RECIPES if x["mount_id"] == output_id), None)
        if output_id
        else next((x for x in MOUNT_RECIPES if x["key"] == mount_key), MOUNT_RECIPES[0])
    )
    if output_id and not dynamic_rec and not static_m:
        raise ValueError(f"Montura '{output_id}' no encontrada.")

    if dynamic_rec and not static_m:
        ings = dynamic_rec["ingredients"]
        grown_ing = next((x for x in ings if "_GROWN" in x["item_id"]), None)
        other_ings = [x for x in ings if not grown_ing or x["item_id"] != grown_ing["item_id"]]
        tier = max(3, min(8, int(dynamic_rec.get("tier") or 5)))
        days, off_base, off_focus, food_day, veg_food = _MOUNT_TIER_DEFAULTS.get(tier, _MOUNT_TIER_DEFAULTS[5])

        grown_id = grown_ing["item_id"] if grown_ing else ""
        baby_id = grown_id.replace("_GROWN", "_BABY") if grown_id else ""
        is_carnivore = any(
            tag in grown_id for tag in ("COUGAR", "WOLF", "BEAR", "PANTHER", "SWAMPDRAGON", "BIRD", "MOABIRD", "OWL", "HYENA", "RAPTOR", "LIZARD")
        )
        food_id = f"T{tier}_MEAT" if is_carnivore and tier >= 4 else veg_food

        lookup_ids = [x["item_id"] for x in other_ings] + ([baby_id, grown_id, food_id] if grown_id else [])
        names_map = db.get_items_names_map(lookup_ids)
        has_breeding = bool(grown_id)
        if not has_breeding:
            flow = "saddler"

        m = {
            "key": dynamic_rec["output_id"],
            "name": dynamic_rec.get("name_es") or dynamic_rec.get("name_en") or dynamic_rec["output_id"],
            "mount_id": dynamic_rec["output_id"],
            "has_breeding": has_breeding,
            "baby_id": baby_id,
            "baby_name": (names_map.get(baby_id) or {}).get("name_es") or baby_id,
            "grown_id": grown_id,
            "grown_name": (names_map.get(grown_id) or {}).get("name_es") or grown_id,
            "food_id": food_id,
            "food_name": (names_map.get(food_id) or {}).get("name_es") or food_id,
            "food_per_day": food_day if has_breeding else 0,
            "days": days,
            "offspring_base": off_base,
            "offspring_focus": off_focus,
            "nutrition": max(10.0, round(float(dynamic_rec.get("item_value") or 180) * 0.08, 1)),
            "saddler_mats": [
                {
                    "item_id": x["item_id"],
                    "name": (names_map.get(x["item_id"]) or {}).get("name_es") or x["item_id"],
                    "qty": int(x["qty"]),
                    "fallback_price": 0,
                }
                for x in other_ings
            ],
            "fallbacks": {"baby": 0, "grown": 0, "food": 0, "mount": 0},
        }
    else:
        assert static_m is not None
        m = {**static_m, "has_breeding": True}

    ids = [m["mount_id"]] + [x["item_id"] for x in m["saddler_mats"]]
    if m["has_breeding"]:
        ids += [m["baby_id"], m["grown_id"], m["food_id"]]
    try:
        rows = await clients.fetch_aodp_prices(server, ids, locations=CITIES, qualities=[1])
    except Exception:
        rows = []

    qty = max(1, qty)
    if m["has_breeding"]:
        baby_live, _baby_city = _extract_best_price(rows, m["baby_id"], mode="buy")
        grown_live, _grown_city = _extract_best_price(rows, m["grown_id"], mode="buy")
        food_live, _food_city = _extract_best_price(rows, m["food_id"], mode="buy")
        baby_price = baby_live if baby_live is not None else m["fallbacks"]["baby"]
        grown_price = grown_live if grown_live is not None else m["fallbacks"]["grown"]
        food_price = food_live if food_live is not None else m["fallbacks"]["food"]
    else:
        baby_price = grown_price = food_price = 0

    mount_live, mount_city = _extract_best_price(rows, m["mount_id"], mode="sell")
    mount_sell_price = mount_live if mount_live is not None else m["fallbacks"]["mount"]

    offspring_rate = m["offspring_focus"] if use_focus else m["offspring_base"]
    food_cost_unit = m["food_per_day"] * m["days"] * food_price
    breeding_net_unit = (baby_price * (1.0 - offspring_rate)) + food_cost_unit

    saddler_mats_out = []
    mats_unit_cost = 0.0
    for mat in m["saddler_mats"]:
        live_m, city_m = _extract_best_price(rows, mat["item_id"], mode="buy")
        unit_m = live_m if live_m is not None else mat["fallback_price"]
        mats_unit_cost += unit_m * mat["qty"]
        saddler_mats_out.append(
            {
                "item_id": mat["item_id"],
                "name": mat["name"],
                "qty_total": mat["qty"] * qty,
                "unit_price": unit_m,
                "source_city": city_m if live_m is not None else ("Estimado" if mat["fallback_price"] else "Sin precio AODP"),
                "subtotal": unit_m * mat["qty"] * qty,
                "icon_url": icon_url(mat["item_id"], 1),
            }
        )

    saddler_fee_unit = (m["nutrition"] * 0.1125) * (station_fee_per_100 / 100.0) * 10.0
    if not m["has_breeding"]:
        animal_cost_total = 0
    else:
        animal_cost_total = round((breeding_net_unit if flow == "full" else grown_price) * qty)
    mats_and_fee_total = round((mats_unit_cost + saddler_fee_unit) * qty)
    total_cost = animal_cost_total + mats_and_fee_total

    tax = calculate_tax_rate(mount_city if mount_live else "Caerleon", premium)
    net_revenue = round(mount_sell_price * qty * (1.0 - tax))
    net_profit = net_revenue - total_cost
    roi_pct = round((net_profit / max(1, total_cost)) * 100.0, 1)
    profit_per_day = round(net_profit / m["days"])
    diff_vs_grown = round((grown_price - breeding_net_unit) * qty) if m["has_breeding"] else 0

    return {
        "mount": {
            "key": m["key"],
            "name": m["name"],
            "mount_id": m["mount_id"],
            "mount_icon": icon_url(m["mount_id"], 1),
            "sell_price": mount_sell_price,
            "sell_city": mount_city if mount_live is not None else ("Estimado" if m["fallbacks"]["mount"] else "Sin precio AODP"),
            "days": m["days"],
            "has_breeding": m["has_breeding"],
        },
        "breeding": {
            "baby_id": m["baby_id"],
            "baby_name": m["baby_name"],
            "baby_icon": icon_url(m["baby_id"], 1) if m["baby_id"] else "",
            "baby_price": baby_price,
            "grown_id": m["grown_id"],
            "grown_name": m["grown_name"],
            "grown_icon": icon_url(m["grown_id"], 1) if m["grown_id"] else "",
            "grown_price": grown_price,
            "food_id": m["food_id"],
            "food_name": m["food_name"],
            "food_icon": icon_url(m["food_id"], 1) if m["food_id"] else "",
            "food_qty_total": m["food_per_day"] * m["days"] * qty,
            "food_price": food_price,
            "offspring_rate_pct": round(offspring_rate * 100.0),
            "offspring_savings_total": round(baby_price * offspring_rate * qty),
            "animal_cost_total": animal_cost_total,
            "breeding_unit_cost": round(breeding_net_unit),
            "diff_vs_grown": diff_vs_grown,
        },
        "saddler": {
            "materials": saddler_mats_out,
            "station_fee_total": round(saddler_fee_unit * qty),
        },
        "summary": {
            "flow": flow,
            "qty": qty,
            "total_cost": total_cost,
            "net_revenue": net_revenue,
            "net_profit": net_profit,
            "roi_pct": roi_pct,
            "profit_per_day": profit_per_day,
        },
    }


async def get_gold_overview(server: str = "west", count: int = 48) -> dict[str, Any]:
    """Obtiene histórico del oro y calcula variación respecto al primer punto de la ventana."""
    srv = clients.validate_server(server)
    res = await clients.fetch_aodp_gold(srv, count=count)
    points = sorted(res.get("points") or [], key=lambda p: str(p.get("timestamp", "")))
    current = int(points[-1]["price"]) if points else 0
    first = int(points[0]["price"]) if points else current
    diff_pct = round(((current - first) / first) * 100.0, 2) if first > 0 else 0.0
    return {
        "server": srv,
        "source": res.get("source"),
        "current_price": current,
        "diff_pct": diff_pct,
        "points": points,
    }


async def get_evaluated_watchlist(server: str = "west") -> list[dict[str, Any]]:
    """Evalúa las alertas de la watchlist contra precios de mercado actuales."""
    srv = clients.validate_server(server)
    entries = db.list_watchlist(srv)
    if not entries:
        return []

    item_ids = list({e["item_id"] for e in entries if e["item_id"] != "GOLD"})
    prices = await clients.fetch_aodp_prices(srv, item_ids, locations=CITIES) if item_ids else []
    gold_info = await get_gold_overview(srv, count=12) if any(e["item_id"] == "GOLD" for e in entries) else None

    evaluated: list[dict[str, Any]] = []
    for e in entries:
        current_price: int | None = None
        if e["item_id"] == "GOLD" and gold_info:
            current_price = gold_info["current_price"]
        else:
            city_rows = [r for r in prices if r.get("item_id") == e["item_id"] and r.get("city") == e["city"]]
            if city_rows:
                r = city_rows[0]
                current_price = _clean_price(r.get("buy_price_max") if e["city"] == "Black Market" else r.get("sell_price_min"))

        triggered = False
        if current_price is not None:
            if e["condition"] == "above" and current_price >= e["target_price"]:
                triggered = True
            elif e["condition"] == "below" and current_price <= e["target_price"]:
                triggered = True

        evaluated.append({**e, "current_price": current_price, "triggered": triggered})
    return evaluated


def _classify_event_scale(ev: dict[str, Any]) -> str:
    """Clasifica un evento PvP en solo, small, medium o zvz según participantes."""
    count = int(ev.get("numberOfParticipants") or ev.get("groupMemberCount") or 1)
    if count <= 1:
        return "solo"
    if count <= 7:
        return "small"
    if count <= 20:
        return "medium"
    return "zvz"


def _extract_equipment_slots(killer: dict[str, Any]) -> dict[str, str]:
    """Extrae los IDs de equipo del ganador de un evento PvP."""
    eq = killer.get("Equipment") or {}
    slots = {}
    for slot_name in ("MainHand", "OffHand", "Head", "Armor", "Shoes", "Cape", "Mount"):
        piece = eq.get(slot_name)
        if isinstance(piece, dict) and piece.get("Type"):
            slots[slot_name] = str(piece["Type"])
    return slots


def _aggregate_builds(events: list[dict[str, Any]], content_type: str) -> list[dict[str, Any]]:
    """Agrupa las builds más frecuentes para el tipo de contenido solicitado."""
    buckets: dict[str, dict[str, Any]] = {}
    for ev in events:
        if _classify_event_scale(ev) != content_type:
            continue
        killer = ev.get("Killer") or {}
        slots = _extract_equipment_slots(killer)
        weapon = slots.get("MainHand")
        if not weapon:
            continue
        signature = "|".join(f"{k}:{slots.get(k, '')}" for k in ("MainHand", "OffHand", "Head", "Armor", "Shoes", "Cape"))
        if signature not in buckets:
            buckets[signature] = {
                "weapon_id": weapon,
                "slots": slots,
                "kills": 0,
                "avg_ip": 0.0,
                "ip_sum": 0.0,
                "sample_player": killer.get("Name", "—"),
            }
        b = buckets[signature]
        b["kills"] += 1
        b["ip_sum"] += float(killer.get("AverageItemPower") or 0.0)
        b["avg_ip"] = round(b["ip_sum"] / b["kills"])

    ranked = sorted(buckets.values(), key=lambda x: x["kills"], reverse=True)[:12]
    for b in ranked:
        b.pop("ip_sum", None)
        b["weapon_icon"] = icon_url(b["weapon_id"], 1)
        b["slot_icons"] = {k: icon_url(v, 1) for k, v in b["slots"].items()}
    return ranked


async def get_pvp_builds(server: str = "west", content_type: str = "solo") -> dict[str, Any]:
    """Consulta builds PvP por tamaño de grupo desde Gameinfo con degradación segura."""
    srv = clients.validate_server(server)
    ctype = content_type if content_type in {"solo", "small", "medium", "zvz"} else "solo"

    try:
        events = await clients.fetch_gameinfo_events(srv, limit=51)
        # Si es ZvZ, también consultamos batallas recientes como contexto
        battles_summary: list[dict[str, Any]] = []
        if ctype == "zvz":
            battles = await clients.fetch_gameinfo_battles(srv, limit=10)
            battles_summary = [
                {
                    "id": b.get("id"),
                    "total_kills": b.get("totalKills", 0),
                    "total_fame": b.get("totalFame", 0),
                    "players": len(b.get("players") or {}),
                }
                for b in battles[:5]
            ]

        builds = _aggregate_builds(events, ctype)
        payload = {"builds": builds, "battles": battles_summary}
        if builds:
            db.set_pvp_cache(srv, ctype, payload)
        else:
            cached, _ = db.get_pvp_cache(srv, ctype)
            if cached and cached.get("builds"):
                return {
                    "server": srv,
                    "content_type": ctype,
                    "status": "cached_empty_live",
                    "message": "Pocas muestras recientes en vivo; mostrando últimas builds guardadas.",
                    **cached,
                }

        return {
            "server": srv,
            "content_type": ctype,
            "status": "live",
            "message": None,
            **payload,
        }

    except clients.GameinfoUnavailableError as exc:
        cached, fetched_at = db.get_pvp_cache(srv, ctype)
        if cached and cached.get("builds"):
            return {
                "server": srv,
                "content_type": ctype,
                "status": "stale_cache",
                "cached_at": fetched_at,
                "message": "La API oficial de Gameinfo no responde en este momento; mostrando caché local guardada.",
                **cached,
            }
        return {
            "server": srv,
            "content_type": ctype,
            "status": "unavailable",
            "message": "La API oficial de PvP (Gameinfo) está caída o no responde en este momento y aún no hay datos guardados en caché.",
            "builds": [],
            "battles": [],
            "error_detail": str(exc),
        }
