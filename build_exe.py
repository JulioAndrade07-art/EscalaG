"""Script de empacotamento Windows offline com PyInstaller + geração automática de ícone .ico."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
ICON_OUT_DEFAULT = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocos_build" / "icone.ico"


def gerar_icone(destino: Path) -> Path:
    """Gera ícone moderno grafite/roxo com blocos de encaixe para o executável Windows."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (256, 256), (13, 14, 20, 255))
    draw = ImageDraw.Draw(img)

    # Fundo arredondado escuro
    draw.rounded_rectangle([12, 12, 244, 244], radius=44, fill=(22, 25, 37, 255), outline=(124, 92, 255, 255), width=8)
    # 4 blocos estilizados (azul, roxo, cinza, verde)
    draw.rounded_rectangle([38, 44, 122, 118], radius=16, fill=(45, 127, 249, 255))
    draw.rounded_rectangle([134, 44, 218, 118], radius=16, fill=(124, 92, 255, 255))
    draw.rounded_rectangle([38, 134, 122, 208], radius=16, fill=(61, 66, 80, 255))
    draw.rounded_rectangle([134, 134, 218, 208], radius=16, fill=(34, 197, 94, 255))
    # Faixa amarela de intervalo no bloco superior esquerdo
    draw.rounded_rectangle([48, 96, 112, 108], radius=5, fill=(250, 204, 21, 255))

    img.save(str(destino), format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    return destino


def build_executavel(saida_dir: Path | None = None, onefile: bool = False) -> Path:
    """Executa PyInstaller gerando executável Windows offline com regras JSON embutidas."""
    base_build = saida_dir or (Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EscalaBlocos_build")
    base_build.mkdir(parents=True, exist_ok=True)
    workpath = base_build / "work"
    distpath = base_build / "dist"
    specpath = base_build / "spec"
    icone = gerar_icone(base_build / "icone.ico")

    regras_src = ROOT / "escala_app" / "dados" / "regras"
    entry_script = ROOT / "escala_app" / "main.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "EscalaBlocos",
        "--icon",
        str(icone),
        "--distpath",
        str(distpath),
        "--workpath",
        str(workpath),
        "--specpath",
        str(specpath),
        "--paths",
        str(ROOT),
        "--add-data",
        f"{regras_src};escala_app/dados/regras",
        "--collect-submodules",
        "escala_app",
        "--hidden-import",
        "matplotlib.backends.backend_qtagg",
        "--exclude-module",
        "PySide6.QtWebEngine",
        "--exclude-module",
        "PySide6.QtWebEngineCore",
        "--exclude-module",
        "PySide6.QtWebEngineWidgets",
        "--exclude-module",
        "PySide6.Qt3DCore",
        "--exclude-module",
        "PySide6.QtMultimedia",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "pytest",
    ]
    if onefile:
        cmd.append("--onefile")
    else:
        cmd.append("--onedir")
    cmd.append(str(entry_script))

    print("Executando PyInstaller:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    exe_path = (distpath / "EscalaBlocos.exe") if onefile else (distpath / "EscalaBlocos" / "EscalaBlocos.exe")
    print(f"Executável gerado com sucesso: {exe_path}")
    return exe_path


if __name__ == "__main__":
    usar_onefile = "--onefile" in sys.argv
    build_executavel(onefile=usar_onefile)
