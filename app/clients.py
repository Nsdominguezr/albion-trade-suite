"""Clientes HTTP asíncronos para AODP, ao-bin-dumps, OpenAlbion y Gameinfo."""

from __future__ import annotations

import asyncio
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
AO_BIN_FULL_ITEMS_URL = "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/master/items.json"
RENDER_ITEM_BASE = "https://render.albiononline.com/v1/item"

DEFAULT_HEADERS = {
    "Accept-Encoding": "gzip, deflate, br",
    "Accept": "application/json",
    "User-Agent": "albion-trade-suite/1.0 (local-only)",
}

_UNIQUE_NAME_RE = re.compile(r"^T([1-8])_(.+?)(?:_LEVEL([1-4]))?(?:@([1-4]))?$")
_IGNORED_PREFIXES = ("UNIQUE_UNLOCK_", "VANITY_", "AVATAR_", "QUESTITEM_", "DEBUG_", "SKIN_")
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
    if any(k in fk for k in ("ARTEFACT", "SHARD", "RELIC", "RUNE", "SOUL")) or fk.startswith("TREASURE_"):
        return "Artefactos y Runas"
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
    if any(k in fk for k in ("POTION", "MEAL", "FISH", "ALCOHOL", "EXTRACT", "FLOUR", "BREAD", "BUTTER", "MILK", "EGG", "MEAT", "BAIT")):
        return "Consumibles"
    if any(k in fk for k in ("ORE", "METALBAR", "FIBER", "CLOTH", "HIDE", "LEATHER", "WOOD", "PLANKS", "ROCK", "STONEBLOCK", "CARROT", "BEAN", "WHEAT", "TURNIP", "CABBAGE", "POTATO", "CORN", "PUMPKIN", "AGARIC", "COMFREY", "BURDOCK", "TEASEL", "FOXGLOVE", "MULLEIN", "YARROW")):
        return "Recursos y Refinados"
    if "JOURNAL" in fk or "LABOURER" in fk:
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
    """Descarga e indexa `formatted/items.json` en ES-ES y EN-US, más recetas oficiales si faltan."""
    existing = db.count_catalog_items()
    schema_v = db.get_meta("catalog_schema")
    if existing > 100 and schema_v == "3" and not force:
        recipes_info = await ensure_recipes_loaded(force=False)
        return {"status": "cached", "count": existing, "recipes": recipes_info}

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
        if uname.startswith(_IGNORED_PREFIXES) or "NONTRADABLE" in uname or "KILLTROPHY" in uname or "_VANITY_" in uname:
            continue

        name_es = (names.get("ES-ES") or names.get("EN-US") or "").strip()
        name_en = (names.get("EN-US") or names.get("ES-ES") or "").strip()
        if not name_es and not name_en:
            continue

        tier, family_key, enchant = parse_unique_name(uname)
        descs = entry.get("LocalizedDescriptions") or {}
        desc_es = (descs.get("ES-ES") or "") if isinstance(descs, dict) else ""
        desc_en = (descs.get("EN-US") or "") if isinstance(descs, dict) else ""
        rows.append((uname, family_key, tier, enchant, name_es, name_en, infer_category(family_key), desc_es, desc_en))

    del raw_items, resp
    gc.collect()
    with db.get_conn() as conn:
        conn.execute("DELETE FROM items_catalog WHERE unique_name LIKE '%_VANITY_%'")
    db.upsert_items_bulk(rows)
    db.set_meta("catalog_schema", "3")
    data_file = db.get_data_dir() / "catalog_meta.json"
    data_file.write_text(json.dumps({"count": len(rows)}), encoding="utf-8")
    recipes_info = await ensure_recipes_loaded(force=force)
    return {"status": "synced", "count": len(rows), "recipes": recipes_info}


def _resolve_recipe_item_id(uname: str, ench: int, catalog_ids: set[str]) -> str:
    """Resuelve el ID compatible con AODP a partir de UniqueName y nivel de encantamiento."""
    if ench > 0:
        cand = f"{uname}@{ench}"
        if not catalog_ids or cand in catalog_ids:
            return cand
    if not catalog_ids or uname in catalog_ids:
        return uname
    for level in (1, 2, 3, 4):
        cand = f"{uname}@{level}"
        if cand in catalog_ids:
            return cand
    return uname


