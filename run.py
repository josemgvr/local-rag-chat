#!/usr/bin/env python3
"""Arranca el backend FastAPI y el frontend Vite al mismo tiempo.

Uso:
    python run.py                 # backend en :8000 y frontend en :5173
    python run.py --check         # arranca, comprueba que ambos responden y sale
    python run.py --no-reload     # backend sin autorecarga

El lanzador comprueba puertos y dependencias antes de arrancar, muestra los
logs de ambos procesos en la misma consola y los detiene juntos con Ctrl+C.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT / "frontend"
HOST = "127.0.0.1"
DEFAULT_BACKEND_PORT = 8000
DEFAULT_FRONTEND_PORT = 5173

# Cuando la salida se redirige a un pipe (CI, logs), usar UTF-8 evita mojibake.
if not sys.stdout.isatty():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


def log(message: str) -> None:
    print(f"[run] {message}", flush=True)


def fail(message: str, code: int = 2) -> NoReturn:
    log(f"ERROR: {message}")
    raise SystemExit(code)


def resolve_python() -> Path:
    """Prefiere el intérprete del venv del proyecto; si no existe, usa el actual."""
    candidates = [
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable)


def backend_deps_ok(python: Path) -> bool:
    result = subprocess.run(
        [str(python), "-c", "import fastapi, uvicorn"],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def resolve_node() -> str:
    node = shutil.which("node")
    if not node:
        fail("Node.js no está en PATH. Instálalo desde https://nodejs.org/")
    return node


def npm_install_command(npm: str) -> list[str]:
    if os.name == "nt":
        comspec = os.environ.get("COMSPEC", "cmd.exe")
        return [comspec, "/d", "/c", f'"{npm}" install']
    return [npm, "install"]


def ensure_frontend_deps(node: str) -> None:
    vite_cli = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    if vite_cli.exists():
        return

    npm = shutil.which("npm")
    if not npm:
        fail("faltan node_modules y npm no está en PATH. Ejecuta 'npm install' en frontend/.")

    log("node_modules no existe o está incompleto; ejecutando npm install…")
    result = subprocess.run(npm_install_command(npm), cwd=FRONTEND_DIR)
    if result.returncode != 0:
        fail("npm install falló. Revisa la salida anterior.", code=1)
    if not vite_cli.exists():
        fail("npm install terminó pero no se encontró Vite en node_modules.", code=1)


def port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((HOST, port)) == 0


def wait_http(url: str, timeout: float, proc: subprocess.Popen | None = None) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=1.5) as response:
                if 200 <= response.status < 500:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(0.4)
    return False


def spawn(command: list[str], cwd: Path) -> subprocess.Popen:
    kwargs: dict = {"cwd": str(cwd)}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(command, **kwargs)


def stop_process(name: str, proc: subprocess.Popen | None, timeout: float = 4.0) -> None:
    if proc is None or proc.poll() is not None:
        return

    log(f"deteniendo {name} (pid {proc.pid})…")
    if os.name == "nt":
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        except (OSError, ValueError):
            pass
        try:
            proc.wait(timeout=timeout)
            return
        except subprocess.TimeoutExpired:
            # npm/uvicorn pueden dejar hijos vivos: matar el árbol completo.
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
            )
            return

    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Arranca backend (FastAPI) y frontend (Vite) a la vez."
    )
    parser.add_argument(
        "--backend-port", type=int, default=DEFAULT_BACKEND_PORT, help="Puerto del backend (8000)"
    )
    parser.add_argument(
        "--frontend-port", type=int, default=DEFAULT_FRONTEND_PORT, help="Puerto del frontend (5173)"
    )
    parser.add_argument(
        "--no-reload", action="store_true", help="Desactiva la autorecarga de uvicorn"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="Segundos máximos de espera a que ambos servicios respondan (120)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Arranca, verifica /health y el frontend, y se detiene solo",
    )
    args = parser.parse_args()

    if not FRONTEND_DIR.exists():
        fail(f"no existe {FRONTEND_DIR}")

    for label, port in (
        ("backend", args.backend_port),
        ("frontend", args.frontend_port),
    ):
        if port_is_open(port):
            fail(
                f"el puerto {port} ({label}) ya está en uso. "
                "Cierra el proceso que lo ocupa o usa --backend-port/--frontend-port."
            )

    python = resolve_python()
    if not backend_deps_ok(python):
        fail(
            f"faltan dependencias del backend en {python}. "
            "Ejecuta: .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt"
        )

    node = resolve_node()
    ensure_frontend_deps(node)

    backend_cmd = [
        str(python),
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        HOST,
        "--port",
        str(args.backend_port),
    ]
    if not args.no_reload:
        backend_cmd.extend(["--reload", "--reload-dir", str(ROOT / "app")])

    vite_cli = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    frontend_cmd = [
        node,
        str(vite_cli),
        "--host",
        HOST,
        "--port",
        str(args.frontend_port),
        "--strictPort",
    ]

    backend_url = f"http://{HOST}:{args.backend_port}"
    frontend_url = f"http://{HOST}:{args.frontend_port}"
    backend: subprocess.Popen | None = None
    frontend: subprocess.Popen | None = None

    log(f"backend:  {backend_url}  (uvicorn app.main:app)")
    log(f"frontend: {frontend_url}  (vite)")

    try:
        backend = spawn(backend_cmd, ROOT)
        frontend = spawn(frontend_cmd, FRONTEND_DIR)

        log("esperando a que el backend indexe y responda /health…")
        if not wait_http(f"{backend_url}/health", args.timeout, backend):
            if backend.poll() is not None:
                log(f"el backend terminó con código {backend.returncode}")
            else:
                log(f"el backend no respondió en {args.timeout:.0f}s")
            return 1

        log("backend listo")
        if not wait_http(frontend_url, min(args.timeout, 60.0), frontend):
            if frontend.poll() is not None:
                log(f"el frontend terminó con código {frontend.returncode}")
            else:
                log("el frontend no respondió a tiempo")
            return 1

        log("frontend listo")

        if args.check:
            log("check OK: backend y frontend responden correctamente")
            return 0

        log("servicios activos. Ctrl+C para detener ambos.")
        while True:
            if backend.poll() is not None:
                log(f"el backend se detuvo inesperadamente (código {backend.returncode})")
                return 1
            if frontend.poll() is not None:
                log(f"el frontend se detuvo inesperadamente (código {frontend.returncode})")
                return 1
            time.sleep(0.5)

    except KeyboardInterrupt:
        log("interrupción recibida; cerrando…")
        return 0
    finally:
        stop_process("frontend", frontend)
        stop_process("backend", backend)
        log("servicios detenidos")


if __name__ == "__main__":
    raise SystemExit(main())
