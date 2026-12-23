"""Lanzador de escritorio optimizado: Chromium/Brave --app con GPU en Linux Wayland y PyWebView."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app import db
from app.main import app


def is_server_running(port: int = 8000) -> bool:
    """Comprueba si ya hay una instancia de Albion Trade Suite escuchando en el puerto."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_free_port(preferred: int = 8000) -> int:
    """Devuelve el puerto preferido si está libre o asigna uno disponible."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def start_server(port: int) -> None:
    """Ejecuta FastAPI/Uvicorn en modo LAN (0.0.0.0) dentro de un hilo secundario."""
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


def wait_until_ready(port: int, timeout_s: float = 8.0) -> None:
    """Espera a que FastAPI responda antes de abrir la ventana."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if is_server_running(port):
            return
        time.sleep(0.15)


def _find_chromium_binary() -> str | None:
    """Busca Brave, Chrome, Chromium o Edge en PATH y rutas estándar de Windows."""
    candidates = ("brave", "brave-browser", "google-chrome", "chromium", "chromium-browser", "msedge", "chrome")
    for browser in candidates:
        binary = shutil.which(browser)
        if binary:
            return binary

    if sys.platform.startswith("win"):
        win_roots = [
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.environ.get("LocalAppData", ""),
        ]
        win_rel_paths = (
            r"BraveSoftware\Brave-Browser\Application\brave.exe",
            r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe",
        )
        for root in win_roots:
            if not root:
                continue
            for rel in win_rel_paths:
                full = os.path.join(root, rel)
                if os.path.isfile(full):
                    return full
    return None


def launch_browser_app_mode(url: str) -> subprocess.Popen | None:
    """Abre la URL en ventana aislada acelerada por GPU con perfil propio."""
    binary = _find_chromium_binary()
    if not binary:
        return None

    profile_dir = db.get_data_dir() / "app_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    args = [
        binary,
        f"--app={url}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--class=albion-trade-suite",
    ]
    if sys.platform.startswith("linux"):
        args.append("--ozone-platform-hint=auto")
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def launch_pywebview(url: str) -> bool:
    """Abre la app en ventana nativa PyWebView; devuelve False si no está disponible."""
    try:
        import webview  # type: ignore

        webview.create_window(
            "Albion Trade Suite",
            url,
            width=1280,
            height=820,
            min_size=(380, 620),
        )
        webview.start()
        return True
    except Exception:
        return False


def main() -> None:
    already_running = is_server_running(8000)
    port = 8000 if already_running else find_free_port(8000)
    thread: threading.Thread | None = None

    if not already_running:
        thread = threading.Thread(target=start_server, args=(port,), daemon=True)
        thread.start()
        wait_until_ready(port)

    local_url = f"http://127.0.0.1:{port}"

    # En Linux (especialmente Wayland/Niri), Brave/Chromium --app ofrece aceleración GPU real y scroll fluido
    if sys.platform.startswith("linux") and "--pywebview" not in sys.argv:
        proc = launch_browser_app_mode(local_url)
        if proc is not None:
            try:
                proc.wait()
                return
            except KeyboardInterrupt:
                proc.terminate()
                return

    # En Windows/macOS (o fallback en Linux), usar PyWebView nativo
    if launch_pywebview(local_url):
        return

    proc = launch_browser_app_mode(local_url)
    if proc is not None:
        try:
            proc.wait()
            return
        except KeyboardInterrupt:
            proc.terminate()
            return

    webbrowser.open(local_url)
    try:
        while thread is not None and thread.is_alive():
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