def _pick_primary_crafting_req(cr_raw: Any) -> dict[str, Any] | None:
    """Selecciona la receta estándar principal omitiendo swaps de divisas o tokens opcionales."""
    cr_list = cr_raw if isinstance(cr_raw, list) else [cr_raw]
    valid = [
        c
        for c in cr_list
        if isinstance(c, dict) and str(c.get("@swaptransaction", "")).lower() != "true" and c.get("craftresource")
    ]
    if not valid:
        return None
    for candidate in valid:
        res_list = candidate["craftresource"] if isinstance(candidate["craftresource"], list) else [candidate["craftresource"]]
        if not any("TOKEN" in str(r.get("@uniquename", "")) for r in res_list if isinstance(r, dict)):
            return candidate
    return valid[0]


def extract_crafting_recipes_from_dump(
    raw_items_tree: dict[str, Any], catalog_ids: set[str] | None = None
) -> list[tuple[str, str, int, int, int, int, str, float, int, str]]:
    """Extrae recetas de crafteo/refinado/consumibles/monturas desde el árbol completo items.json."""
    items_root = raw_items_tree.get("items", raw_items_tree)
    cat_ids = catalog_ids if catalog_ids is not None else set()

    explicit_iv: dict[str, int] = {}
    raw_recipes: dict[str, dict[str, Any]] = {}

    for group_vals in items_root.values():
        if not isinstance(group_vals, list):
            continue
        for item in group_vals:
            if not isinstance(item, dict):
                continue
            uname = str(item.get("@uniquename") or "").strip()
            if not uname or uname.startswith(_IGNORED_PREFIXES):
                continue

            if item.get("@itemvalue"):
                try:
                    explicit_iv[uname] = int(float(item["@itemvalue"]))
                except (TypeError, ValueError):
                    pass

            try:
                weight = float(item.get("@weight") or 1.0)
            except (TypeError, ValueError):
                weight = 1.0
            root_ench = int(item.get("@enchantmentlevel") or 0)
            crafting_cat = str(item.get("@craftingcategory") or item.get("@shopsubcategory1") or "")

            variants: list[tuple[int, Any]] = []
            if item.get("craftingrequirements"):
                variants.append((root_ench, item["craftingrequirements"]))

            enchs = item.get("enchantments")
            if isinstance(enchs, dict):
                elist = enchs.get("enchantment", [])
                if isinstance(elist, dict):
                    elist = [elist]
                for eo in elist:
                    if isinstance(eo, dict) and eo.get("craftingrequirements"):
                        variants.append((int(eo.get("@enchantmentlevel") or 0), eo["craftingrequirements"]))

            for elvl, cr_raw in variants:
                chosen = _pick_primary_crafting_req(cr_raw)
                if not chosen:
                    continue
                out_id = _resolve_recipe_item_id(uname, elvl, cat_ids)
                if cat_ids and out_id not in cat_ids:
                    continue
                tier, family_key, parsed_ench = parse_unique_name(out_id)
                if tier == 0:
                    continue

                res_raw = chosen.get("craftresource")
                res_list = res_raw if isinstance(res_raw, list) else [res_raw]
                ingredients: list[dict[str, Any]] = []
                for res in res_list:
                    if not isinstance(res, dict) or not res.get("@uniquename"):
                        continue
                    try:
                        cnt = max(1, int(float(res.get("@count") or 1)))
                    except (TypeError, ValueError):
                        cnt = 1
                    r_ench = int(res.get("@enchantmentlevel") or 0)
                    rid = _resolve_recipe_item_id(str(res["@uniquename"]), r_ench, cat_ids)
                    ingredients.append(
                        {
                            "item_id": rid,
                            "qty": cnt,
                            "returnable": str(res.get("@maxreturnamount", "")) != "0",
                        }
                    )
                if not ingredients or out_id in raw_recipes:
                    continue

                try:
                    amount_crafted = max(1, int(float(chosen.get("@amountcrafted") or 1)))
                except (TypeError, ValueError):
                    amount_crafted = 1
                try:
                    focus_cost = max(0, int(round(float(chosen.get("@craftingfocus") or 0))))
                except (TypeError, ValueError):
                    focus_cost = 0

                raw_recipes[out_id] = {
                    "output_id": out_id,
                    "family_key": family_key,
                    "tier": tier,
                    "enchant": parsed_ench,
                    "amount_crafted": amount_crafted,
                    "focus_cost": focus_cost,
                    "crafting_cat": crafting_cat,
                    "weight": weight,
                    "explicit_iv": explicit_iv.get(out_id, explicit_iv.get(uname, 0)),
                    "ingredients": ingredients,
                }

    # Calcula item_value compuesto (dos pasadas para alcohol/refinados derivados)
    iv_map = dict(explicit_iv)
    for _ in range(2):
        for out_id, rec in raw_recipes.items():
            if iv_map.get(out_id, 0) > 0:
                continue
            total_iv = sum(ing["qty"] * iv_map.get(ing["item_id"], iv_map.get(ing["item_id"].split("@")[0], 0)) for ing in rec["ingredients"])
            if total_iv > 0:
                iv_map[out_id] = max(1, round(total_iv / max(1, rec["amount_crafted"])))

    rows: list[tuple[str, str, int, int, int, int, str, float, int, str]] = []
    for out_id, rec in raw_recipes.items():
        iv_val = rec["explicit_iv"] or iv_map.get(out_id, 0)
        rows.append(
            (
                rec["output_id"],
                rec["family_key"],
                rec["tier"],
                rec["enchant"],
                rec["amount_crafted"],
                rec["focus_cost"],
                rec["crafting_cat"],
                rec["weight"],
                int(iv_val),
                json.dumps(rec["ingredients"]),
            )
        )
    return rows


