"""Clientes HTTP asíncronos para AODP, ao-bin-dumps, OpenAlbion y Gameinfo."""

from __future__ import annotations

import gc
import json
import re
from typing import Any
from urllib.parse import quote

import httpx

from app import db

AODP_SERVERS: dict[str, str] = {
    "west": "https://west.albion-online-data.com",
    "europe": "https://europe.albion-online-data.com",
    "east": "https://east.albion-online-data.com",
}

GAMEINFO_SERVERS: dict[str, str] = {
    "west": "https://gameinfo.albiononline.com/api/gameinfo",
    "europe": "https://gameinfo-ams.albiononline.com/api/gameinfo",
    "east": "https://gameinfo-sgp.albiononline.com/api/gameinfo",
}

OPENALBION_BASE = "https://api.openalbion.com/api/v3"
AO_BIN_ITEMS_URL = "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/master/formatted/items.json"
RENDER_ITEM_BASE = "https://render.albiononline.com/v1/item"

DEFAULT_HEADERS = {
    "Accept-Encoding": "gzip, deflate, br",
    "Accept": "application/json",
    "User-Agent": "albion-trade-suite/1.0 (local-only)",
}

_UNIQUE_NAME_RE = re.compile(r"^T([1-8])_(.+?)(?:_LEVEL([1-4]))?(?:@([1-4]))?$")
_IGNORED_PREFIXES = ("UNIQUE_UNLOCK_", "VANITY_", "AVATAR_", "QUESTITEM_", "DEBUG_")
_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """Reutiliza un pool HTTP/TLS keep-alive para reducir latencia en peticiones repetidas."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            headers=DEFAULT_HEADERS,
            timeout=12.0,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _http_client


async def close_http_client() -> None:
    """Cierra ordenadamente el pool HTTP al apagar el servidor."""
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


class GameinfoUnavailableError(RuntimeError):
    """Error controlado cuando la API oficial de Gameinfo no responde o falla."""


def validate_server(server: str) -> str:
    """Normaliza y valida la región del servidor (por defecto Américas 'west')."""
    srv = (server or "west").lower().strip()
    return srv if srv in AODP_SERVERS else "west"


def parse_unique_name(unique_name: str) -> tuple[int, str, int]:
    """Extrae (tier, family_key, enchant) desde un UniqueName oficial de Albion."""
    match = _UNIQUE_NAME_RE.match(unique_name)
    if not match:
        return 0, unique_name, 0
    tier = int(match.group(1))
    family_key = match.group(2)
    level_ench = match.group(3)
    at_ench = match.group(4)
    enchant = int(at_ench or level_ench or 0)
    return tier, family_key, enchant


def infer_category(family_key: str) -> str:
    """Asigna una categoría legible en español a partir del identificador base."""
    fk = family_key.upper()
    if "MOUNT" in fk:
        return "Monturas"
    if "FARM_" in fk:
        return "Cría y Granja"
    if fk.startswith("2H_") or fk.startswith("MAIN_") or fk.startswith("OFF_"):
        return "Armas y Secundarias"
    if any(k in fk for k in ("HEAD_", "ARMOR_", "SHOES_")):
        return "Armaduras"
    if any(k in fk for k in ("BAG", "CAPE")):
        return "Bolsas y Capas"
    if any(k in fk for k in ("POTION", "MEAL", "FISH", "ALCOHOL")):
        return "Consumibles"
    if any(k in fk for k in ("ORE", "METALBAR", "FIBER", "CLOTH", "HIDE", "LEATHER", "WOOD", "PLANKS", "ROCK", "STONEBLOCK")):
        return "Recursos y Refinados"
    if "JOURNAL" in fk:
        return "Diarios"
    return "Otros"


def _seed_fallback_catalog() -> None:
    """Catálogo mínimo de respaldo para operar incluso sin conexión en el primer arranque."""
    seeds = [
        ("T4_BAG", "Bolsa del Adepto", "Adept's Bag"),
        ("T5_BAG", "Bolsa del Experto", "Expert's Bag"),
        ("T6_BAG", "Bolsa del Maestro", "Master's Bag"),
        ("T7_BAG", "Bolsa del Gran Maestro", "Grandmaster's Bag"),
        ("T8_BAG", "Bolsa del Anciano", "Elder's Bag"),
        ("T6_2H_AXE_AVALON", "Rompereinos del Maestro", "Master's Realmbreaker"),
        ("T6_2H_AXE_AVALON@2", "Rompereinos del Maestro", "Master's Realmbreaker"),
        ("T6_CAPEITEM_MORGANA", "Capa de Morgana del Maestro", "Master's Morgana Cape"),
        ("T6_CAPEITEM_MORGANA@1", "Capa de Morgana del Maestro", "Master's Morgana Cape"),
        ("T4_MOUNT_HORSE", "Caballo de Montar del Adepto", "Adept's Riding Horse"),
        ("T5_MOUNT_OX", "Buey de Transporte del Experto", "Expert's Transport Ox"),
        ("T5_MOUNT_COUGAR_KEEPER", "Garra Presta", "Swiftclaw"),
        ("T5_MOUNT_ARMORED_HORSE", "Caballo Acorazado del Experto", "Expert's Armored Horse"),
        ("T5_METALBAR", "Lingote de Titanio", "Titanium Steel Bar"),
        ("T5_METALBAR_LEVEL1@1", "Lingote de Titanio", "Titanium Steel Bar"),
        ("T6_POTION_HEAL", "Poción Curativa Mayor", "Major Healing Potion"),
        ("T7_ARMOR_PLATE_ROYAL", "Armadura Real de Gran Maestro", "Grandmaster's Royal Armor"),
    ]
    rows = []
    for uname, name_es, name_en in seeds:
        tier, fk, ench = parse_unique_name(uname)
        rows.append((uname, fk, tier, ench, name_es, name_en, infer_category(fk), "", ""))
    db.upsert_items_bulk(rows)


async def ensure_catalog_loaded(force: bool = False) -> dict[str, Any]:
    """Descarga e indexa `formatted/items.json` en ES-ES y EN-US si el catálogo está vacío."""
    existing = db.count_catalog_items()
    if existing > 100 and not force:
        return {"status": "cached", "count": existing}

    try:
        client = get_http_client()
        resp = await client.get(AO_BIN_ITEMS_URL, timeout=25.0)
        resp.raise_for_status()
        raw_items = resp.json()
    except Exception as exc:
        if existing == 0:
            _seed_fallback_catalog()
            existing = db.count_catalog_items()
        return {"status": "fallback", "count": existing, "error": str(exc)}

    rows: list[tuple[str, str, int, int, str, str, str, str, str]] = []
    for entry in raw_items:
        uname = entry.get("UniqueName")
        names = entry.get("LocalizedNames")
        if not uname or not isinstance(names, dict):
            continue
        if uname.startswith(_IGNORED_PREFIXES):
            continue

        name_es = (names.get("ES-ES") or names.get("EN-US") or "").strip()
        name_en = (names.get("EN-US") or names.get("ES-ES") or "").strip()
        if not name_es and not name_en:
            continue

        tier, family_key, enchant = parse_unique_name(uname)
        if tier == 0:
            continue

        descs = entry.get("LocalizedDescriptions") or {}
        desc_es = (descs.get("ES-ES") or "") if isinstance(descs, dict) else ""
        desc_en = (descs.get("EN-US") or "") if isinstance(descs, dict) else ""
        rows.append((uname, family_key, tier, enchant, name_es, name_en, infer_category(family_key), desc_es, desc_en))

    del raw_items, resp
    gc.collect()
    db.upsert_items_bulk(rows)
    data_file = db.get_data_dir() / "catalog_meta.json"
    data_file.write_text(json.dumps({"count": len(rows)}), encoding="utf-8")
    return {"status": "synced", "count": len(rows)}


def _chunk_item_ids(item_ids: list[str], max_chars: int = 1800) -> list[list[str]]:
    """Agrupa IDs en lotes para no exceder la longitud máxima de URL en AODP."""
    batches: list[list[str]] = []
    current: list[str] = []
    current_len = 0
    for item_id in item_ids:
        add_len = len(item_id) + 1
        if current and current_len + add_len > max_chars:
            batches.append(current)
            current = [item_id]
            current_len = add_len
        else:
            current.append(item_id)
            current_len += add_len
    if current:
        batches.append(current)
    return batches


async def fetch_aodp_prices(
    server: str,
    item_ids: list[str],
    locations: list[str] | None = None,
    qualities: list[int] | None = None,
    ttl_seconds: int = 90,
) -> list[dict[str, Any]]:
    """Consulta precios actuales en AODP usando caché SQLite y peticiones agrupadas con gzip."""
    srv = validate_server(server)
    unique_ids = list(dict.fromkeys([i.strip() for i in item_ids if i.strip()]))
    if not unique_ids:
        return []

    loc_str = ",".join(locations) if locations else ""
    qual_str = ",".join(str(q) for q in qualities) if qualities else ""

    results: list[dict[str, Any]] = []
    missing_ids: list[str] = []

    for item_id in unique_ids:
        ck = f"prices:{srv}:{item_id}:{loc_str}:{qual_str}"
        cached = db.get_cached_json("price_cache", ck, ttl_seconds)
        if cached is not None:
            results.extend(cached)
        else:
            missing_ids.append(item_id)

    if not missing_ids:
        return results

    base = AODP_SERVERS[srv]
    client = get_http_client()
    for batch in _chunk_item_ids(missing_ids):
        encoded_items = ",".join(quote(x, safe="@") for x in batch)
        params: dict[str, str] = {}
        if loc_str:
            params["locations"] = loc_str
        if qual_str:
            params["qualities"] = qual_str
        url = f"{base}/api/v2/stats/prices/{encoded_items}.json"
        resp = await client.get(url, params=params, timeout=12.0)
        resp.raise_for_status()
        payload = resp.json()

        grouped: dict[str, list[dict[str, Any]]] = {x: [] for x in batch}
        for row in payload:
            iid = row.get("item_id")
            if iid in grouped:
                grouped[iid].append(row)
        for iid, rows in grouped.items():
            ck = f"prices:{srv}:{iid}:{loc_str}:{qual_str}"
            db.set_cached_json("price_cache", ck, rows, server=srv)
        results.extend(payload)

    return results


async def fetch_aodp_history(
    server: str,
    item_id: str,
    locations: list[str] | None = None,
    time_scale: int = 24,
    ttl_seconds: int = 900,
) -> list[dict[str, Any]]:
    """Consulta el historial de precios y volumen en AODP."""
    srv = validate_server(server)
    loc_str = ",".join(locations) if locations else ""
    ck = f"history:{srv}:{item_id}:{loc_str}:{time_scale}"
    cached = db.get_cached_json("history_cache", ck, ttl_seconds)
    if cached is not None:
        return cached

    url = f"{AODP_SERVERS[srv]}/api/v2/stats/history/{quote(item_id, safe='@')}.json"
    params: dict[str, str | int] = {"time-scale": time_scale}
    if loc_str:
        params["locations"] = loc_str

    client = get_http_client()
    resp = await client.get(url, params=params, timeout=12.0)
    resp.raise_for_status()
    data = resp.json()

    db.set_cached_json("history_cache", ck, data, server=srv)
    return data


async def fetch_aodp_gold(server: str, count: int = 48, ttl_seconds: int = 300) -> dict[str, Any]:
    """Consulta el precio del oro en AODP y respalda los puntos en SQLite."""
    srv = validate_server(server)
    ck = f"gold:{srv}:{count}"
    cached = db.get_cached_json("generic_cache", ck, ttl_seconds)
    if cached is not None:
        return {"source": "cache", "points": cached}

    url = f"{AODP_SERVERS[srv]}/api/v2/stats/gold.json"
    try:
        client = get_http_client()
        resp = await client.get(url, params={"count": count}, timeout=10.0)
        resp.raise_for_status()
        data = resp.json()
        db.save_gold_points(srv, data)
        db.set_cached_json("generic_cache", ck, data)
        return {"source": "live", "points": data}
    except Exception as exc:
        local_points = db.get_gold_points(srv, limit=count)
        return {"source": "sqlite_fallback", "points": local_points, "error": str(exc)}


async def fetch_openalbion_list(resource: str, tier: int | None = None, ttl_seconds: int = 3600) -> list[dict[str, Any]]:
    """Consulta metadatos/recetas en OpenAlbion con caché larga en SQLite."""
    ck = f"openalbion:{resource}:{tier or 'all'}"
    cached = db.get_cached_json("generic_cache", ck, ttl_seconds)
    if cached is not None:
        return cached

    params = {"tier": tier} if tier else {}
    url = f"{OPENALBION_BASE}/{resource}"
    client = get_http_client()
    resp = await client.get(url, params=params, timeout=10.0)
    resp.raise_for_status()
    raw = resp.json()
    items = raw.get("data", raw) if isinstance(raw, dict) else raw
    db.set_cached_json("generic_cache", ck, items)
    return items


async def fetch_gameinfo_events(server: str, limit: int = 51, offset: int = 0) -> list[dict[str, Any]]:
    """Obtiene eventos recientes de Gameinfo con timeout corto para evitar bloqueos."""
    srv = validate_server(server)
    url = f"{GAMEINFO_SERVERS[srv]}/events"
    try:
        client = get_http_client()
        resp = await client.get(url, params={"limit": limit, "offset": offset}, timeout=5.0)
        if resp.status_code != 200:
            raise GameinfoUnavailableError(f"Gameinfo respondió con estado HTTP {resp.status_code}")
        return resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise GameinfoUnavailableError(f"API de Gameinfo no disponible o sin respuesta: {exc}") from exc


async def fetch_gameinfo_battles(server: str, limit: int = 20) -> list[dict[str, Any]]:
    """Obtiene batallas grandes (ZvZ) recientes de Gameinfo con fallo controlado."""
    srv = validate_server(server)
    url = f"{GAMEINFO_SERVERS[srv]}/battles"
    try:
        client = get_http_client()
        resp = await client.get(url, params={"limit": limit, "sort": "recent"}, timeout=5.0)
        if resp.status_code != 200:
            raise GameinfoUnavailableError(f"Gameinfo battles devolvió HTTP {resp.status_code}")
        return resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise GameinfoUnavailableError(f"API de Gameinfo (battles) no disponible: {exc}") from exc
