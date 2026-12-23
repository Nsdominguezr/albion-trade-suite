#!/usr/bin/env bash
set -euo pipefail

if [ ! -d ".venv" ]; then
  echo "[Albion Trade Suite] Creando entorno virtual .venv..."
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt

echo "[Albion Trade Suite] Iniciando servidor local + acceso Wi-Fi (0.0.0.0:8000)..."
echo "  - En este equipo: http://127.0.0.1:8000"
echo "  - En tu celular (mismo Wi-Fi): pulsa 'Móvil (Wi-Fi)' arriba a la derecha para ver el QR."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
