"""Empacotador Windows offline para EscalaBlocos Web (FastAPI + HTML/CSS/JS + navegador)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def build_web_exe() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocosWeb_build"
    base.mkdir(parents=True, exist_ok=True)
    icone = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocos_build" / "icone.ico"

    frontend_src = ROOT / "escala_web" / "frontend"
    regras_src = ROOT / "escala_app" / "dados" / "regras"
    entry = ROOT / "escala_web" / "main.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "EscalaBlocosWeb",
        "--distpath",
        str(base / "dist"),
        "--workpath",
        str(base / "work"),
        "--specpath",
        str(base / "spec"),
        "--paths",
        str(ROOT),
        "--add-data",
        f"{frontend_src};escala_web/frontend",
        "--add-data",
        f"{regras_src};escala_app/dados/regras",
        "--collect-submodules",
        "escala_web",
        "--collect-submodules",
        "escala_app.dominio",
        "--collect-submodules",
        "escala_app.dados",
        "--collect-submodules",
        "escala_app.servicos",
        "--exclude-module",
        "PySide6",
        "--exclude-module",
        "matplotlib",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "pytest",
        "--onedir",
        str(entry),
    ]
    if icone.exists():
        cmd[6:6] = ["--icon", str(icone)]

    subprocess.run(cmd, check=True)
    exe_path = base / "dist" / "EscalaBlocosWeb" / "EscalaBlocosWeb.exe"
    print(f"Executável Web gerado com sucesso: {exe_path}")
    return exe_path


if __name__ == "__main__":
    build_web_exe()
