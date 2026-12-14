"""Rotas FastAPI para validação em tempo real, regras JSON versionáveis e backup SQLite."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from escala_web.api.deps import estado, serializar_diagnostico_escala
from escala_web.api.rotas_escalas import AtribuicaoBody, _construir_atribuicao, _obter_escala_ou_404
from escala_web.dominio import validar_atribuicao_candidata

router = APIRouter(prefix="/api/validacao", tags=["Validação e Regras"])


class AtualizarRegraBody(BaseModel):
    valor: Any
    vigencia_inicio: str
    referencia_normativa: str | None = None
    status: str | None = None
    observacoes: str | None = None


@router.get("/escala/{escala_id}")
def validar_escala_completa(escala_id: str) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/escala/{escala_id}/preview")
def preview_atribuicao(escala_id: str, body: AtribuicaoBody) -> dict[str, Any]:
    """Valida um bloco antes de confirmar o encaixe na grade."""
    esc = _obter_escala_ou_404(escala_id)
    cand = _construir_atribuicao(body, esc)
    check = validar_atribuicao_candidata(esc, cand, estado.regras)
    return {
        "permitido": check.permitido,
        "semaforo": check.semaforo.value,
        "motivo": check.motivo,
        "regra_violada": check.regra_violada,
        "alternativa": check.alternativa,
    }


@router.get("/regras")
def listar_regras() -> dict[str, Any]:
    return {
        "versao": estado.regras.versao,
        "regras": [r.to_dict() | {"arquivo_origem": r.arquivo_origem} for r in estado.regras.regras],
        "feriados": [f.to_dict() for f in estado.regras.feriados],
        "historico_count": len(estado.regras.historico_regras),
    }


@router.put("/regras/{regra_id}")
def atualizar_regra(regra_id: str, body: AtualizarRegraBody) -> dict[str, Any]:
    try:
        nova = estado.regras.atualizar_regra_preservando_historico(
            regra_id=regra_id,
            novo_valor=body.valor,
            nova_vigencia_inicio=date.fromisoformat(body.vigencia_inicio),
            nova_referencia=body.referencia_normativa,
            novo_status=body.status,
            novas_observacoes=body.observacoes,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    estado.repo.registrar_versao_regras(
        estado.regras.versao,
        {"regra_id": regra_id, "valor": body.valor, "vigencia_inicio": body.vigencia_inicio},
    )
    return {"versao": estado.regras.versao, "regra": nova.to_dict()}


@router.post("/backup")
def criar_backup() -> dict[str, Any]:
    destino = estado.repo.criar_backup()
    return {"arquivo": str(destino), "nome": destino.name}
