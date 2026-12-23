"""Capa de persistencia local en SQLite para catálogo, caché de precios, oro, alertas y builds."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent.parent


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


def init_db() -> None:
    """Inicializa el esquema de SQLite si no existe."""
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
                desc_en     TEXT DEFAULT ''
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
            """
        )


def count_catalog_items() -> int:
    """Devuelve cuántos objetos hay indexados en el catálogo local."""
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM items_catalog").fetchone()
        return int(row["cnt"]) if row else 0


def upsert_items_bulk(rows: list[tuple[str, str, int, int, str, str, str, str, str]]) -> None:
    """Inserta o actualiza masivamente objetos en el catálogo."""
    if not rows:
        return
    with get_conn() as conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO items_catalog
            (unique_name, family_key, tier, enchant, name_es, name_en, category, desc_es, desc_en)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )


def search_families(query: str, limit: int = 25) -> list[dict[str, Any]]:
    """Busca familias de objetos en español o inglés sin exigir escribir tier/encantamiento."""
    q = f"%{query.strip()}%"
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                family_key,
                MIN(tier) AS min_tier,
                MAX(tier) AS max_tier,
                GROUP_CONCAT(DISTINCT tier) AS tiers_csv,
                GROUP_CONCAT(DISTINCT enchant) AS enchants_csv,
                MAX(CASE WHEN enchant = 0 THEN name_es ELSE '' END) AS sample_es,
                MAX(CASE WHEN enchant = 0 THEN name_en ELSE '' END) AS sample_en,
                MAX(name_es) AS any_es,
                MAX(name_en) AS any_en,
                MAX(category) AS category,
                MIN(CASE WHEN enchant = 0 THEN unique_name ELSE NULL END) AS sample_id,
                MIN(unique_name) AS fallback_id
            FROM items_catalog
            WHERE name_es LIKE ? COLLATE NOCASE
               OR name_en LIKE ? COLLATE NOCASE
               OR unique_name LIKE ? COLLATE NOCASE
            GROUP BY family_key
            ORDER BY
                CASE WHEN MIN(name_es) LIKE ? COLLATE NOCASE OR MIN(name_en) LIKE ? COLLATE NOCASE THEN 0 ELSE 1 END,
                LENGTH(COALESCE(NULLIF(MAX(CASE WHEN enchant = 0 THEN name_es ELSE '' END), ''), MAX(name_es))) ASC
            LIMIT ?
            """,
            (q, q, q, f"{query.strip()}%", f"{query.strip()}%", limit),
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


def get_cached_json(table: str, cache_key: str, ttl_seconds: int) -> Any | None:
    """Lee una entrada de caché si no ha expirado."""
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
    if now - float(row["fetched_at"]) > ttl_seconds:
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
