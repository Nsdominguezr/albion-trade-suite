"""Lanzador de escritorio nativo (PyWebView) con respaldo automático al navegador."""

from __future__ import annotations

import socket
import threading
import time
import webbrowser

import uvicorn

from app.main import app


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


def main() -> None:
    port = find_free_port(8000)
    thread = threading.Thread(target=start_server, args=(port,), daemon=True)
    thread.start()
    time.sleep(1.0)
    local_url = f"http://127.0.0.1:{port}"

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
    except ImportError:
        print(f"PyWebView no está instalado; abriendo en navegador: {local_url}")
        webbrowser.open(local_url)
        try:
            while thread.is_alive():
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