async def ensure_recipes_loaded(force: bool = False) -> dict[str, Any]:
    """Descarga e indexa todas las recetas oficiales desde ao-bin-dumps/items.json una sola vez."""
    existing = db.count_crafting_recipes()
    if existing > 100 and not force:
        return {"status": "cached", "count": existing}

    try:
        client = get_http_client()
        resp = await client.get(AO_BIN_FULL_ITEMS_URL, timeout=45.0)
        resp.raise_for_status()
        raw_tree = resp.json()
    except Exception as exc:
        return {"status": "unavailable", "count": existing, "error": str(exc)}

    catalog_ids = db.get_all_catalog_ids()
    rows = extract_crafting_recipes_from_dump(raw_tree, catalog_ids=catalog_ids)
    del raw_tree, resp
    gc.collect()
    db.upsert_recipes_bulk(rows)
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


async def _fetch_aodp_batched(
    server: str,
    item_ids: list[str],
    cache_table: str,
    cache_key_fn: Any,
    ttl_seconds: int,
    endpoint_kind: str,
    params: dict[str, Any],
    max_chars: int,
    timeout: float,
    raise_if_all_fail: bool,
    concurrency: int = 4,
    batch_delay_s: float = 0.0,
    progress_cb: Any = None,
) -> list[dict[str, Any]]:
    """Consulta lotes de AODP en paralelo acotado con caché SQLite masiva y respaldo stale."""
    unique_ids = list(dict.fromkeys([i.strip() for i in item_ids if i.strip()]))
    if not unique_ids:
        return []

    keys_by_id = {iid: cache_key_fn(iid) for iid in unique_ids}
    cached_map = db.get_cached_json_bulk(cache_table, list(keys_by_id.values()), ttl_seconds)

    results: list[dict[str, Any]] = []
    missing_ids: list[str] = []
    for item_id in unique_ids:
        cached = cached_map.get(keys_by_id[item_id])
        if cached is not None:
            results.extend(cached)
        else:
            missing_ids.append(item_id)

    if not missing_ids:
        if progress_cb:
            progress_cb(1, 1)
        return results

    base = AODP_SERVERS[server]
    batches = _chunk_item_ids(missing_ids, max_chars=max_chars)
    total_batches = len(batches)
    done_batches = 0
    sem = asyncio.Semaphore(max(1, concurrency))
    if progress_cb:
        progress_cb(0, total_batches)

    async def _run_batch(batch: list[str]) -> tuple[list[dict[str, Any]], Exception | None, bool]:
        nonlocal done_batches
        encoded_items = ",".join(quote(x, safe="@") for x in batch)
        url = f"{base}/api/v2/stats/{endpoint_kind}/{encoded_items}.json"
        try:
            async with sem:
                payload = await _get_json_with_retry(url, params=params, timeout=timeout)
                if batch_delay_s > 0:
                    await asyncio.sleep(batch_delay_s)
        except Exception as exc:
            stale_keys = [keys_by_id[iid] for iid in batch]
            stale_map = db.get_cached_json_bulk(cache_table, stale_keys, None)
            stale_rows: list[dict[str, Any]] = []
            for sk in stale_keys:
                if sk in stale_map:
                    stale_rows.extend(stale_map[sk])
            done_batches += 1
            if progress_cb:
                progress_cb(done_batches, total_batches)
            return stale_rows, exc, bool(stale_map)

        grouped: dict[str, list[dict[str, Any]]] = {x: [] for x in batch}
        for row in payload:
            iid = row.get("item_id")
            if iid not in grouped:
                continue
            if endpoint_kind == "prices" and not (
                row.get("sell_price_min")
                or row.get("sell_price_max")
                or row.get("buy_price_max")
                or row.get("buy_price_min")
            ):
                continue
            grouped[iid].append(row)
        db.set_cached_json_bulk(
            cache_table,
            [(keys_by_id[iid], rows) for iid, rows in grouped.items()],
            server=server,
        )
        done_batches += 1
        if progress_cb:
            progress_cb(done_batches, total_batches)
        return payload, None, False

    batch_outputs = await asyncio.gather(*(_run_batch(b) for b in batches))
    first_exc: Exception | None = None
    any_stale = False
    for rows, exc, used_stale in batch_outputs:
        results.extend(rows)
        if exc is not None and first_exc is None:
            first_exc = exc
        if used_stale:
            any_stale = True

    if raise_if_all_fail and first_exc is not None and not any_stale and not results:
        raise first_exc
    return results


