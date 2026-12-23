@echo off
setlocal

if not exist ".venv" (
    echo [Albion Trade Suite] Creando entorno virtual .venv...
    python -m venv .venv
)

call .venv\Scripts\activate.bat
pip install -q -r requirements.txt

echo [Albion Trade Suite] Iniciando servidor local + acceso Wi-Fi (0.0.0.0:8000)...
echo   - En este PC: http://127.0.0.1:8000
echo   - En tu celular (mismo Wi-Fi): pulsa "Movil (Wi-Fi)" para escanear el QR.
start "" http://127.0.0.1:8000
uvicorn app.main:app --host 0.0.0.0 --port 8000
