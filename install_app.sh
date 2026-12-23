#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${HOME}/.local/share/applications"
DESKTOP_FILE="${APP_DIR}/albion-trade-suite.desktop"

cd "${REPO_DIR}"

# Si el sistema ya tiene PyGObject (gi) para WebKitGTK, permitimos que .venv lo reutilice
VENV_ARGS=()
if python3 -c "import gi" >/dev/null 2>&1; then
  VENV_ARGS+=(--system-site-packages)
fi

if [ ! -d ".venv" ]; then
  echo "[Albion Trade Suite] Creando entorno virtual .venv..."
  python3 -m venv "${VENV_ARGS[@]}" .venv
elif [ "${#VENV_ARGS[@]}" -gt 0 ] && ! .venv/bin/python -c "import gi" >/dev/null 2>&1; then
  echo "[Albion Trade Suite] Recreando .venv con acceso a PyGObject del sistema..."
  rm -rf .venv
  python3 -m venv "${VENV_ARGS[@]}" .venv
fi

.venv/bin/pip install -q -r requirements.txt
.venv/bin/pip install -q pywebview >/dev/null 2>&1 || true

mkdir -p "${APP_DIR}"
cat > "${DESKTOP_FILE}" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Albion Trade Suite
GenericName=Albion Online Market & Crafting Tool
Comment=Dashboard local de mercado, arbitraje, crafteo, monturas y builds para Albion Online
Exec=${REPO_DIR}/.venv/bin/python ${REPO_DIR}/desktop.py
Path=${REPO_DIR}
Icon=${REPO_DIR}/static/icon.svg
Terminal=false
Categories=Game;Utility;
StartupNotify=true
StartupWMClass=albion-trade-suite
EOF

chmod +x "${DESKTOP_FILE}" "${REPO_DIR}/start.sh" "${REPO_DIR}/install_app.sh"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi

echo "Instalado en el menú de aplicaciones: ${DESKTOP_FILE}"
echo "Ya puedes buscar 'Albion Trade Suite' en tu lanzador (Niri / fuzzel / rofi / KDE / GNOME)."
