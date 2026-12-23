"""Lanzador de escritorio nativo (PyWebView) con soporte para apps Chromium (--app) y navegador."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser

import uvicorn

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


def launch_browser_app_mode(url: str) -> subprocess.Popen | None:
    """Abre la URL como ventana independiente sin pestañas usando Brave/Chrome/Chromium."""
    for browser in ("brave", "brave-browser", "google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
        binary = shutil.which(browser)
        if binary:
            return subprocess.Popen(
                [
                    binary,
                    f"--app={url}",
                    "--class=albion-trade-suite",
                    "--ozone-platform-hint=auto",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    return None


def main() -> None:
    already_running = is_server_running(8000)
    port = 8000 if already_running else find_free_port(8000)
    thread: threading.Thread | None = None

    if not already_running:
        thread = threading.Thread(target=start_server, args=(port,), daemon=True)
        thread.start()
        wait_until_ready(port)

    local_url = f"http://127.0.0.1:{port}"

    # En Wayland (ej. CachyOS + Niri), WebKitGTK puede necesitar desactivar DMABUF si falla el GPU driver
    if os.environ.get("WAYLAND_DISPLAY") and "WEBKIT_DISABLE_DMABUF_RENDERER" not in os.environ:
        os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

    try:
        import webview  # type: ignore

        webview.create_window(
            "Albion Trade Suite",
            local_url,
            width=1280,
            height=820,
            min_size=(380, 620),
        )
        webview.start()
        return
    except Exception:
        pass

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
