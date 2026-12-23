"""Pruebas unitarias y de integración para catálogo bilingüe, impuestos, monturas, crafteo y fallback de Gameinfo."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app import clients, db, services


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Aísla SQLite en un directorio temporal por cada prueba."""
    monkeypatch.setenv("ALBION_DATA_DIR", str(tmp_path))
    db.init_db()
    clients._seed_fallback_catalog()
    return tmp_path


def test_parse_unique_name():
    """Verifica el parseo de UniqueNames estándar, encantados y recursos refinados."""
    assert clients.parse_unique_name("T4_BAG") == (4, "BAG", 0)
    assert clients.parse_unique_name("T6_2H_AXE_AVALON@2") == (6, "2H_AXE_AVALON", 2)
    assert clients.parse_unique_name("T5_METALBAR_LEVEL1@1") == (5, "METALBAR", 1)
    assert clients.parse_unique_name("T5_MOUNT_COUGAR_KEEPER") == (5, "MOUNT_COUGAR_KEEPER", 0)


def test_bilingual_search(isolated_db):
    """Comprueba búsqueda sin tier ni encantamiento tanto en español como en inglés."""
    res_es = db.search_families("Rompereinos")
    assert any(r["family_key"] == "2H_AXE_AVALON" for r in res_es)

    res_en = db.search_families("Realmbreaker")
    assert any(r["family_key"] == "2H_AXE_AVALON" for r in res_en)

    res_mount = db.search_families("Swiftclaw")
    assert any(r["family_key"] == "MOUNT_COUGAR_KEEPER" for r in res_mount)


def test_tax_rates():
    """Verifica impuestos de mercado Premium (4%) y sin Premium (8%) + setup fee."""
    assert services.calculate_tax_rate("Caerleon", premium=True) == pytest.approx(0.065)
    assert services.calculate_tax_rate("Caerleon", premium=False) == pytest.approx(0.105)
    assert services.calculate_tax_rate("Black Market", premium=True) == pytest.approx(0.04)
    assert services.calculate_tax_rate("Black Market", premium=False) == pytest.approx(0.08)


def test_crafting_and_mount_profit_math(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida los cálculos de crafteo y cría + ensillado de monturas sin red externa."""

    async def fake_prices(*_args, **_kwargs):
        return []

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)

    craft = asyncio.run(
        services.calculate_crafting(
            recipe_key="bag_t4",
            server="west",
            premium=True,
            rrr_pct=36.7,
            qty=10,
            station_fee_per_100=400,
            use_journals=True,
        )
    )
    assert craft["summary"]["qty"] == 10
    assert craft["summary"]["journal_bonus"] == 2600
    assert craft["summary"]["total_cost"] > 0

    mount_full = asyncio.run(
        services.calculate_mount_profit(
            mount_key="horse_t4",
            server="west",
            premium=True,
            flow="full",
            use_focus=True,
            qty=5,
            station_fee_per_100=400,
        )
    )
    mount_saddler = asyncio.run(
        services.calculate_mount_profit(
            mount_key="horse_t4",
            server="west",
            premium=True,
            flow="saddler",
            use_focus=True,
            qty=5,
            station_fee_per_100=400,
        )
    )
    assert mount_full["summary"]["profit_per_day"] == round(mount_full["summary"]["net_profit"] / 2)
    assert mount_full["breeding"]["offspring_rate_pct"] == 96
    assert mount_full["summary"]["total_cost"] != mount_saddler["summary"]["total_cost"]


def test_gameinfo_builds_fallback_behavior(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Verifica mensaje limpio cuando Gameinfo cae y uso de caché cuando existe respaldo."""

    async def down_events(*_args, **_kwargs):
        raise clients.GameinfoUnavailableError("504 Gateway Timeout")

    monkeypatch.setattr(clients, "fetch_gameinfo_events", down_events)

    # Caso 1: Sin caché previa -> status 'unavailable' con mensaje claro
    res_empty = asyncio.run(services.get_pvp_builds(server="west", content_type="solo"))
    assert res_empty["status"] == "unavailable"
    assert res_empty["builds"] == []
    assert "caída" in res_empty["message"].lower()

    # Caso 2: Guardamos caché y vuelve a fallar -> status 'stale_cache' devolviendo builds previas
    db.set_pvp_cache(
        "west",
        "solo",
        {"builds": [{"weapon_id": "T6_2H_AXE_AVALON", "kills": 4, "avg_ip": 1350}], "battles": []},
    )
    res_cached = asyncio.run(services.get_pvp_builds(server="west", content_type="solo"))
    assert res_cached["status"] == "stale_cache"
    assert len(res_cached["builds"]) == 1
    assert res_cached["builds"][0]["weapon_id"] == "T6_2H_AXE_AVALON"


def test_watchlist_crud(isolated_db):
    """Comprueba creación, listado y borrado de alertas en SQLite."""
    created = db.add_watchlist_item("west", "T4_BAG", "Bolsa del Adepto", "Black Market", "above", 4500)
    items = db.list_watchlist("west")
    assert len(items) == 1
    assert items[0]["item_id"] == "T4_BAG"
    assert db.delete_watchlist_item(created["id"]) is True
    assert db.list_watchlist("west") == []


def test_fastapi_endpoints(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida rutas HTTP clave de FastAPI incluyendo /api/builds ante caída de Gameinfo."""
    from fastapi.testclient import TestClient
    from app.main import app

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    async def down_events(*_args, **_kwargs):
        raise clients.GameinfoUnavailableError("503 Service Unavailable")

    async def fake_prices(*_args, **_kwargs):
        return []

    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)
    monkeypatch.setattr(clients, "fetch_gameinfo_events", down_events)
    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)

    with TestClient(app) as client:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert "Albion Trade Suite" in r_root.text

        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["default_server"] == "west"

        r_search = client.get("/api/search", params={"q": "Bolsa"})
        assert r_search.status_code == 200
        assert any(x["family_key"] == "BAG" for x in r_search.json()["results"])

        r_builds = client.get("/api/builds", params={"server": "west", "content_type": "small"})
        assert r_builds.status_code == 200
        assert r_builds.json()["status"] == "unavailable"

        r_mount = client.post("/api/mounts/calculate", json={"mount_key": "swiftclaw_t5", "qty": 2})
        assert r_mount.status_code == 200
        assert r_mount.json()["summary"]["qty"] == 2

        r_net = client.get("/api/network-info")
        assert r_net.status_code == 200
        net_json = r_net.json()
        assert net_json["lan_url"].startswith("http://")
        assert "<svg" in net_json["qr_svg"]

        r_manifest = client.get("/static/manifest.json")
        assert r_manifest.status_code == 200
        assert r_manifest.json()["display"] == "standalone"

        r_sw = client.get("/sw.js")
        assert r_sw.status_code == 200


