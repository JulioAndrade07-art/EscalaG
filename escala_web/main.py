"""Servidor local FastAPI, inicialização do navegador e encerramento limpo."""

from __future__ import annotations

import os
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from escala_web.api.deps import estado
from escala_web.api.rotas_escalas import router as router_escalas
from escala_web.api.rotas_exportacao import router as router_exportacao
from escala_web.api.rotas_fluxo import router as router_fluxo
from escala_web.api.rotas_modelos import router as router_modelos
from escala_web.api.rotas_validacao import router as router_validacao
from escala_web.config import APP_NAME, APP_VERSION, FRONTEND_DIR, HOST, PORTA_PADRAO, garantir_diretorios_web

app = FastAPI(title=APP_NAME, version=APP_VERSION)

app.include_router(router_escalas)
app.include_router(router_modelos)
app.include_router(router_validacao)
app.include_router(router_fluxo)
app.include_router(router_exportacao)


@app.get("/api/saude")
def saude() -> dict:
    return {"status": "ok", "app": APP_NAME, "versao": APP_VERSION, "regras_versao": estado.regras.versao}


@app.post("/api/encerrar")
def encerrar_servidor() -> dict:
    """Encerra o processo local com segurança quando solicitado pelo usuário."""
    def _matar():
        time.sleep(0.4)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_matar, daemon=True).start()
    return {"encerrando": True}


static_dir = FRONTEND_DIR / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


def _servidor_ja_ativo(host: str, porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{porta}/api/saude", timeout=0.8) as resp:
            return resp.status == 200
    except Exception:
        return False


def _encontrar_porta_livre(host: str, porta_inicial: int) -> int:
    for p in range(porta_inicial, porta_inicial + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, p)) != 0:
                return p
    return porta_inicial


def iniciar_aplicacao(abrir_navegador: bool = True, porta: int = PORTA_PADRAO) -> None:
    """Inicia o servidor FastAPI em 127.0.0.1 e abre o navegador padrão."""
    garantir_diretorios_web()

    # Evita abrir múltiplas instâncias se o servidor já estiver respondendo na porta padrão
    if _servidor_ja_ativo(HOST, porta):
        url = f"http://{HOST}:{porta}"
        if abrir_navegador:
            webbrowser.open(url)
        return

    porta_uso = _encontrar_porta_livre(HOST, porta)
    url = f"http://{HOST}:{porta_uso}"

    if abrir_navegador:
        def _abrir_quando_pronto():
            for _ in range(30):
                if _servidor_ja_ativo(HOST, porta_uso):
                    webbrowser.open(url)
                    return
                time.sleep(0.15)
            webbrowser.open(url)

        threading.Thread(target=_abrir_quando_pronto, daemon=True).start()

    uvicorn.run(app, host=HOST, port=porta_uso, log_level="warning", log_config=None)


if __name__ == "__main__":
    sem_nav = "--no-browser" in sys.argv
    iniciar_aplicacao(abrir_navegador=not sem_nav)