async def fetch_aodp_prices(
    server: str,
    item_ids: list[str],
    locations: list[str] | None = None,
    qualities: list[int] | None = None,
    ttl_seconds: int = 90,
    concurrency: int = 4,
    batch_delay_s: float = 0.0,
    progress_cb: Any = None,
) -> list[dict[str, Any]]:
    """Consulta precios actuales en AODP usando caché SQLite y peticiones agrupadas con gzip."""
    srv = validate_server(server)
    loc_str = ",".join(locations) if locations else ""
    qual_str = ",".join(str(q) for q in qualities) if qualities else ""
    params: dict[str, str] = {}
    if loc_str:
        params["locations"] = loc_str
    if qual_str:
        params["qualities"] = qual_str

    return await _fetch_aodp_batched(
        server=srv,
        item_ids=item_ids,
        cache_table="price_cache",
        cache_key_fn=lambda iid: f"prices:{srv}:{iid}:{loc_str}:{qual_str}",
        ttl_seconds=ttl_seconds,
        endpoint_kind="prices",
        params=params,
        max_chars=1800,
        timeout=12.0,
        raise_if_all_fail=True,
        concurrency=concurrency,
        batch_delay_s=batch_delay_s,
        progress_cb=progress_cb,
    )


async def _get_json_with_retry(url: str, params: dict[str, Any], timeout: float = 12.0) -> Any:
    """Ejecuta GET JSON con reintentos automáticos breves si AODP responde HTTP 429."""
    client = get_http_client()
    for wait_s in (0.8, 1.8):
        resp = await client.get(url, params=params, timeout=timeout)
        if resp.status_code != 429:
            resp.raise_for_status()
            return resp.json()
        await asyncio.sleep(wait_s)
    resp = await client.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


async def fetch_aodp_history_batch(
    server: str,
    item_ids: list[str],
    locations: list[str] | None = None,
    qualities: list[int] | None = None,
    time_scale: int = 24,
    ttl_seconds: int = 3600,
) -> list[dict[str, Any]]:
    """Consulta el historial de volumen/precios en lotes con caché de 1h y protección contra 429."""
    srv = validate_server(server)
    loc_str = ",".join(locations) if locations else ""
    qual_str = ",".join(str(q) for q in qualities) if qualities else ""
    params: dict[str, str | int] = {"time-scale": time_scale}
    if loc_str:
        params["locations"] = loc_str
    if qual_str:
        params["qualities"] = qual_str

    return await _fetch_aodp_batched(
        server=srv,
        item_ids=item_ids,
        cache_table="history_cache",
        cache_key_fn=lambda iid: f"histb:{srv}:{iid}:{loc_str}:{qual_str}:{time_scale}",
        ttl_seconds=ttl_seconds,
        endpoint_kind="history",
        params=params,
        max_chars=1400,
        timeout=14.0,
        raise_if_all_fail=False,
    )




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

    data = await _get_json_with_retry(url, params=params, timeout=12.0)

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
