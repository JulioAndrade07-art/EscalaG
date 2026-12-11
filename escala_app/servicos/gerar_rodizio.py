"""Serviço de geração automática de rodízios e aplicação de padrões predefinidos no editor."""

from __future__ import annotations

from datetime import date, timedelta

from escala_app.dominio.modelos import Escala, FaixaDemanda, OrigemAtribuicao, Profissional, TipoBloco, Turno
from escala_app.dominio.otimizacao import (
    PARES_FOLGA_CANONICOS,
    ParametrosGeracao,
    ResultadoGeracao,
    criar_atribuicao_de_turno,
    criar_atribuicao_folga,
    gerar_escala_automatica,
)
from escala_app.dominio.regras import ConjuntoRegras

PADROES_DISPONIVEIS: list[tuple[str, str]] = [
    ("rodizio_f_7s", "Rodízio F — Semanal justo (ciclo de 7 semanas, 5x2)"),
    ("escala_5x2_mensal", "Escala 5x2 — Rodízio mensal de folgas (4 semanas por posição)"),
    ("hibrido_g_7s", "Padrão Híbrido G — Pontas + Intermediários (ciclo de 7 semanas)"),
    ("escala_5x2_fixa", "Escala 5x2 — Folgas fixas equilibradas por dia"),
    ("regime_12x36", "Padrão 12x36 — Grupos X/Y alternados (condicional à CCT/ACT)"),
]


def gerar_rodizio(params: ParametrosGeracao, regras: ConjuntoRegras) -> ResultadoGeracao:
    """Ponto único de serviço para o gerador automático de escalas."""
    return gerar_escala_automatica(params, regras)


def aplicar_padrao_na_escala(
    escala: Escala,
    padrao_codigo: str,
    regras: ConjuntoRegras,
) -> ResultadoGeracao:
    """Aplica um padrão predefinido de montagem à escala atual (sem declarar conformidade automática)."""
    turnos_5x2 = [t for t in escala.turnos if t.regime_vinculado != "12x36"] or escala.turnos
    turnos_12x36 = [t for t in escala.turnos if t.regime_vinculado == "12x36"]

    if padrao_codigo == "rodizio_f_7s":
        turnos_uso = turnos_5x2[:2] if len(turnos_5x2) >= 2 else turnos_5x2
        params = ParametrosGeracao(
            nome_escala=escala.nome,
            data_inicio=escala.data_inicio,
            profissionais=escala.profissionais,
            turnos=turnos_uso,
            num_semanas=max(escala.num_semanas, 7),
            folgas_por_semana=2,
            frequencia_rodizio_semanas=1,
            regime="5x2",
            demanda=escala.demanda,
        )
    elif padrao_codigo == "escala_5x2_mensal":
        params = ParametrosGeracao(
            nome_escala=escala.nome,
            data_inicio=escala.data_inicio,
            profissionais=escala.profissionais,
            turnos=turnos_5x2[:2] if len(turnos_5x2) >= 2 else turnos_5x2,
            num_semanas=max(escala.num_semanas, 4),
            folgas_por_semana=2,
            frequencia_rodizio_semanas=4,
            regime="5x2",
            demanda=escala.demanda,
        )
    elif padrao_codigo == "hibrido_g_7s":
        # Tenta usar os 4 horários do Modelo G (05-14, 08-17, 10-19, 12-21) se disponíveis
        cods_g = ("05-14", "08-17", "10-19", "12-21")
        mapa_cod = {t.codigo: t for t in escala.turnos}
        turnos_g = [mapa_cod[c] for c in cods_g if c in mapa_cod]
        if len(turnos_g) < 2:
            turnos_g = turnos_5x2
        dist = None
        if len(turnos_g) == 4 and len(escala.profissionais) == 20:
            dist = {
                turnos_g[0].id: 7,
                turnos_g[1].id: 3,
                turnos_g[2].id: 3,
                turnos_g[3].id: 7,
            }
        params = ParametrosGeracao(
            nome_escala=escala.nome,
            data_inicio=escala.data_inicio,
            profissionais=escala.profissionais,
            turnos=turnos_g,
            num_semanas=max(escala.num_semanas, 7),
            folgas_por_semana=2,
            frequencia_rodizio_semanas=1,
            regime="5x2",
            demanda=escala.demanda,
            distribuicao_turnos=dist,
        )
    elif padrao_codigo == "escala_5x2_fixa":
        params = ParametrosGeracao(
            nome_escala=escala.nome,
            data_inicio=escala.data_inicio,
            profissionais=escala.profissionais,
            turnos=turnos_5x2[:2] if len(turnos_5x2) >= 2 else turnos_5x2,
            num_semanas=escala.num_semanas,
            folgas_por_semana=2,
            frequencia_rodizio_semanas=0,
            regime="5x2",
            demanda=escala.demanda,
        )
    elif padrao_codigo == "regime_12x36":
        if not turnos_12x36:
            turnos_12x36 = [
                Turno("p12_05", "05-17", "Plantão 05h–17h", 5 * 60, 12 * 60, 60, True, 240, "#0F766E", TipoBloco.TURNO, "12x36"),
                Turno("p12_09", "09-21", "Plantão 09h–21h", 9 * 60, 12 * 60, 60, True, 240, "#6D28D9", TipoBloco.TURNO, "12x36"),
            ]
        params = ParametrosGeracao(
            nome_escala=escala.nome,
            data_inicio=escala.data_inicio,
            profissionais=escala.profissionais,
            turnos=turnos_12x36,
            num_semanas=max(escala.num_semanas, 2),
            folgas_por_semana=3,
            frequencia_rodizio_semanas=1,
            regime="12x36",
            demanda=escala.demanda,
        )
    else:
        raise ValueError(f"Padrão desconhecido: {padrao_codigo}")

    res = gerar_escala_automatica(params, regras)
    if res.escala is not None:
        res.escala.id = escala.id
        res.escala.versao_atual = escala.versao_atual
        for a in res.escala.atribuicoes:
            a.origem = OrigemAtribuicao.PADRAO
    return res
