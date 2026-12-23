# albion-trade-suite

Dashboard web **100% local y responsive** para analizar precios de mercado, arbitraje entre ciudades, rentabilidad de crafteo/refinado, cría y ensillado de monturas, cotización del oro y builds PvP en **Albion Online**.

> [!IMPORTANT]
> **Disclaimer / Aviso Legal:** Este es un proyecto comunitario no oficial. **No está afiliado, respaldado ni asociado con Sandbox Interactive GmbH.** Albion Online, sus nombres, datos de objetos e íconos son propiedad de Sandbox Interactive GmbH. Esta herramienta únicamente consulta APIs web públicas de solo lectura y no lee la memoria del cliente, no modifica archivos del juego ni automatiza acciones dentro del juego.

## Características principales

- **Buscador universal bilingüe (`ES-ES` + `EN-US`):** Busca por el nombre natural del objeto sin memorizar IDs internos, y filtra con botones táctiles por **Tier (`T4`–`T8`)**, **Encantamiento (`.0`–`.4`)** y **Calidad (`Q1`–`Q5`)**.
- **Comparador de los 8 mercados:** Consulta `Sell Min`, `Sell Max`, `Buy Max`, *Spread %*, antigüedad del dato e historial de 7 días en Caerleon, Black Market, Fort Sterling, Lymhurst, Bridgewatch, Martlock, Thetford y Brecilien.
- **Escáner de Arbitraje & Mapa Táctico:** Calcula ganancia neta descontando impuestos (`4%` Premium / `8%` sin Premium + `2.5%` *setup fee*), `% ROI`, `Silver / kg` y ruta visual en el Continente Real.
- **Calculadora de Crafteo, Refinado & Monturas:**
  - Equipo/refinado/alquimia con `RRR %`, tarifa de estación, `Silver / Focus` y ganancia extra por diarios (*journals*).
  - **Cría y creación de monturas:** Compara ciclo completo (cría en pastizal/perrera + comida + retorno de cría con/sin foco + talabartería) vs compra directa de animal adulto, mostrando profit por día de isla.
- **Pulso del Oro & Watchlist local:** Histórico del oro, conversor Silver ↔ Gold y reglas de alerta guardadas en SQLite local.
- **Builds PvP por tamaño de grupo:** Solo (`1`), Grupo pequeño (`2–7`), Grupo medio (`8–20`) y ZvZ (`20+`) usando la API pública de Gameinfo, con degradación segura y aviso claro si el servicio oficial no responde.

## Fuentes de datos públicas utilizadas

- **Precios, historial y oro:** [The Albion Online Data Project (AODP)](https://www.albion-online-data.com/) *(servidor `west` / Américas por defecto, configurable a `europe` y `east`)*.
- **Catálogo de objetos y ubicaciones:** [`ao-data/ao-bin-dumps`](https://github.com/ao-data/ao-bin-dumps) *(descargado localmente bajo `data/`, excluido del repositorio)*.
- **Recetas y atributos:** [OpenAlbion API](https://openalbion.com/).
- **Íconos oficiales y killboard:** Servicios públicos de render (`render.albiononline.com`) y Gameinfo API de Albion Online.

## Instalación y ejecución local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Luego abre `http://127.0.0.1:8000` en tu navegador (también accesible desde tu celular en la misma red local usando `--host 0.0.0.0`).

## Licencia

El código propio de este repositorio se distribuye bajo la licencia [MIT](LICENSE).
