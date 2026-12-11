"""Cálculo de jornadas diária, semanal, acumulada, dias consecutivos, domingos e feriados."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from escala_app.dominio.modelos import Atribuicao, Escala, Profissional, TipoBloco
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import agrupar_por_semana_civil, datas_da_escala, minutos_noturnos


@dataclass
class ResumoSemanalProfissional:
    semana_indice: int
    data_inicio: date
    data_fim: date
    dias_trabalhados: int
    dias_folga: int
    dias_ausencia: int
    horas_presenca_min: int
    horas_intervalo_min: int
    horas_efetivas_min: int
    horas_noturnas_min: int
    trabalhou_domingo: bool
    feriados_trabalhados: int


@dataclass
class ResumoJornadaProfissional:
    profissional_id: str
    codigo: str
    nome: str
    semanas: list[ResumoSemanalProfissional] = field(default_factory=list)
    total_dias_trabalhados: int = 0
    total_dias_folga: int = 0
    total_horas_efetivas_min: int = 0
    media_semanal_efetiva_min: float = 0.0
    max_jornada_diaria_min: int = 0
    max_dias_consecutivos: int = 0
    domingos_trabalhados: int = 0
    total_domingos_ciclo: int = 0
    sabados_trabalhados: int = 0
    feriados_trabalhados: int = 0
    turnos_por_codigo: dict[str, int] = field(default_factory=dict)


def calcular_max_dias_consecutivos(atribuicoes_ordenadas: list[Atribuicao], ciclico: bool = False) -> int:
    """Calcula a maior sequência contínua de dias de trabalho (com suporte a fronteira de ciclo)."""
    datas_trab = sorted({a.data for a in atribuicoes_ordenadas if a.tipo_bloco == TipoBloco.TURNO})
    if not datas_trab:
        return 0

    melhor = 1
    atual = 1
    for i in range(1, len(datas_trab)):
        if (datas_trab[i] - datas_trab[i - 1]).days == 1:
            atual += 1
            if atual > melhor:
                melhor = atual
        else:
            atual = 1

    if ciclico and len(atribuicoes_ordenadas) >= 7:
        # Verifica continuidade entre final do ciclo e início do próximo
        todas_datas = sorted({a.data for a in atribuicoes_ordenadas})
        if todas_datas:
            d_ini, d_fim = todas_datas[0], todas_datas[-1]
            # Conta cauda trabalhando no fim e cabeça trabalhando no início
            set_trab = set(datas_trab)
            cauda = 0
            d = d_fim
            while d in set_trab and cauda < len(todas_datas):
                cauda += 1
                d -= timedelta(days=1)
            cabeca = 0
            d = d_ini
            while d in set_trab and cabeca < len(todas_datas):
                cabeca += 1
                d += timedelta(days=1)
            if cauda + cabeca <= len(todas_datas):
                melhor = max(melhor, cauda + cabeca)

    return melhor


def calcular_jornada_profissional(
    escala: Escala,
    profissional: Profissional,
    regras: ConjuntoRegras | None = None,
) -> ResumoJornadaProfissional:
    """Calcula todas as métricas de jornada de um profissional ao longo da escala."""
    datas = datas_da_escala(escala.data_inicio, escala.num_semanas)
    mapa = {
        a.data: a
        for a in escala.atribuicoes
        if a.profissional_id == profissional.id
    }
    atrib_prof = [mapa[d] for d in datas if d in mapa]

    semanas_datas = agrupar_por_semana_civil(datas)
    resumos_semanais: list[ResumoSemanalProfissional] = []

    total_trab = 0
    total_folga = 0
    total_efet_min = 0
    max_dia_min = 0
    dom_trab = 0
    total_dom = 0
    sab_trab = 0
    fer_trab = 0
    por_codigo: dict[str, int] = {}

    for idx, sem_datas in enumerate(semanas_datas, start=1):
        s_trab = 0
        s_folga = 0
        s_aus = 0
        s_pres = 0
        s_int = 0
        s_efet = 0
        s_not = 0
        s_dom = False
        s_fer = 0

        for d in sem_datas:
            if d.weekday() == 6:
                total_dom += 1
            a = mapa.get(d)
            if a is None:
                continue
            if a.tipo_bloco == TipoBloco.TURNO:
                s_trab += 1
                total_trab += 1
                s_pres += a.duracao_presenca_min
                s_int += a.total_intervalo_min
                efet = a.jornada_efetiva_min
                s_efet += efet
                total_efet_min += efet
                if efet > max_dia_min:
                    max_dia_min = efet
                if a.hora_inicio_min is not None:
                    s_not += minutos_noturnos(a.hora_inicio_min, a.duracao_presenca_min)
                chave = a.rotulo or a.turno_id or "Turno"
                por_codigo[chave] = por_codigo.get(chave, 0) + 1
                if d.weekday() == 6:
                    s_dom = True
                    dom_trab += 1
                elif d.weekday() == 5:
                    sab_trab += 1
                if regras is not None and regras.eh_feriado(d) is not None:
                    s_fer += 1
                    fer_trab += 1
            elif a.tipo_bloco.eh_descanso_semanal:
                s_folga += 1
                total_folga += 1
            elif a.tipo_bloco.eh_ausencia:
                s_aus += 1

        resumos_semanais.append(
            ResumoSemanalProfissional(
                semana_indice=idx,
                data_inicio=sem_datas[0],
                data_fim=sem_datas[-1],
                dias_trabalhados=s_trab,
                dias_folga=s_folga,
                dias_ausencia=s_aus,
                horas_presenca_min=s_pres,
                horas_intervalo_min=s_int,
                horas_efetivas_min=s_efet,
                horas_noturnas_min=s_not,
                trabalhou_domingo=s_dom,
                feriados_trabalhados=s_fer,
            )
        )

    num_sem = max(1, len(resumos_semanais))
    ciclico = escala.num_semanas == escala.ciclo_repeticao_semanas and escala.num_semanas >= 1
    max_consec = calcular_max_dias_consecutivos(atrib_prof, ciclico=ciclico)

    return ResumoJornadaProfissional(
        profissional_id=profissional.id,
        codigo=profissional.codigo,
        nome=profissional.nome,
        semanas=resumos_semanais,
        total_dias_trabalhados=total_trab,
        total_dias_folga=total_folga,
        total_horas_efetivas_min=total_efet_min,
        media_semanal_efetiva_min=total_efet_min / num_sem,
        max_jornada_diaria_min=max_dia_min,
        max_dias_consecutivos=max_consec,
        domingos_trabalhados=dom_trab,
        total_domingos_ciclo=total_dom,
        sabados_trabalhados=sab_trab,
        feriados_trabalhados=fer_trab,
        turnos_por_codigo=por_codigo,
    )


def calcular_jornadas_escala(escala: Escala, regras: ConjuntoRegras | None = None) -> dict[str, ResumoJornadaProfissional]:
    """Calcula resumos de jornada para todos os profissionais da escala."""
    return {
        p.id: calcular_jornada_profissional(escala, p, regras=regras)
        for p in escala.profissionais
    }
