"""Configurações globais e resolução de caminhos (desenvolvimento e executável PyInstaller)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "EscalaBlocos — Sistema Inteligente de Escalas"
APP_SHORT_NAME = "EscalaBlocos"
APP_VERSION = "1.0.0"

IS_FROZEN = getattr(sys, "frozen", False)


def _diretorio_gravavel(pasta: Path) -> bool:
    """Testa com segurança se o processo Python atual tem permissão de escrita na pasta."""
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        teste = pasta / ".write_probe"
        teste.write_text("ok", encoding="utf-8")
        teste.unlink(missing_ok=True)
        return True
    except OSError:
        return False


if IS_FROZEN:
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    SEED_DATA_DIR = BUNDLE_DIR / "escala_app" / "dados"
    _preferido = Path(sys.executable).parent / "dados"
else:
    PACKAGE_DIR = Path(__file__).resolve().parent
    BUNDLE_DIR = PACKAGE_DIR.parent
    SEED_DATA_DIR = PACKAGE_DIR / "dados"
    _preferido = PACKAGE_DIR / "dados"

if _diretorio_gravavel(_preferido / "banco"):
    DATA_DIR = _preferido
else:
    # Fallback seguro no Windows (ex.: Acesso a Pastas Controlado em Documentos ou Program Files)
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocos" / "dados"

BANCO_DIR = DATA_DIR / "banco"
REGRAS_DIR = DATA_DIR / "regras"
MODELOS_DIR = DATA_DIR / "modelos"
BACKUPS_DIR = DATA_DIR / "backups"
DB_PATH = BANCO_DIR / "escala.db"

# Intervalo padrão de ajuste na grade (minutos)
SNAP_MINUTES = 15

# Faixa horária padrão da clínica
HORA_ABERTURA_PADRAO = 5
HORA_FECHAMENTO_PADRAO = 21

# Dias da semana em português (0 = Segunda ... 6 = Domingo)
DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
DIAS_SEMANA_COMPLETO = [
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
]


def garantir_diretorios() -> None:
    """Garante existência dos diretórios de dados e sincroniza arquivos seed de regras/modelos."""
    for pasta in (DATA_DIR, BANCO_DIR, REGRAS_DIR, MODELOS_DIR, BACKUPS_DIR):
        pasta.mkdir(parents=True, exist_ok=True)

    if SEED_DATA_DIR.exists() and SEED_DATA_DIR.resolve() != DATA_DIR.resolve():
        for sub in ("regras", "modelos"):
            src_dir = SEED_DATA_DIR / sub
            dst_dir = DATA_DIR / sub
            if src_dir.exists():
                for src_file in src_dir.glob("*.json"):
                    dst_file = dst_dir / src_file.name
                    if not dst_file.exists():
                        shutil.copy2(src_file, dst_file)
