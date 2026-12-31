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
    """Comprueba búsqueda sin tier ni encantamiento en español/inglés, sin tildes y multipalabra."""
    res_es = db.search_families("Rompereinos")
    assert any(r["family_key"] == "2H_AXE_AVALON" for r in res_es)

    res_en = db.search_families("Realmbreaker")
    assert any(r["family_key"] == "2H_AXE_AVALON" for r in res_en)

    res_mount = db.search_families("Swiftclaw")
    assert any(r["family_key"] == "MOUNT_COUGAR_KEEPER" for r in res_mount)

    # Sin tildes ni mayúsculas + búsqueda por múltiples palabras + artefactos/comidas/salsas/tier 0
    db.upsert_items_bulk([
        ("T4_HEAD_CLOTH_SET2", "HEAD_CLOTH_SET2", 4, 0, "Hábito de clérigo del iniciado", "Adept's Cleric Cowl", "Armaduras", "", ""),
        ("T4_ARMOR_CLOTH_SET2", "ARMOR_CLOTH_SET2", 4, 0, "Túnica de clérigo del iniciado", "Adept's Cleric Robe", "Armaduras", "", ""),
        ("T4_ARTEFACT_2H_BOW_HELL", "ARTEFACT_2H_BOW_HELL", 4, 0, "Puntas de flecha demoníacas del iniciado", "Adept's Demon Arrowheads", "Artefactos y Runas", "", ""),
        ("T1_FISHSAUCE_LEVEL1", "FISHSAUCE", 1, 1, "Salsa de pescado básica", "Basic Fish Sauce", "Consumibles", "", ""),
        ("T8_MEAL_STEW", "MEAL_STEW", 8, 0, "Guiso de ternera", "Beef Stew", "Consumibles", "", ""),
        ("UNIQUE_GVGTOKEN_GENERIC", "UNIQUE_GVGTOKEN_GENERIC", 0, 0, "Energía embotellada", "Siphoned Energy", "Otros", "", ""),
    ])
    assert any(r["family_key"] == "HEAD_CLOTH_SET2" for r in db.search_families("habito"))
    assert any(r["family_key"] == "ARMOR_CLOTH_SET2" for r in db.search_families("tunica"))
    assert any(r["family_key"] == "ARMOR_CLOTH_SET2" for r in db.search_families("tunica clerigo"))
    assert any(r["family_key"] == "POTION_HEAL" for r in db.search_families("pocion"))
    assert any(r["family_key"] == "ARTEFACT_2H_BOW_HELL" for r in db.search_families("artefacto"))
    assert any(r["family_key"] == "FISHSAUCE" for r in db.search_families("salsa"))
    assert any(r["family_key"] == "MEAL_STEW" for r in db.search_families("comida"))
    uniq = [r for r in db.search_families("energia embotellada") if r["family_key"] == "UNIQUE_GVGTOKEN_GENERIC"]
    assert uniq and uniq[0]["tiers"] == [0]


def test_tax_rates():
    """Verifica impuestos de mercado Premium (4%) y sin Premium (8%) + setup fee."""
    assert services.calculate_tax_rate("Caerleon", premium=True) == pytest.approx(0.065)
    assert services.calculate_tax_rate("Caerleon", premium=False) == pytest.approx(0.105)
    assert services.calculate_tax_rate("Black Market", premium=True) == pytest.approx(0.04)
    assert services.calculate_tax_rate("Black Market", premium=False) == pytest.approx(0.08)
    assert services.calculate_tax_rate("Black Market", premium=True, is_sell_order=True) == pytest.approx(0.065)
    assert services.calculate_tax_rate("Black Market", premium=False, is_sell_order=True) == pytest.approx(0.105)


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


