"""Configurações do servidor local FastAPI e caminhos offline (desenvolvimento e PyInstaller)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "EscalaBlocos — Sistema de Escalas"
APP_VERSION = "2.0.0"
HOST = "127.0.0.1"
PORTA_PADRAO = int(os.environ.get("ESCALA_WEB_PORT", "8765"))

IS_FROZEN = getattr(sys, "frozen", False)


def _gravavel(pasta: Path) -> bool:
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        p = pasta / ".probe"
        p.write_text("ok", encoding="utf-8")
        p.unlink(missing_ok=True)
        return True
    except OSError:
        return False


PACKAGE_DIR = Path(__file__).resolve().parent
if IS_FROZEN:
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    FRONTEND_DIR = BUNDLE_DIR / "escala_web" / "frontend"
    SEED_REGRAS_DIR = BUNDLE_DIR / "escala_app" / "dados" / "regras"
    _preferido = Path(sys.executable).parent / "dados"
else:
    BUNDLE_DIR = PACKAGE_DIR.parent
    FRONTEND_DIR = PACKAGE_DIR / "frontend"
    SEED_REGRAS_DIR = BUNDLE_DIR / "escala_app" / "dados" / "regras"
    _preferido = PACKAGE_DIR / "dados"

if _gravavel(_preferido / "banco"):
    DATA_DIR = _preferido
else:
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocosWeb" / "dados"

BANCO_DIR = DATA_DIR / "banco"
REGRAS_DIR = DATA_DIR / "regras"
MODELOS_DIR = DATA_DIR / "modelos"
BACKUPS_DIR = DATA_DIR / "backups"
DB_PATH = BANCO_DIR / "escala_web.db"
LOCK_FILE = DATA_DIR / "servidor.lock"


def garantir_diretorios_web() -> None:
    """Garante existência dos diretórios locais e sincroniza arquivos JSON de regras."""
    for pasta in (DATA_DIR, BANCO_DIR, REGRAS_DIR, MODELOS_DIR, BACKUPS_DIR):
        pasta.mkdir(parents=True, exist_ok=True)

    if SEED_REGRAS_DIR.exists():
        for src in SEED_REGRAS_DIR.glob("*.json"):
            dst = REGRAS_DIR / src.name
            if not dst.exists():
                shutil.copy2(src, dst)
