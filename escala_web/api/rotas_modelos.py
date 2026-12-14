"""Rotas FastAPI para a galeria de Escalas Prontas (A até G), abertura para edição e comparador."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from escala_web.api.deps import estado, serializar_diagnostico_escala
from escala_web.servicos.comparar_escalas import comparar_dois_modelos, resumir_escala_para_card

router = APIRouter(prefix="/api/modelos", tags=["Modelos A-G"])


@router.get("")
def listar_modelos() -> dict:
    modelos = sorted(estado.repo.listar_escalas(apenas_modelos=True), key=lambda m: m.id)
    resumos = []
    for m in modelos:
        item = resumir_escala_para_card(m, estado.regras)
        # Inclui Semana 1 enxuta para desenhar a miniatura animada no card
        d0 = m.data_inicio
        semana1 = []
        mapa = m.mapa_atribuicoes()
        for p in m.profissionais[:20]:
            linha = []
            for wd in range(7):
                from datetime import timedelta
                at = mapa.get((p.id, d0 + timedelta(days=wd)))
                linha.append(
                    {
                        "rotulo": at.rotulo if at else "",
                        "tipo": at.tipo_bloco.value if at else "vazio",
                        "cor": at.cor_hex if at else "#E2E8F0",
                    }
                )
            semana1.append({"codigo": p.codigo, "dias": linha})
        item["semana1_preview"] = semana1
        resumos.append(item)
    return {"modelos": resumos}


@router.get("/comparar/{modelo_a_id}/{modelo_b_id}")
def comparar_modelos(modelo_a_id: str, modelo_b_id: str) -> dict:
    ea = estado.repo.carregar_escala(modelo_a_id)
    eb = estado.repo.carregar_escala(modelo_b_id)
    if ea is None or eb is None:
        raise HTTPException(status_code=404, detail="Um ou ambos os modelos não foram encontrados.")
    return comparar_dois_modelos(ea, eb, estado.regras)


@router.get("/{modelo_id}")
def detalhar_modelo(modelo_id: str) -> dict:
    m = estado.repo.carregar_escala(modelo_id)
    if m is None:
        raise HTTPException(status_code=404, detail="Modelo não encontrado.")
    return serializar_diagnostico_escala(m, estado.regras)


@router.post("/{modelo_id}/abrir")
def abrir_modelo_para_editar(modelo_id: str) -> dict:
    m = estado.repo.carregar_escala(modelo_id)
    if m is None:
        raise HTTPException(status_code=404, detail="Modelo não encontrado.")
    copia = m.clonar(novo_nome=f"Editável — {m.nome}")
    copia.eh_modelo_biblioteca = False
    estado.repo.salvar_escala(
        copia,
        tipo_alteracao="copia_modelo",
        descricao_versao=f"Cópia editável criada a partir de {m.nome}",
    )
    return serializar_diagnostico_escala(copia, estado.regras)