def test_dynamic_crafting_recipes_extraction_and_math(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida extracción desde items.json (encantados, artefactos no retornables, múltiplos) y API."""
    import json
    from fastapi.testclient import TestClient
    from app.main import app

    db.upsert_items_bulk([
        ("T4_PLANKS", "PLANKS", 4, 0, "Tablones T4", "T4 Planks", "Recursos y Refinados", "", ""),
        ("T4_PLANKS_LEVEL2@2", "PLANKS", 4, 2, "Tablones T4.2", "T4.2 Planks", "Recursos y Refinados", "", ""),
        ("T4_ARTEFACT_2H_LONGBOW_UNDEAD", "ARTEFACT_2H_LONGBOW_UNDEAD", 4, 0, "Artefacto Arco", "Bow Artefact", "Otros", "", ""),
        ("T4_2H_LONGBOW_UNDEAD", "2H_LONGBOW_UNDEAD", 4, 0, "Arco Susurrante T4", "Whispering Bow", "Armas y Secundarias", "", ""),
        ("T4_2H_LONGBOW_UNDEAD@2", "2H_LONGBOW_UNDEAD", 4, 2, "Arco Susurrante T4.2", "Whispering Bow", "Armas y Secundarias", "", ""),
        ("T6_FOXGLOVE", "FOXGLOVE", 6, 0, "Dedalera T6", "Foxglove", "Recursos y Refinados", "", ""),
    ])

    sample_dump = {
        "items": {
            "simpleitem": [
                {"@uniquename": "T4_PLANKS", "@itemvalue": "16"},
                {"@uniquename": "T4_PLANKS_LEVEL2", "@enchantmentlevel": "2", "@itemvalue": "64"},
                {"@uniquename": "T4_ARTEFACT_2H_LONGBOW_UNDEAD", "@itemvalue": "100"},
                {"@uniquename": "T6_FOXGLOVE", "@itemvalue": "40"},
            ],
            "weapon": [
                {
                    "@uniquename": "T4_2H_LONGBOW_UNDEAD",
                    "@weight": "6.8",
                    "craftingrequirements": {
                        "@craftingfocus": "1715",
                        "craftresource": [
                            {"@uniquename": "T4_PLANKS", "@count": "32"},
                            {"@uniquename": "T4_ARTEFACT_2H_LONGBOW_UNDEAD", "@count": "1", "@maxreturnamount": "0"},
                        ],
                    },
                    "enchantments": {
                        "enchantment": [
                            {
                                "@enchantmentlevel": "2",
                                "craftingrequirements": {
                                    "@craftingfocus": "4500",
                                    "craftresource": [
                                        {"@uniquename": "T4_PLANKS_LEVEL2", "@enchantmentlevel": "2", "@count": "32"},
                                        {"@uniquename": "T4_ARTEFACT_2H_LONGBOW_UNDEAD", "@count": "1", "@maxreturnamount": "0"},
                                    ],
                                },
                            }
                        ]
                    },
                }
            ],
            "consumableitem": [
                {
                    "@uniquename": "T6_POTION_HEAL",
                    "@weight": "0.87",
                    "craftingrequirements": {
                        "@amountcrafted": "5",
                        "@craftingfocus": "768",
                        "craftresource": [{"@uniquename": "T6_FOXGLOVE", "@count": "72"}],
                    },
                }
            ],
        }
    }

    rows = clients.extract_crafting_recipes_from_dump(sample_dump, catalog_ids=db.get_all_catalog_ids())
    db.upsert_recipes_bulk(rows)
    assert db.count_crafting_recipes() == 3

    bow_e2 = db.get_recipe_by_output_id("T4_2H_LONGBOW_UNDEAD@2")
    assert bow_e2 is not None
    assert bow_e2["ingredients"][0]["item_id"] == "T4_PLANKS_LEVEL2@2"
    assert bow_e2["ingredients"][0]["returnable"] is True
    assert bow_e2["ingredients"][1]["returnable"] is False

    async def fake_prices(_server, _ids, **_kwargs):
        return [
            {"item_id": "T4_PLANKS_LEVEL2@2", "city": "Lymhurst", "quality": 1, "sell_price_min": 1000, "buy_price_max": 0},
            {"item_id": "T4_ARTEFACT_2H_LONGBOW_UNDEAD", "city": "Caerleon", "quality": 1, "sell_price_min": 50000, "buy_price_max": 0},
            {"item_id": "T4_2H_LONGBOW_UNDEAD@2", "city": "Black Market", "quality": 1, "sell_price_min": 0, "buy_price_max": 95000},
            {"item_id": "T6_FOXGLOVE", "city": "Bridgewatch", "quality": 1, "sell_price_min": 100, "buy_price_max": 0},
            {"item_id": "T6_POTION_HEAL", "city": "Caerleon", "quality": 1, "sell_price_min": 3000, "buy_price_max": 0},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    res_bow = asyncio.run(
        services.calculate_crafting(
            output_id="T4_2H_LONGBOW_UNDEAD@2",
            server="west",
            premium=True,
            rrr_pct=50.0,
            qty=2,
            station_fee_per_100=0,
            use_journals=False,
        )
    )
    # 2 * (32*1000) = 64000 retornable -> 32000 con 50% RRR; artefacto 2*50000 = 100000 NO retornable
    assert res_bow["summary"]["effective_material_cost"] == 132000
    assert res_bow["summary"]["produced_qty"] == 2

    res_pot = asyncio.run(
        services.calculate_crafting(
            output_id="T6_POTION_HEAL",
            server="west",
            premium=True,
            rrr_pct=0.0,
            qty=4,
            station_fee_per_100=0,
            use_journals=False,
        )
    )
    assert res_pot["summary"]["produced_qty"] == 20

    with TestClient(app) as client:
        sr = client.get("/api/crafting/search", params={"q": "Susurrante"})
        assert sr.status_code == 200
        assert any(r["family_key"] == "2H_LONGBOW_UNDEAD" for r in sr.json()["results"])

        vr = client.get("/api/crafting/variants/2H_LONGBOW_UNDEAD")
        assert vr.status_code == 200
        assert vr.json()["enchants"] == [0, 2]

        cr = client.post("/api/crafting/calculate", json={"output_id": "T4_2H_LONGBOW_UNDEAD@2", "qty": 1, "rrr_pct": 36.7})
        assert cr.status_code == 200
        assert cr.json()["recipe"]["output_id"] == "T4_2H_LONGBOW_UNDEAD@2"


def test_dynamic_mount_search_and_calculation(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida búsqueda de monturas oficiales y cálculo dinámico con cría y materiales."""
    import json
    from fastapi.testclient import TestClient
    from app.main import app

    db.upsert_items_bulk([
        ("T6_MOUNT_DIREWOLF", "MOUNT_DIREWOLF", 6, 0, "Lobo Terrible", "Direwolf", "Monturas", "", ""),
        ("T6_FARM_WOLF_GROWN", "FARM_WOLF_GROWN", 6, 0, "Lobo Adulto", "Grown Direwolf", "Cría y Granja", "", ""),
        ("T6_FARM_WOLF_BABY", "FARM_WOLF_BABY", 6, 0, "Cría de Lobo", "Direwolf Pup", "Cría y Granja", "", ""),
        ("T6_MEAT", "MEAT", 6, 0, "Carne T6", "T6 Meat", "Recursos y Refinados", "", ""),
        ("T6_LEATHER", "LEATHER", 6, 0, "Cuero T6", "T6 Leather", "Recursos y Refinados", "", ""),
    ])
    db.upsert_recipes_bulk([
        (
            "T6_MOUNT_DIREWOLF",
            "MOUNT_DIREWOLF",
            6,
            0,
            1,
            1800,
            "saddler",
            25.0,
            300,
            json.dumps([
                {"item_id": "T6_FARM_WOLF_GROWN", "qty": 1, "returnable": False},
                {"item_id": "T6_LEATHER", "qty": 20, "returnable": True},
            ]),
        )
    ])

    async def fake_prices(_server, _ids, **_kwargs):
        return [
            {"item_id": "T6_MOUNT_DIREWOLF", "city": "Lymhurst", "quality": 1, "sell_price_min": 350000, "buy_price_max": 0},
            {"item_id": "T6_FARM_WOLF_GROWN", "city": "Lymhurst", "quality": 1, "sell_price_min": 210000, "buy_price_max": 0},
            {"item_id": "T6_FARM_WOLF_BABY", "city": "Lymhurst", "quality": 1, "sell_price_min": 180000, "buy_price_max": 0},
            {"item_id": "T6_MEAT", "city": "Lymhurst", "quality": 1, "sell_price_min": 500, "buy_price_max": 0},
            {"item_id": "T6_LEATHER", "city": "Martlock", "quality": 1, "sell_price_min": 2500, "buy_price_max": 0},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    with TestClient(app) as client:
        ms = client.get("/api/mounts/search", params={"q": "Lobo"})
        assert ms.status_code == 200
        assert ms.json()["results"][0]["output_id"] == "T6_MOUNT_DIREWOLF"
        assert ms.json()["results"][0]["has_breeding"] is True

        mc = client.post("/api/mounts/calculate", json={"output_id": "T6_MOUNT_DIREWOLF", "qty": 2, "flow": "full"})
        assert mc.status_code == 200
        assert mc.json()["mount"]["mount_id"] == "T6_MOUNT_DIREWOLF"
        assert mc.json()["mount"]["has_breeding"] is True
        assert mc.json()["summary"]["total_cost"] > 0


def test_arbitrage_v2_reliability_and_math(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida no-cruce de calidades, setup fee en buy_order, detección de anomalías 7d y lotes."""
    import json
    from datetime import datetime, timedelta, timezone
    from fastapi.testclient import TestClient
    from app.main import app

    db.upsert_items_bulk([
        ("T4_2H_BOW", "2H_BOW", 4, 0, "Arco del iniciado", "Adept's Bow", "Armas y Secundarias", "", ""),
        ("T5_ARMOR_CLOTH_SET2", "ARMOR_CLOTH_SET2", 5, 0, "Túnica de clérigo del experto", "Expert's Cleric Robe", "Armaduras", "", ""),
    ])
    db.upsert_recipes_bulk([
        ("T4_2H_BOW", "2H_BOW", 4, 0, 1, 1715, "bow", 6.8, 128, json.dumps([{"item_id": "T4_PLANKS", "qty": 32, "returnable": True}])),
        ("T5_ARMOR_CLOTH_SET2", "ARMOR_CLOTH_SET2", 5, 0, 1, 900, "cloth", 4.5, 256, json.dumps([{"item_id": "T5_CLOTH", "qty": 16, "returnable": True}])),
    ])

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    yest_iso = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    old_iso = (datetime.now(timezone.utc) - timedelta(days=15)).strftime("%Y-%m-%dT%H:%M:%SZ")

    async def fake_prices(_server, _ids, **_kwargs):
        return [
            # T4_2H_BOW Q1: válida y rentable (Lymhurst 10k -> BM 18k)
            {"item_id": "T4_2H_BOW", "city": "Lymhurst", "quality": 1, "sell_price_min": 10000, "sell_price_min_date": now_iso, "buy_price_max": 8000, "buy_price_max_date": now_iso},
            {"item_id": "T4_2H_BOW", "city": "Black Market", "quality": 1, "sell_price_min": 0, "buy_price_max": 18000, "buy_price_max_date": now_iso},
            # T4_2H_BOW Q3: solo existe en BM Q3, NO en Lymhurst Q3 -> jamás debe emparejar Q1 con Q3!
            {"item_id": "T4_2H_BOW", "city": "Black Market", "quality": 3, "sell_price_min": 0, "buy_price_max": 50000, "buy_price_max_date": now_iso},
            # T5_ARMOR_CLOTH_SET2 Q1: trampa (BM 90k vs media 7d 20k = 4.5x -> Precaución)
            {"item_id": "T5_ARMOR_CLOTH_SET2", "city": "Martlock", "quality": 1, "sell_price_min": 15000, "sell_price_min_date": now_iso, "buy_price_max": 12000, "buy_price_max_date": now_iso},
            {"item_id": "T5_ARMOR_CLOTH_SET2", "city": "Black Market", "quality": 1, "sell_price_min": 0, "buy_price_max": 90000, "buy_price_max_date": now_iso},
        ]

    async def fake_hist(*_args, **_kwargs):
        return [
            {"item_id": "T4_2H_BOW", "quality": 1, "location": "Black Market", "data": [{"item_count": 280, "avg_price": 17500, "timestamp": yest_iso}, {"item_count": 999, "avg_price": 5000, "timestamp": old_iso}]},
            {"item_id": "T5_ARMOR_CLOTH_SET2", "quality": 1, "location": "Black Market", "data": [{"item_count": 70, "avg_price": 20000, "timestamp": yest_iso}]},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)
    monkeypatch.setattr(clients, "fetch_aodp_history_batch", fake_hist)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    res = asyncio.run(services.scan_arbitrage(server="west", strategy="bm_instant", budget=500000))
    # Solo deben existir Q1 (jamás Q3 sin contraparte Q3)
    assert all(r["quality"] == 1 for r in res)
    bow = next(r for r in res if r["unique_name"] == "T4_2H_BOW")
    robe = next(r for r in res if r["unique_name"] == "T5_ARMOR_CLOTH_SET2")

    # 280 ventas en últimos 7 días -> 40.0/día -> 25% = 10, pero en venta ya (bm_instant) se acota a máx. 5 uds por falta de profundidad de libro
    assert bow["daily_vol"] == 40.0
    assert bow["trust_level"] == "high"
    assert bow["recommended_qty"] == 5
    assert bow["demand_capped"] is True
    assert bow["net_profit"] == round(18000 * 0.96) - 10000
    assert bow["hist_avg_profit"] == round(17500 * 0.96) - 10000

    # Trampa (90k vs media 20k) -> trust_level == "risk"
    assert robe["trust_level"] == "risk"
    assert any("media" in w.lower() for w in robe["warnings"])

    # Con capital pequeño (12,000 s) oculta la túnica de 15,000 s y adapta lote a 1 arco
    res_low = asyncio.run(services.scan_arbitrage(server="west", strategy="bm_instant", budget=12000))
    assert [r["unique_name"] for r in res_low] == ["T4_2H_BOW"]
    assert res_low[0]["recommended_qty"] == 1
    assert res_low[0]["demand_capped"] is False

    # Adaptación de Tiers según capital en get_arbitrage_candidates
    assert all(c["tier"] in (4, 5) for c in db.get_arbitrage_candidates(budget=300_000))
    high_cands = db.get_arbitrage_candidates(budget=5_000_000)
    assert all(c["tier"] in (5, 6, 7, 8) for c in high_cands) and not any(c["tier"] == 4 for c in high_cands)

    # Con reliable_only=True la trampa desaparece y con buy_mode='buy_order' suma +2.5% setup fee
    with TestClient(app) as client:
        r_api = client.get("/api/arbitrage", params={"strategy": "bm_instant", "buy_mode": "buy_order", "reliable_only": True})
        assert r_api.status_code == 200
        items = r_api.json()["results"]
        assert len(items) == 1
        assert items[0]["unique_name"] == "T4_2H_BOW"
        assert items[0]["buy_price"] == round(8001 * 1.025)


def test_bm_order_t8_q4_and_cushion(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida modo Publicar en BM (bm_order), Tier 8, Calidad 4 Excelente, Aguanta % y tope realista de lotes."""
    import json
    from datetime import datetime, timedelta, timezone
    from fastapi.testclient import TestClient
    from app.main import app

    db.upsert_items_bulk([
        ("T8_ARMOR_CLOTH_SET1@1", "ARMOR_CLOTH_SET1", 8, 1, "Túnica de mago del anciano", "Elder's Scholar Robe", "Armaduras", "", ""),
    ])
    db.upsert_recipes_bulk([
        ("T8_ARMOR_CLOTH_SET1@1", "ARMOR_CLOTH_SET1", 8, 1, 1, 1200, "cloth", 5.0, 512, json.dumps([{"item_id": "T8_CLOTH_LEVEL1@1", "qty": 16, "returnable": True}])),
    ])

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    bm_2h_iso = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    async def fake_prices(_server, _ids, **_kwargs):
        return [
            # Q4 Excelente: Thetford 599,994 -> BM sell_min 1,200,001 (publicar a 1,200,000) y buy_max 900,000
            {"item_id": "T8_ARMOR_CLOTH_SET1@1", "city": "Thetford", "quality": 4, "sell_price_min": 599994, "sell_price_min_date": now_iso, "buy_price_max": 0, "buy_price_max_date": now_iso},
            {"item_id": "T8_ARMOR_CLOTH_SET1@1", "city": "Black Market", "quality": 4, "sell_price_min": 1200001, "sell_price_min_date": bm_2h_iso, "buy_price_max": 900000, "buy_price_max_date": bm_2h_iso},
        ]

    async def fake_hist(*_args, **_kwargs):
        return [
            # 1540 ventas en 7 días = 220/día -> bm_order cap 20 uds, bm_instant cap 5 uds
            {"item_id": "T8_ARMOR_CLOTH_SET1@1", "quality": 4, "location": "Black Market", "data": [{"item_count": 1540, "avg_price": 1150000, "timestamp": now_iso}]},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)
    monkeypatch.setattr(clients, "fetch_aodp_history_batch", fake_hist)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    res = asyncio.run(
        services.scan_arbitrage(
            server="west",
            strategy="bm_order",
            max_age_minutes=720,
            budget=20_000_000,
            deep_scan=True,
        )
    )
    assert len(res) == 1
    item = res[0]
    assert item["unique_name"] == "T8_ARMOR_CLOTH_SET1@1"
    assert item["quality"] == 4
    assert item["quality_label"] == "Excelente"
    assert item["sell_kind"] == "bm_order"
    assert item["sell_price"] == 1_200_000
    assert item["tax_pct"] == pytest.approx(6.5)
    assert item["net_profit"] == round(1_200_000 * 0.935) - 599_994
    assert item["hist_avg_profit"] == round(1_150_000 * 0.935) - 599_994
    assert item["cushion_pct"] == pytest.approx(46.5, abs=0.2)
    assert item["freshness_label"] == "Probable"
    assert item["recommended_qty"] == 20

    res_inst = asyncio.run(
        services.scan_arbitrage(
            server="west",
            strategy="bm_instant",
            max_age_minutes=720,
            budget=20_000_000,
            deep_scan=True,
        )
    )
    assert len(res_inst) == 1
    assert res_inst[0]["recommended_qty"] == 5

    with TestClient(app) as client:
        r_api = client.get("/api/arbitrage", params={"strategy": "bm_order", "max_age": 720, "deep_scan": True})
        assert r_api.status_code == 200
        payload = r_api.json()
        assert payload["deep_scan"] is True
        assert payload["results"][0]["sell_kind"] == "bm_order"


def test_full_catalog_snapshot_and_bulk_cache(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Valida caché SQLite masiva, snapshot completo en segundo plano y lectura sin re-consultar precios."""
    import json
    from datetime import datetime, timezone
    from fastapi.testclient import TestClient
    from app.main import app

    services._SNAPSHOT_JOBS.clear()
    services._SNAPSHOT_TASKS.clear()

    db.set_cached_json_bulk(
        "price_cache",
        [("k1", [{"p": 100}]), ("k2", [{"p": 200}])],
        server="west",
    )
    bulk = db.get_cached_json_bulk("price_cache", ["k1", "k2", "k_missing"], ttl_seconds=60)
    assert bulk == {"k1": [{"p": 100}], "k2": [{"p": 200}]}

    db.upsert_items_bulk([
        ("T8_SHOES_PLATE_UNDEAD@1", "SHOES_PLATE_UNDEAD", 8, 1, "Botas de guardatumbas del anciano", "Elder's Graveguard Boots", "Armaduras", "", ""),
    ])
    db.upsert_recipes_bulk([
        ("T8_SHOES_PLATE_UNDEAD@1", "SHOES_PLATE_UNDEAD", 8, 1, 1, 900, "plate", 4.5, 256, json.dumps([{"item_id": "T8_METALBAR_LEVEL1@1", "qty": 8, "returnable": True}])),
    ])
    all_gear = db.get_all_gear_candidates(category="armor", tier=8)
    assert any(x["unique_name"] == "T8_SHOES_PLATE_UNDEAD@1" for x in all_gear)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    fetch_calls = {"prices": 0}

    async def fake_aodp_get(url: str, params: dict, timeout: float = 12.0):
        if "/prices/" in url:
            fetch_calls["prices"] += 1
            return [
                {"item_id": "T8_SHOES_PLATE_UNDEAD@1", "city": "Thetford", "quality": 1, "sell_price_min": 378896, "sell_price_min_date": now_iso, "buy_price_max": 0, "buy_price_max_date": now_iso},
                {"item_id": "T8_SHOES_PLATE_UNDEAD@1", "city": "Black Market", "quality": 1, "sell_price_min": 674977, "sell_price_min_date": now_iso, "buy_price_max": 500000, "buy_price_max_date": now_iso},
            ]
        return [
            {"item_id": "T8_SHOES_PLATE_UNDEAD@1", "quality": 1, "location": "Black Market", "data": [{"item_count": 35, "avg_price": 650000, "timestamp": now_iso}]},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "_get_json_with_retry", fake_aodp_get)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    with TestClient(app) as client:
        r_start = client.post("/api/arbitrage/snapshot", params={"server": "west"})
        assert r_start.status_code == 200
        # Esperamos brevemente a que termine la tarea en background en TestClient
        import time
        for _ in range(30):
            st = client.get("/api/arbitrage/snapshot/status", params={"server": "west"}).json()
            if not st["running"]:
                break
            time.sleep(0.05)
        assert st["active"] is True
        assert st["total_items"] >= 1
        calls_after_snapshot = fetch_calls["prices"]
        assert calls_after_snapshot >= 1

        # Consultar /api/arbitrage con snapshot activo NO debe volver a consultar precios a AODP
        r_arb = client.get("/api/arbitrage", params={"server": "west", "strategy": "bm_order", "budget": 2000000})
        assert r_arb.status_code == 200
        body = r_arb.json()
        assert body["snapshot"]["active"] is True
        assert fetch_calls["prices"] == calls_after_snapshot
        assert any(r["unique_name"] == "T8_SHOES_PLATE_UNDEAD@1" for r in body["results"])


def test_arbitrage_candidate_enchant_and_az_diversity(isolated_db):
    """Verifica que get_arbitrage_candidates cubra .0-.3 y A-Z sin quedar atrapado en .1 alfabético."""
    import json

    items_cat = []
    recipes = []
    # Poblamos 30 armas T7 por cada encantamiento (A..Z) para forzar recorte y verificar cobertura .0-.3 + A-Z
    letters = [chr(ord("A") + i) for i in range(26)] + ["ZA", "ZB", "ZC", "ZD"]
    for ench in (0, 1, 2, 3):
        for tag in letters:
            base = f"T7_2H_{tag}_WEAPON"
            uid = f"{base}@{ench}" if ench > 0 else base
            items_cat.append((uid, f"2H_{tag}_WEAPON", 7, ench, f"Arma {tag}", f"Weapon {tag}", "Armas y Secundarias", "", ""))
            recipes.append((uid, f"2H_{tag}_WEAPON", 7, ench, 1, 500, "weapon", 5.0, 100, json.dumps([{"item_id": "T7_METALBAR", "qty": 12, "returnable": True}])))
    db.upsert_items_bulk(items_cat)
    db.upsert_recipes_bulk(recipes)

    cands = db.get_arbitrage_candidates(category="weapons", budget=46_100_000, limit=120, deep_scan=False)
    enchants = {c["enchant"] for c in cands}
    assert enchants == {0, 1, 2, 3}
    # Con muestreo A-Z deben aparecer ítems de la segunda mitad del alfabeto (N..Z), no solo A..D
    assert any(c["unique_name"].startswith("T7_2H_Z") for c in cands)


def test_arbitrage_brecilien_toggle_and_slice_diversity(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """Verifica toggle include_brecilien y que top_slice diversifique categorías sin saturar con 4 calidades."""
    import json
    from datetime import datetime, timezone
    from fastapi.testclient import TestClient
    from app.main import app

    db.upsert_items_bulk([
        ("T8_OFF_BOOK", "OFF_BOOK", 8, 0, "Libro de hechizos", "Tome of Spells", "Armas y Secundarias", "", ""),
    ])
    db.upsert_recipes_bulk([
        ("T8_OFF_BOOK", "OFF_BOOK", 8, 0, 1, 400, "book", 1.5, 100, json.dumps([{"item_id": "T8_CLOTH", "qty": 4, "returnable": True}])),
    ])

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    async def fake_prices(_server, _ids, **_kwargs):
        return [
            {"item_id": "T8_OFF_BOOK", "city": "Brecilien", "quality": 3, "sell_price_min": 125000, "sell_price_min_date": now_iso, "buy_price_max": 0, "buy_price_max_date": now_iso},
            {"item_id": "T8_OFF_BOOK", "city": "Lymhurst", "quality": 3, "sell_price_min": 180000, "sell_price_min_date": now_iso, "buy_price_max": 0, "buy_price_max_date": now_iso},
            {"item_id": "T8_OFF_BOOK", "city": "Black Market", "quality": 3, "sell_price_min": 270000, "sell_price_min_date": now_iso, "buy_price_max": 0, "buy_price_max_date": now_iso},
        ]

    async def fake_hist(*_args, **_kwargs):
        return [
            {"item_id": "T8_OFF_BOOK", "quality": 3, "location": "Black Market", "data": [{"item_count": 210, "avg_price": 240000, "timestamp": now_iso}]},
        ]

    async def noop_catalog(force: bool = False):
        return {"status": "cached", "count": db.count_catalog_items()}

    monkeypatch.setattr(clients, "fetch_aodp_prices", fake_prices)
    monkeypatch.setattr(clients, "fetch_aodp_history_batch", fake_hist)
    monkeypatch.setattr(clients, "ensure_catalog_loaded", noop_catalog)

    with TestClient(app) as client:
        r_safe = client.get("/api/arbitrage", params={"strategy": "bm_order", "include_brecilien": False}).json()
        assert r_safe["results"][0]["buy_city"] == "Lymhurst"

        r_brec = client.get("/api/arbitrage", params={"strategy": "bm_order", "include_brecilien": True}).json()
        assert r_brec["results"][0]["buy_city"] == "Brecilien"
        assert r_brec["results"][0]["buy_price"] == 125000

    # Verifica cuota de diversidad de _select_diverse_arbitrage_slice
    fake_ops = []
    for i in range(120):
        for q in (1, 2, 3, 4):
            fake_ops.append({
                "unique_name": f"T7_BAG_{i}",
                "quality": q,
                "buy_city": "Thetford",
                "sell_city": "Black Market",
                "category": "Bolsas y Capas",
                "buy_price": 50000,
                "net_profit": 100000 - i * 100 + q * 10,
                "roi_pct": 150.0,
            })
    fake_ops.append({
        "unique_name": "T8_2H_NATURESTAFF",
        "quality": 2,
        "buy_city": "Thetford",
        "sell_city": "Black Market",
        "category": "Armas y Secundarias",
        "buy_price": 480000,
        "net_profit": 95000,
        "roi_pct": 19.8,
    })
    sliced = services._select_diverse_arbitrage_slice(fake_ops, budget=46_100_000, category="all", max_routes=200)
    assert any(o["unique_name"] == "T8_2H_NATURESTAFF" for o in sliced)
    assert len({o["unique_name"] for o in sliced}) >= 90

