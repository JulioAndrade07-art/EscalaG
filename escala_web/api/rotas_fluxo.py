"""Rotas FastAPI para Fluxo do Dia (05h–21h animado), Rodízio semanal animado e Geração Automática."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from escala_web.api.deps import estado, serializar_diagnostico_escala
from escala_web.api.rotas_escalas import _obter_escala_ou_404
from escala_web.dominio import (
    ParametrosGeracao,
    Profissional,
    TipoBloco,
    calcular_fluxo_dia,
    gerar_escala_automatica,
    min_relogio_para_hm,
    novo_id,
)

router = APIRouter(prefix="/api/fluxo", tags=["Fluxo e Rodízio"])


class GerarRodizioBody(BaseModel):
    nome_escala: str = "Escala Automática"
    data_inicio: str = "2026-12-21"
    qtd_profissionais: int = 20
    num_semanas: int = 7
    folgas_por_semana: int = 2
    frequencia_rodizio_semanas: int = 1
    regime: str = "5x2"
    turnos_ids: list[str] = []


@router.get("/{escala_id}/dia/{data_iso}")
def obter_fluxo_do_dia(escala_id: str, data_iso: str) -> dict[str, Any]:
    """Retorna a linha do tempo detalhada (05h–21h) de cada técnica e a cobertura em passos de 15 min."""
    esc = _obter_escala_ou_404(escala_id)
    dia = date.fromisoformat(data_iso)
    fluxo = calcular_fluxo_dia(esc, dia)

    linhas_tecnicas: list[dict[str, Any]] = []
    mapa = esc.mapa_atribuicoes()

    for p in esc.profissionais:
        at = mapa.get((p.id, dia))
        if at is None or at.tipo_bloco != TipoBloco.TURNO or at.hora_inicio_min is None:
            linhas_tecnicas.append(
                {
                    "profissional_id": p.id,
                    "codigo": p.codigo,
                    "nome": p.nome,
                    "trabalhando": False,
                    "rotulo": at.rotulo if at else "Folga",
                    "cor": at.cor_hex if at else "#E2E8F0",
                    "inicio_min": None,
                    "fim_min": None,
                    "intervalos": [],
                }
            )
            continue

        ini = at.hora_inicio_min
        fim = ini + at.duracao_presenca_min
        ivs = [
            {
                "inicio_min": ini + iv.inicio_offset_min,
                "fim_min": ini + iv.inicio_offset_min + iv.duracao_min,
                "inicio_hm": min_relogio_para_hm(ini + iv.inicio_offset_min),
                "fim_hm": min_relogio_para_hm(ini + iv.inicio_offset_min + iv.duracao_min),
                "gozado": iv.gozado,
            }
            for iv in at.intervalos
        ]
        linhas_tecnicas.append(
            {
                "profissional_id": p.id,
                "codigo": p.codigo,
                "nome": p.nome,
                "trabalhando": True,
                "rotulo": at.rotulo,
                "cor": at.cor_hex,
                "inicio_min": ini,
                "fim_min": fim,
                "inicio_hm": min_relogio_para_hm(ini),
                "fim_hm": min_relogio_para_hm(fim),
                "intervalos": ivs,
            }
        )

    # Série a cada 15 min (05:00..21:00) para contador preciso durante a reprodução estilo vídeo
    serie_15m = []
    for m in range(5 * 60, 21 * 60 + 1, 15):
        trab_agora = 0
        em_iv_agora = 0
        for lt in linhas_tecnicas:
            if not lt["trabalhando"]:
                continue
            if lt["inicio_min"] <= m < lt["fim_min"]:
                em_iv = any(iv["gozado"] and iv["inicio_min"] <= m < iv["fim_min"] for iv in lt["intervalos"])
                if em_iv:
                    em_iv_agora += 1
                else:
                    trab_agora += 1
        serie_15m.append(
            {
                "minuto": m,
                "hm": min_relogio_para_hm(m),
                "trabalhando": trab_agora,
                "em_intervalo": em_iv_agora,
            }
        )

    return {
        "data": data_iso,
        "hora_inicio": fluxo.hora_inicio,
        "hora_fim": fluxo.hora_fim,
        "linhas_tecnicas": linhas_tecnicas,
        "serie_15m": serie_15m,
    }


@router.get("/{escala_id}/rodizio")
def obter_fluxo_rodizio(escala_id: str) -> dict[str, Any]:
    """Retorna todas as semanas do ciclo para visualização animada do movimento das folgas."""
    esc = _obter_escala_ou_404(escala_id)
    mapa = esc.mapa_atribuicoes()
    semanas = []

    for s in range(esc.num_semanas):
        d0 = esc.data_inicio + timedelta(days=s * 7)
        d6 = d0 + timedelta(days=6)
        linhas = []
        for p in esc.profissionais:
            dias = []
            for wd in range(7):
                d = d0 + timedelta(days=wd)
                at = mapa.get((p.id, d))
                dias.append(
                    {
                        "data": d.isoformat(),
                        "rotulo": at.rotulo if at else "",
                        "tipo": at.tipo_bloco.value if at else "vazio",
                        "cor": at.cor_hex if at else "#E2E8F0",
                    }
                )
            dom_acum = sum(
                1 for ss in range(s + 1)
                if (p.id, esc.data_inicio + timedelta(days=ss * 7 + 6)) in mapa
                and mapa[(p.id, esc.data_inicio + timedelta(days=ss * 7 + 6))].tipo_bloco == TipoBloco.TURNO
            )
            linhas.append({"id": p.id, "codigo": p.codigo, "nome": p.nome, "dias": dias, "domingos_acum": dom_acum})

        semanas.append(
            {
                "indice": s,
                "numero": esc.semana_inicial + s,
                "data_inicio": d0.isoformat(),
                "data_fim": d6.isoformat(),
                "linhas": linhas,
            }
        )

    return {"escala_id": esc.id, "nome": esc.nome, "num_semanas": esc.num_semanas, "semanas": semanas}


@router.post("/gerar-rodizio")
def gerar_rodizio_endpoint(body: GerarRodizioBody) -> dict[str, Any]:
    todos_turnos = {t.id: t for t in estado.repo.listar_turnos()}
    if body.turnos_ids:
        turnos_sel = [todos_turnos[tid] for tid in body.turnos_ids if tid in todos_turnos]
    else:
        turnos_sel = [t for t in todos_turnos.values() if t.codigo in ("05-14", "12-21")] or list(todos_turnos.values())[:2]

    profs_db = estado.repo.listar_profissionais(somente_ativos=True)
    profs = profs_db[: body.qtd_profissionais]
    if len(profs) < body.qtd_profissionais:
        for i in range(len(profs) + 1, body.qtd_profissionais + 1):
            profs.append(Profissional(novo_id("prof_"), f"T{i:02d}", f"Técnica {i:02d}"))

    params = ParametrosGeracao(
        nome_escala=body.nome_escala,
        data_inicio=date.fromisoformat(body.data_inicio),
        profissionais=profs,
        turnos=turnos_sel,
        num_semanas=body.num_semanas,
        folgas_por_semana=body.folgas_por_semana,
        frequencia_rodizio_semanas=body.frequencia_rodizio_semanas,
        regime=body.regime,
    )
    res = gerar_escala_automatica(params, estado.regras)
    if not res.sucesso or res.escala is None:
        return {
            "sucesso": False,
            "mensagem": res.mensagem,
            "impeditivas": res.restricoes_obrigatorias_impeditivas,
            "condicionais": res.restricoes_condicionais,
        }

    estado.repo.salvar_escala(res.escala, tipo_alteracao="geracao_automatica", descricao_versao="Rodízio automático gerado")
    return {
        "sucesso": True,
        "mensagem": res.mensagem,
        **serializar_diagnostico_escala(res.escala, estado.regras),
    }
