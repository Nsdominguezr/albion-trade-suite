"""Capa de persistencia local en SQLite para catálogo, caché de precios, oro, alertas y builds."""

from __future__ import annotations

import json
import os
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent.parent


def normalize_search_text(text: str) -> str:
    """Normaliza texto en minúsculas y sin tildes/diacríticos para búsqueda flexible ES/EN."""
    decomposed = unicodedata.normalize("NFD", (text or "").strip().lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _build_search_filter(column: str, query: str) -> tuple[str, list[str], str]:
    """Construye cláusula WHERE por palabras normalizadas y patrón de prefijo."""
    norm_full = " ".join(normalize_search_text(query).split())
    tokens = [t for t in norm_full.split(" ") if t]
    if not tokens:
        return f"{column} LIKE ?", ["%%"], "%"
    clauses = " AND ".join(f"{column} LIKE ?" for _ in tokens)
    params = [f"%{t}%" for t in tokens]
    return clauses, params, f"{norm_full}%"


def get_data_dir() -> Path:
    """Devuelve el directorio de datos locales (configurable vía ALBION_DATA_DIR)."""
    custom = os.environ.get("ALBION_DATA_DIR")
    data_dir = Path(custom) if custom else BASE_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    """Devuelve la ruta del archivo SQLite local."""
    return get_data_dir() / "albion_local.db"


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite con row_factory y cierre seguro."""
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _format_search_norm(unique_name: str, name_es: str, name_en: str, category: str = "") -> str:
    """Construye cadena normalizada ES | EN | ID | palabras clave para búsqueda flexible."""
    u = unique_name.upper()
    tags: list[str] = []
    if category:
        tags.append(normalize_search_text(category))
    if "ARTEFACT" in u or "RUNE" in u or "SOUL" in u or "RELIC" in u or "SHARD" in u:
        tags.append("artefacto artefactos")
    if "MEAL_" in u or "BREAD" in u or "FLOUR" in u or "BUTTER" in u or "MILK" in u or "MEAT" in u or "FISH" in u:
        tags.append("comida alimento")
    if "POTION_" in u or "ALCOHOL" in u or "EXTRACT" in u:
        tags.append("pocion alquimia")
    if "FISHSAUCE" in u:
        tags.append("salsa salsas")
    if "MOUNT" in u:
        tags.append("montura monturas")
    if "TREASURE_" in u:
        tags.append("tesoro tesoros")
    extra = f" | {' '.join(tags)}" if tags else ""
    return f"{normalize_search_text(name_es)} | {normalize_search_text(name_en)} | {unique_name.lower()}{extra}"


def init_db() -> None:
    """Inicializa el esquema de SQLite si no existe y migra search_norm."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS items_catalog (
                unique_name TEXT PRIMARY KEY,
                family_key  TEXT NOT NULL,
                tier        INTEGER NOT NULL,
                enchant     INTEGER NOT NULL,
                name_es     TEXT NOT NULL,
                name_en     TEXT NOT NULL,
                category    TEXT NOT NULL,
                desc_es     TEXT DEFAULT '',
                desc_en     TEXT DEFAULT '',
                search_norm TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_items_family ON items_catalog(family_key);
            CREATE INDEX IF NOT EXISTS idx_items_name_es ON items_catalog(name_es);
            CREATE INDEX IF NOT EXISTS idx_items_name_en ON items_catalog(name_en);

            CREATE TABLE IF NOT EXISTS price_cache (
                cache_key    TEXT PRIMARY KEY,
                server       TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                fetched_at   REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS history_cache (
                cache_key    TEXT PRIMARY KEY,
                server       TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                fetched_at   REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS generic_cache (
                cache_key    TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                fetched_at   REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS gold_history (
                server    TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                price     INTEGER NOT NULL,
                PRIMARY KEY (server, timestamp)
            );

            CREATE TABLE IF NOT EXISTS watchlist (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                server       TEXT NOT NULL,
                item_id      TEXT NOT NULL,
                item_name    TEXT NOT NULL,
                city         TEXT NOT NULL,
                condition    TEXT NOT NULL,
                target_price INTEGER NOT NULL,
                created_at   TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pvp_builds_cache (
                server       TEXT NOT NULL,
                content_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                fetched_at   REAL NOT NULL,
                PRIMARY KEY (server, content_type)
            );

            CREATE TABLE IF NOT EXISTS metadata_kv (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS crafting_recipes (
                output_id        TEXT PRIMARY KEY,
                family_key       TEXT NOT NULL,
                tier             INTEGER NOT NULL,
                enchant          INTEGER NOT NULL,
                amount_crafted   INTEGER NOT NULL DEFAULT 1,
                focus_cost       INTEGER NOT NULL DEFAULT 0,
                crafting_cat     TEXT DEFAULT '',
                weight           REAL NOT NULL DEFAULT 1.0,
                item_value       INTEGER NOT NULL DEFAULT 0,
                ingredients_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_recipes_family ON crafting_recipes(family_key);
            """
        )
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(items_catalog)").fetchall()}
        if "search_norm" not in cols:
            conn.execute("ALTER TABLE items_catalog ADD COLUMN search_norm TEXT DEFAULT ''")
        ver_row = conn.execute("SELECT value FROM metadata_kv WHERE key = 'search_norm_ver'").fetchone()
        if not ver_row or ver_row["value"] != "2":
            all_rows = conn.execute("SELECT unique_name, name_es, name_en, category FROM items_catalog").fetchall()
            if all_rows:
                conn.executemany(
                    "UPDATE items_catalog SET search_norm = ? WHERE unique_name = ?",
                    [(_format_search_norm(r["unique_name"], r["name_es"], r["name_en"], r["category"]), r["unique_name"]) for r in all_rows],
                )
            conn.execute("INSERT OR REPLACE INTO metadata_kv (key, value) VALUES ('search_norm_ver', '2')")
        else:
            missing = conn.execute(
                "SELECT unique_name, name_es, name_en, category FROM items_catalog WHERE search_norm IS NULL OR search_norm = ''"
            ).fetchall()
            if missing:
                conn.executemany(
                    "UPDATE items_catalog SET search_norm = ? WHERE unique_name = ?",
                    [(_format_search_norm(r["unique_name"], r["name_es"], r["name_en"], r["category"]), r["unique_name"]) for r in missing],
                )


def count_catalog_items() -> int:
    """Devuelve cuántos objetos hay indexados en el catálogo local."""
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM items_catalog").fetchone()
        return int(row["cnt"]) if row else 0


def upsert_items_bulk(rows: list[tuple[str, str, int, int, str, str, str, str, str]]) -> None:
    """Inserta o actualiza masivamente objetos en el catálogo calculando search_norm."""
    if not rows:
        return
    enriched = [(*r, _format_search_norm(r[0], r[4], r[5], r[6])) for r in rows]
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO items_catalog
            (unique_name, family_key, tier, enchant, name_es, name_en, category, desc_es, desc_en, search_norm)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            enriched,
        )


def search_families(query: str, limit: int = 25) -> list[dict[str, Any]]:
    """Busca familias de objetos en español o inglés (sin importar tildes o mayúsculas)."""
    where_sql, where_params, prefix_pat = _build_search_filter("search_norm", query)
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT
                family_key,
                MIN(tier) AS min_tier,
                MAX(tier) AS max_tier,
                MIN(enchant) AS min_enchant,
                GROUP_CONCAT(DISTINCT tier) AS tiers_csv,
                GROUP_CONCAT(DISTINCT enchant) AS enchants_csv,
                MAX(CASE WHEN enchant = 0 THEN name_es ELSE '' END) AS sample_es,
                MAX(CASE WHEN enchant = 0 THEN name_en ELSE '' END) AS sample_en,
                MIN(name_es) AS any_es,
                MIN(name_en) AS any_en,
                MAX(category) AS category,
                MIN(CASE WHEN enchant = 0 THEN unique_name ELSE NULL END) AS sample_id,
                MIN(unique_name) AS fallback_id
            FROM items_catalog
            WHERE {where_sql}
            GROUP BY family_key
            ORDER BY
                CASE WHEN MIN(search_norm) LIKE ? OR MIN(search_norm) LIKE ? THEN 0 ELSE 1 END,
                CASE WHEN MAX(tier) > 0 THEN 0 ELSE 1 END,
                LENGTH(COALESCE(NULLIF(MAX(CASE WHEN enchant = 0 THEN name_es ELSE '' END), ''), MIN(name_es))) ASC
            LIMIT ?
            """,
            (*where_params, prefix_pat, f"%| {prefix_pat}", limit),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        tiers = sorted({int(t) for t in (r["tiers_csv"] or "").split(",") if t.isdigit()})
        enchants = sorted({int(e) for e in (r["enchants_csv"] or "").split(",") if e.isdigit()})
        results.append(
            {
                "family_key": r["family_key"],
                "name_es": r["sample_es"] or r["any_es"],
                "name_en": r["sample_en"] or r["any_en"],
                "category": r["category"],
                "tiers": tiers,
                "enchants": enchants,
                "matched_tier": int(r["min_tier"]) if r["min_tier"] is not None else (tiers[0] if tiers else 0),
                "matched_enchant": int(r["min_enchant"]) if r["min_enchant"] is not None else (enchants[0] if enchants else 0),
                "icon_id": r["sample_id"] or r["fallback_id"],
            }
        )
    return results


def get_family_variants(family_key: str) -> list[dict[str, Any]]:
    """Obtiene todas las variantes (tier, encantamiento, nombres) de una familia."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT unique_name, family_key, tier, enchant, name_es, name_en, category, desc_es, desc_en
            FROM items_catalog
            WHERE family_key = ?
            ORDER BY tier ASC, enchant ASC
            """,
            (family_key,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_item_by_unique_name(unique_name: str) -> dict[str, Any] | None:
    """Busca un objeto exacto por su UniqueName."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT unique_name, family_key, tier, enchant, name_es, name_en, category, desc_es, desc_en
            FROM items_catalog
            WHERE unique_name = ?
            """,
            (unique_name,),
        ).fetchone()
    return dict(row) if row else None


def get_cached_json(table: str, cache_key: str, ttl_seconds: int | None) -> Any | None:
    """Lee una entrada de caché si no ha expirado (o cualquier edad si ttl_seconds es None)."""
    if table not in {"price_cache", "history_cache", "generic_cache"}:
        raise ValueError(f"Tabla de caché inválida: {table}")
    now = time.time()
    with get_conn() as conn:
        row = conn.execute(
            f"SELECT payload_json, fetched_at FROM {table} WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    if not row:
        return None
    if ttl_seconds is not None and (now - float(row["fetched_at"])) > ttl_seconds:
        return None
    return json.loads(row["payload_json"])


def set_cached_json(table: str, cache_key: str, payload: Any, server: str | None = None) -> None:
    """Guarda un payload JSON en la tabla de caché indicada."""
    now = time.time()
    serialized = json.dumps(payload)
    with get_conn() as conn:
        if table in {"price_cache", "history_cache"}:
            conn.execute(
                f"INSERT OR REPLACE INTO {table} (cache_key, server, payload_json, fetched_at) VALUES (?, ?, ?, ?)",
                (cache_key, server or "west", serialized, now),
            )
        elif table == "generic_cache":
            conn.execute(
                "INSERT OR REPLACE INTO generic_cache (cache_key, payload_json, fetched_at) VALUES (?, ?, ?)",
                (cache_key, serialized, now),
            )
        else:
            raise ValueError(f"Tabla de caché inválida: {table}")


def get_cached_json_bulk(table: str, cache_keys: list[str], ttl_seconds: int | None) -> dict[str, Any]:
    """Lee múltiples entradas de caché en lotes SQL reduciendo roundtrips a SQLite."""
    if table not in {"price_cache", "history_cache", "generic_cache"}:
        raise ValueError(f"Tabla de caché inválida: {table}")
    if not cache_keys:
        return {}
    now = time.time()
    found: dict[str, Any] = {}
    with get_conn() as conn:
        for idx in range(0, len(cache_keys), 500):
            chunk = cache_keys[idx : idx + 500]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"SELECT cache_key, payload_json, fetched_at FROM {table} WHERE cache_key IN ({placeholders})",
                chunk,
            ).fetchall()
            for row in rows:
                if ttl_seconds is not None and (now - float(row["fetched_at"])) > ttl_seconds:
                    continue
                found[str(row["cache_key"])] = json.loads(row["payload_json"])
    return found


def set_cached_json_bulk(table: str, items: list[tuple[str, Any]], server: str | None = None) -> None:
    """Persiste múltiples entradas de caché en una sola transacción SQLite."""
    if not items:
        return
    now = time.time()
    with get_conn() as conn:
        if table in {"price_cache", "history_cache"}:
            srv = server or "west"
            conn.executemany(
                f"INSERT OR REPLACE INTO {table} (cache_key, server, payload_json, fetched_at) VALUES (?, ?, ?, ?)",
                [(ck, srv, json.dumps(payload), now) for ck, payload in items],
            )
        elif table == "generic_cache":
            conn.executemany(
                "INSERT OR REPLACE INTO generic_cache (cache_key, payload_json, fetched_at) VALUES (?, ?, ?)",
                [(ck, json.dumps(payload), now) for ck, payload in items],
            )
        else:
            raise ValueError(f"Tabla de caché inválida: {table}")


def save_gold_points(server: str, points: list[dict[str, Any]]) -> None:
    """Persiste puntos de cotización de oro en SQLite para conservar histórico local."""
    rows = [
        (server, str(p["timestamp"]), int(p["price"]))
        for p in points
        if p.get("timestamp") and p.get("price") is not None
    ]
    if not rows:
        return
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO gold_history (server, timestamp, price) VALUES (?, ?, ?)",
            rows,
        )


def get_gold_points(server: str, limit: int = 120) -> list[dict[str, Any]]:
    """Lee el histórico de oro guardado localmente para un servidor."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT timestamp, price
            FROM gold_history
            WHERE server = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (server, limit),
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


def list_watchlist(server: str | None = None) -> list[dict[str, Any]]:
    """Lista las alertas configuradas en la watchlist."""
    with get_conn() as conn:
        if server:
            rows = conn.execute(
                "SELECT * FROM watchlist WHERE server = ? ORDER BY id DESC",
                (server,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM watchlist ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_watchlist_item(
    server: str,
    item_id: str,
    item_name: str,
    city: str,
    condition: str,
    target_price: int,
) -> dict[str, Any]:
    """Crea una nueva alerta en la watchlist local."""
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO watchlist (server, item_id, item_name, city, condition, target_price, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (server, item_id, item_name, city, condition, target_price, created_at),
        )
        row = conn.execute("SELECT * FROM watchlist WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def delete_watchlist_item(entry_id: int) -> bool:
    """Elimina una alerta de la watchlist por ID."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM watchlist WHERE id = ?", (entry_id,))
        return cur.rowcount > 0


def get_pvp_cache(server: str, content_type: str) -> tuple[Any | None, float | None]:
    """Obtiene builds PvP cacheadas y su marca de tiempo."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT payload_json, fetched_at FROM pvp_builds_cache WHERE server = ? AND content_type = ?",
            (server, content_type),
        ).fetchone()
    if not row:
        return None, None
    return json.loads(row["payload_json"]), float(row["fetched_at"])


def set_pvp_cache(server: str, content_type: str, payload: Any) -> float:
    """Guarda builds PvP cacheadas en SQLite."""
    now = time.time()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO pvp_builds_cache (server, content_type, payload_json, fetched_at)
            VALUES (?, ?, ?, ?)
            """,
            (server, content_type, json.dumps(payload), now),
        )
    return now


def set_meta(key: str, value: str) -> None:
    """Guarda un par clave/valor de configuración o estado."""
    with get_conn() as conn:
        conn.execute("INSERT OR REPLACE INTO metadata_kv (key, value) VALUES (?, ?)", (key, value))


def get_meta(key: str) -> str | None:
    """Lee un valor de metadata_kv."""
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM metadata_kv WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row else None


def count_crafting_recipes() -> int:
    """Devuelve cuántas recetas de crafteo/refinado están indexadas en SQLite."""
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM crafting_recipes").fetchone()
        return int(row["cnt"]) if row else 0


def upsert_recipes_bulk(rows: list[tuple[str, str, int, int, int, int, str, float, int, str]]) -> None:
    """Inserta o actualiza masivamente recetas oficiales de crafteo y refinado."""
    if not rows:
        return
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO crafting_recipes
            (output_id, family_key, tier, enchant, amount_crafted, focus_cost, crafting_cat, weight, item_value, ingredients_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )


def search_craftable_families(query: str, limit: int = 25) -> list[dict[str, Any]]:
    """Busca familias de objetos crafteables/refinables en español o inglés (sin tildes)."""
    where_sql, where_params, prefix_pat = _build_search_filter("c.search_norm", query)
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT
                r.family_key AS family_key,
                GROUP_CONCAT(DISTINCT r.tier) AS tiers_csv,
                GROUP_CONCAT(DISTINCT r.enchant) AS enchants_csv,
                MAX(CASE WHEN r.enchant = 0 THEN c.name_es ELSE '' END) AS sample_es,
                MAX(CASE WHEN r.enchant = 0 THEN c.name_en ELSE '' END) AS sample_en,
                MAX(c.name_es) AS any_es,
                MAX(c.name_en) AS any_en,
                MAX(c.category) AS category,
                MIN(CASE WHEN r.enchant = 0 THEN r.output_id ELSE NULL END) AS sample_id,
                MIN(r.output_id) AS fallback_id
            FROM crafting_recipes r
            JOIN items_catalog c ON c.unique_name = r.output_id
            WHERE {where_sql}
            GROUP BY r.family_key
            ORDER BY
                CASE WHEN MIN(c.search_norm) LIKE ? OR MIN(c.search_norm) LIKE ? THEN 0 ELSE 1 END,
                LENGTH(COALESCE(NULLIF(MAX(CASE WHEN r.enchant = 0 THEN c.name_es ELSE '' END), ''), MAX(c.name_es))) ASC
            LIMIT ?
            """,
            (*where_params, prefix_pat, f"%| {prefix_pat}", limit),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        tiers = sorted({int(t) for t in (r["tiers_csv"] or "").split(",") if t.isdigit() and int(t) > 0})
        enchants = sorted({int(e) for e in (r["enchants_csv"] or "").split(",") if e.isdigit()})
        results.append(
            {
                "family_key": r["family_key"],
                "name_es": r["sample_es"] or r["any_es"],
                "name_en": r["sample_en"] or r["any_en"],
                "category": r["category"],
                "tiers": tiers,
                "enchants": enchants,
                "icon_id": r["sample_id"] or r["fallback_id"],
            }
        )
    return results


def get_recipe_variants(family_key: str) -> list[dict[str, Any]]:
    """Obtiene todas las variantes crafteables (tier/encantamiento) de una familia."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                r.output_id, r.family_key, r.tier, r.enchant, r.amount_crafted,
                r.focus_cost, r.crafting_cat, r.weight, r.item_value, r.ingredients_json,
                c.name_es, c.name_en, c.category
            FROM crafting_recipes r
            LEFT JOIN items_catalog c ON c.unique_name = r.output_id
            WHERE r.family_key = ?
            ORDER BY r.tier ASC, r.enchant ASC
            """,
            (family_key,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        d = dict(row)
        d["ingredients"] = json.loads(d.pop("ingredients_json", "[]"))
        out.append(d)
    return out


def get_recipe_by_output_id(output_id: str) -> dict[str, Any] | None:
    """Obtiene la receta exacta por UniqueName de salida."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                r.output_id, r.family_key, r.tier, r.enchant, r.amount_crafted,
                r.focus_cost, r.crafting_cat, r.weight, r.item_value, r.ingredients_json,
                c.name_es, c.name_en, c.category
            FROM crafting_recipes r
            LEFT JOIN items_catalog c ON c.unique_name = r.output_id
            WHERE r.output_id = ?
            """,
            (output_id,),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["ingredients"] = json.loads(d.pop("ingredients_json", "[]"))
    return d


def get_items_names_map(item_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Devuelve un mapa unique_name -> metadatos básicos para varios objetos en un solo query."""
    clean = list(dict.fromkeys([i.strip() for i in item_ids if i and i.strip()]))
    if not clean:
        return {}
    placeholders = ",".join("?" for _ in clean)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT unique_name, name_es, name_en, category, tier, enchant FROM items_catalog WHERE unique_name IN ({placeholders})",
            clean,
        ).fetchall()
    return {r["unique_name"]: dict(r) for r in rows}


def get_all_catalog_ids() -> set[str]:
    """Devuelve todos los unique_name presentes en items_catalog."""
    with get_conn() as conn:
        rows = conn.execute("SELECT unique_name FROM items_catalog").fetchall()
    return {r["unique_name"] for r in rows}


def search_craftable_mounts(query: str, limit: int = 25) -> list[dict[str, Any]]:
    """Busca cualquier montura crafteable en español o inglés (sin tildes)."""
    where_sql, where_params, _ = _build_search_filter("c.search_norm", query)
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT r.output_id, r.tier, r.enchant, c.name_es, c.name_en, r.ingredients_json
            FROM crafting_recipes r
            JOIN items_catalog c ON c.unique_name = r.output_id
            WHERE c.category = 'Monturas'
              AND r.output_id LIKE '%MOUNT%'
              AND ({where_sql})
            ORDER BY r.tier ASC, c.name_es ASC
            LIMIT ?
            """,
            (*where_params, limit),
        ).fetchall()
    return [
        {
            "output_id": r["output_id"],
            "tier": int(r["tier"]),
            "enchant": int(r["enchant"]),
            "name_es": r["name_es"],
            "name_en": r["name_en"],
            "has_breeding": "_GROWN" in (r["ingredients_json"] or ""),
        }
        for r in rows
    ]


_ARB_CAT_MAP: dict[str, tuple[str, ...]] = {
    "weapons": ("Armas y Secundarias",),
    "armor": ("Armaduras",),
    "bags": ("Bolsas y Capas",),
    "all": ("Armas y Secundarias", "Armaduras", "Bolsas y Capas"),
}


_ART_MARKERS = ("_AVALON", "_FEY", "_ROYAL", "_HELL", "_MORGANA", "_KEEPER", "_UNDEAD", "_HERETIC")


def _stride_sample(rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Muestrea uniformemente de la A a la Z cuando hay más filas que el límite del slice."""
    if limit <= 0:
        return []
    if len(rows) <= limit:
        return rows
    step = len(rows) / limit
    return [rows[min(len(rows) - 1, int(i * step))] for i in range(limit)]


def _query_arb_tier_slice(
    cat_name: str,
    tier: int,
    ench_cond: str,
    limit: int,
    balance_artifacts: bool = True,
) -> list[dict[str, Any]]:
    if limit <= 0:
        return []
    base_sql = f"""
        SELECT
            r.output_id AS unique_name,
            r.family_key,
            r.tier,
            r.enchant,
            r.weight,
            c.name_es,
            c.name_en,
            c.category
        FROM crafting_recipes r
        JOIN items_catalog c ON c.unique_name = r.output_id
        WHERE c.category = ?
          AND r.tier = ?
          AND {ench_cond}
          AND r.output_id NOT LIKE '%TOOL%'
          AND r.output_id NOT LIKE '%CRYSTAL%'
          AND r.output_id NOT LIKE '%INSIGHT%'
          AND r.output_id NOT LIKE '%GATHERER%'
        ORDER BY r.enchant ASC, r.output_id ASC
    """
    with get_conn() as conn:
        all_rows = [dict(r) for r in conn.execute(base_sql, (cat_name, tier)).fetchall()]

    if len(all_rows) <= limit:
        return all_rows
    if not balance_artifacts or limit >= 80:
        return _stride_sample(all_rows, limit)

    base_rows = [r for r in all_rows if not any(m in r["unique_name"] for m in _ART_MARKERS)]
    art_rows = [r for r in all_rows if any(m in r["unique_name"] for m in _ART_MARKERS)]

    base_lim = min(len(base_rows), max(1, limit // 2))
    art_lim = min(len(art_rows), limit - base_lim)
    if base_lim + art_lim < limit:
        if len(base_rows) > base_lim:
            base_lim = min(len(base_rows), limit - art_lim)
        elif len(art_rows) > art_lim:
            art_lim = min(len(art_rows), limit - base_lim)

    return _stride_sample(base_rows, base_lim) + _stride_sample(art_rows, art_lim)


def _query_arb_category(
    cat_name: str,
    tier: int | None,
    limit: int,
    budget: int = 2_000_000,
    deep_scan: bool = False,
) -> list[dict[str, Any]]:
    if tier is not None:
        tiers = [tier]
        ench_groups = [("r.enchant = 0", 0.35), ("r.enchant = 1", 0.25), ("r.enchant = 2", 0.25), ("r.enchant = 3", 0.15)]
    elif budget < 800_000:
        tiers = [4, 5]
        ench_groups = [("r.enchant = 0", 0.65), ("r.enchant = 1", 0.35)]
    elif deep_scan:
        tiers = [4, 5, 6, 7, 8]
        ench_groups = [("r.enchant = 0", 0.35), ("r.enchant = 1", 0.25), ("r.enchant = 2", 0.25), ("r.enchant = 3", 0.15)]
    elif budget >= 4_000_000:
        tiers = [5, 6, 7, 8]
        ench_groups = [("r.enchant = 0", 0.35), ("r.enchant = 1", 0.25), ("r.enchant = 2", 0.25), ("r.enchant = 3", 0.15)]
    else:
        tiers = [4, 5, 6, 7, 8]
        ench_groups = [("r.enchant = 0", 0.40), ("r.enchant = 1", 0.25), ("r.enchant = 2", 0.20), ("r.enchant = 3", 0.15)]

    per_tier = max(len(ench_groups) * 2, limit // len(tiers))
    merged: list[dict[str, Any]] = []
    for t in tiers:
        tier_items: list[dict[str, Any]] = []
        remaining = per_tier
        for idx, (ench_cond, weight) in enumerate(ench_groups):
            if idx == len(ench_groups) - 1:
                bucket_lim = max(1, remaining)
            else:
                bucket_lim = max(1, int(round(per_tier * weight)))
                remaining = max(0, remaining - bucket_lim)
            tier_items.extend(_query_arb_tier_slice(cat_name, t, ench_cond, bucket_lim))
        merged.extend(tier_items[:per_tier])
    return merged[:limit]


def get_all_gear_candidates(
    category: str = "all",
    tier: int | None = None,
) -> list[dict[str, Any]]:
    """Devuelve el 100% del equipo crafteable T4-T8 (.0-.3) para snapshot completo o filtro específico."""
    cats = _ARB_CAT_MAP.get(category, _ARB_CAT_MAP["all"])
    cat_placeholders = ",".join("?" for _ in cats)
    tier_sql = "AND r.tier = ?" if tier is not None else "AND r.tier BETWEEN 4 AND 8"
    params: list[Any] = list(cats)
    if tier is not None:
        params.append(int(tier))
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT
                r.output_id AS unique_name,
                r.family_key,
                r.tier,
                r.enchant,
                r.weight,
                c.name_es,
                c.name_en,
                c.category
            FROM crafting_recipes r
            JOIN items_catalog c ON c.unique_name = r.output_id
            WHERE c.category IN ({cat_placeholders})
              {tier_sql}
              AND r.enchant <= 3
              AND r.output_id NOT LIKE '%TOOL%'
              AND r.output_id NOT LIKE '%CRYSTAL%'
              AND r.output_id NOT LIKE '%INSIGHT%'
              AND r.output_id NOT LIKE '%GATHERER%'
            ORDER BY r.tier DESC, r.enchant ASC, r.output_id ASC
            """,
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def get_arbitrage_candidates(
    category: str = "all",
    tier: int | None = None,
    limit: int = 450,
    budget: int = 2_000_000,
    deep_scan: bool = False,
) -> list[dict[str, Any]]:
    """Devuelve candidatos de equipo desde SQLite adaptados al capital, categoría y Tier."""
    # Si hay Tier específico, categoría pequeña (bolsas/capas) o categoría única con escaneo profundo, cubrir el 100%
    if tier is not None or category == "bags" or (category != "all" and deep_scan):
        return get_all_gear_candidates(category=category, tier=tier)
    cats = _ARB_CAT_MAP.get(category, _ARB_CAT_MAP["all"])
    eff_limit = max(limit, 2600) if deep_scan else limit
    if len(cats) == 1:
        return _query_arb_category(cats[0], tier, eff_limit, budget=budget, deep_scan=deep_scan)
    per_cat = max(12, eff_limit // len(cats))
    merged: list[dict[str, Any]] = []
    for cat_name in cats:
        merged.extend(_query_arb_category(cat_name, tier, per_cat, budget=budget, deep_scan=deep_scan))
    return merged[:eff_limit]




