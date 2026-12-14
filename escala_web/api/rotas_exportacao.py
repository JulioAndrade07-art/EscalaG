"""Rotas FastAPI para exportação direta de PDF (A4 paisagem) e Excel (.xlsx editável)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from escala_app.servicos.exportar_excel import exportar_escala_excel
from escala_app.servicos.exportar_pdf import exportar_escala_pdf
from escala_web.api.deps import estado
from escala_web.api.rotas_escalas import _obter_escala_ou_404

router = APIRouter(prefix="/api/exportar", tags=["Exportação"])


@router.get("/{escala_id}/pdf")
def baixar_pdf(escala_id: str):
    esc = _obter_escala_ou_404(escala_id)
    tmp_dir = Path(tempfile.gettempdir()) / "escalablocos_exports"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    nome_limpo = "".join(c if c.isalnum() or c in "-_" else "_" for c in esc.nome)[:45]
    destino = tmp_dir / f"{nome_limpo}_v{esc.versao_atual}.pdf"
    exportar_escala_pdf(esc, estado.regras, destino)
    return FileResponse(path=str(destino), filename=destino.name, media_type="application/pdf")


@router.get("/{escala_id}/excel")
def baixar_excel(escala_id: str):
    esc = _obter_escala_ou_404(escala_id)
    tmp_dir = Path(tempfile.gettempdir()) / "escalablocos_exports"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    nome_limpo = "".join(c if c.isalnum() or c in "-_" else "_" for c in esc.nome)[:45]
    destino = tmp_dir / f"{nome_limpo}_v{esc.versao_atual}.xlsx"
    exportar_escala_excel(esc, estado.regras, destino)
    return FileResponse(
        path=str(destino),
        filename=destino.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
