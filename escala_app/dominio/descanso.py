"""Cálculo preciso de descanso entre jornadas (interjornada), descanso semanal (DSR) e 12x36."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from escala_app.dominio.modelos import Atribuicao, Escala, Profissional, TipoBloco
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import agrupar_por_semana_civil, datas_da_escala, inicio_fim_reais


@dataclass
class IntervaloDescansoEntreTurnos:
    profissional_id: str
    data_turno_anterior: date
    data_turno_seguinte: date
    fim_anterior: datetime
    inicio_seguinte: datetime
    horas_descanso: float
    dias_folga_no_meio: int
    minimo_exigido_horas: float
    conforme: bool
    motivo: str = ""


@dataclass
class AvaliacaoDescansoSemanal:
    semana_indice: int
    data_inicio: date
    data_fim: date
    folgas_na_semana: int
    minimo_folgas_exigido: int
    horas_maior_descanso_continuo: float
    conforme: bool
    observacao: str = ""
    incompleta: bool = False


def calcular_descansos_entre_turnos(
    escala: Escala,
    profissional: Profissional,
    regras: ConjuntoRegras,
) -> list[IntervaloDescansoEntreTurnos]:
    """Calcula o descanso real (em horas exatas) entre cada par consecutivo de turnos do profissional."""
    datas = datas_da_escala(escala.data_inicio, escala.num_semanas)
    mapa = {
        a.data: a
        for a in escala.atribuicoes
        if a.profissional_id == profissional.id
    }

    turnos_ord: list[tuple[date, Atribuicao, datetime, datetime]] = []
    for d in datas:
        a = mapa.get(d)
        if a and a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None:
            ini, fim = inicio_fim_reais(d, a.hora_inicio_min, a.duracao_presenca_min)
            turnos_ord.append((d, a, ini, fim))

    resultados: list[IntervaloDescansoEntreTurnos] = []
    eh_12x36 = profissional.regime_jornada == "12x36" or escala.regime_padrao == "12x36"

    for i in range(len(turnos_ord) - 1):
        d1, _a1, _ini1, fim1 = turnos_ord[i]
        d2, _a2, ini2, _fim2 = turnos_ord[i + 1]

        gap_horas = (ini2 - fim1).total_seconds() / 3600.0
        # Conta quantos dias civis de folga explícita existem entre d1 e d2
        folgas_meio = 0
        from datetime import timedelta
        cursor = d1 + timedelta(days=1)
        while cursor < d2:
            at = mapa.get(cursor)
            if at and at.tipo_bloco.eh_descanso_semanal:
                folgas_meio += 1
            cursor += timedelta(days=1)

        interjornada_min = float(
            regras.obter_valor(
                "DESCANSO_INTERJORNADA_001",
                11.0,
                data_ref=d2,
                categoria=profissional.categoria,
                regime=profissional.regime_jornada,
            )
        )
        horas_por_folga = float(
            regras.obter_valor(
                "DESCANSO_SEMANAL_HORAS_POR_FOLGA",
                24.0,
                data_ref=d2,
                categoria=profissional.categoria,
                regime=profissional.regime_jornada,
            )
        )

        if eh_12x36:
            minimo_exigido = float(
                regras.obter_valor(
                    "REGIME_12X36_DESCANSO",
                    36.0,
                    data_ref=d2,
                    categoria=profissional.categoria,
                    regime="12x36",
                )
            )
        elif folgas_meio > 0:
            # Conforme Portaria MTE 2.041/2026 e análise do projeto: 11h + k * 24h
            minimo_exigido = interjornada_min + folgas_meio * horas_por_folga
        else:
            minimo_exigido = interjornada_min

        conforme = gap_horas >= (minimo_exigido - 1e-6)
        motivo = ""
        if not conforme:
            h_disp = int(gap_horas)
            m_disp = int(round((gap_horas - h_disp) * 60))
            if eh_12x36:
                motivo = (
                    f"Descanso 12x36 insuficiente: {h_disp}h{m_disp:02d} disponíveis; "
                    f"mínimo configurado de {minimo_exigido:.0f}h."
                )
            elif folgas_meio > 0:
                motivo = (
                    f"Descanso com {folgas_meio} folga(s) insuficiente: {h_disp}h{m_disp:02d} disponíveis; "
                    f"regra exige {minimo_exigido:.0f}h ({interjornada_min:.0f}h interjornada + "
                    f"{folgas_meio}×{horas_por_folga:.0f}h repouso)."
                )
            else:
                motivo = (
                    f"Descanso entre jornadas insuficiente: {h_disp}h{m_disp:02d} disponíveis; "
                    f"regra configurada exige pelo menos {minimo_exigido:.0f} horas."
                )

        resultados.append(
            IntervaloDescansoEntreTurnos(
                profissional_id=profissional.id,
                data_turno_anterior=d1,
                data_turno_seguinte=d2,
                fim_anterior=fim1,
                inicio_seguinte=ini2,
                horas_descanso=gap_horas,
                dias_folga_no_meio=folgas_meio,
                minimo_exigido_horas=minimo_exigido,
                conforme=conforme,
                motivo=motivo,
            )
        )

    return resultados


def avaliar_descanso_semanal(
    escala: Escala,
    profissional: Profissional,
    regras: ConjuntoRegras,
) -> list[AvaliacaoDescansoSemanal]:
    """Avalia o cumprimento dos repousos semanais em cada semana civil da escala."""
    datas = datas_da_escala(escala.data_inicio, escala.num_semanas)
    semanas = agrupar_por_semana_civil(datas)
    mapa = {
        a.data: a
        for a in escala.atribuicoes
        if a.profissional_id == profissional.id
    }
    descansos = calcular_descansos_entre_turnos(escala, profissional, regras)

    eh_12x36 = profissional.regime_jornada == "12x36" or escala.regime_padrao == "12x36"
    avaliacoes: list[AvaliacaoDescansoSemanal] = []

    for idx, sem_datas in enumerate(semanas, start=1):
        d_ini, d_fim = sem_datas[0], sem_datas[-1]
        # Usa a última data da semana como referência de vigência (ex.: semana que contém 16/12/2026)
        min_folgas, _ = regras.repousos_semanais_minimos(
            d_fim,
            categoria=profissional.categoria,
            regime=profissional.regime_jornada,
        )
        folgas = sum(
            1 for d in sem_datas
            if d in mapa and mapa[d].tipo_bloco.eh_descanso_semanal
        )
        dias_trabalho = sum(
            1 for d in sem_datas
            if d in mapa and mapa[d].tipo_bloco == TipoBloco.TURNO
        )
        dias_ausencia = sum(
            1 for d in sem_datas
            if d in mapa and mapa[d].tipo_bloco.eh_ausencia
        )
        dias_vazios = sum(1 for d in sem_datas if d not in mapa)

        # Maior bloco contínuo de descanso tocando a semana
        gaps_sem = [
            it.horas_descanso
            for it in descansos
            if (d_ini <= it.data_turno_anterior <= d_fim) or (d_ini <= it.data_turno_seguinte <= d_fim)
        ]
        maior_gap = max(gaps_sem) if gaps_sem else (24.0 * folgas)

        incompleta = False
        # Se semana completa (7 dias) e profissional não esteve de férias/afastamento a semana toda
        if eh_12x36:
            conforme = True
            obs = "Regime 12x36: repouso semanal avaliado sob regra condicional específica."
        elif len(sem_datas) < 7:
            conforme = True
            obs = "Semana parcial no recorte da escala."
        elif dias_trabalho == 0 and dias_ausencia > 0:
            conforme = True
            obs = "Profissional em férias/afastamento na semana."
        else:
            # Verifica se há folgas suficientes E se não há quebra do descanso contínuo exigido
            falhas_gap = [
                it for it in descansos
                if not it.conforme and it.dias_folga_no_meio > 0
                and (d_ini <= it.data_turno_anterior <= d_fim or d_ini <= it.data_turno_seguinte <= d_fim)
            ]
            if (folgas + dias_vazios) < min_folgas:
                conforme = False
                obs = (
                    f"Apenas {folgas} folga(s) na semana (e {dias_vazios} célula(s) vazia(s)); "
                    f"mínimo vigente exige {min_folgas} repousos semanais."
                )
            elif folgas < min_folgas and dias_vazios > 0:
                conforme = True
                incompleta = True
                obs = (
                    f"Semana em montagem ({folgas}/{min_folgas} folgas definidas, {dias_vazios} dia(s) sem bloco); "
                    f"preencha as folgas restantes para fechar a validação."
                )
            elif falhas_gap:
                conforme = False
                obs = falhas_gap[0].motivo
            else:
                conforme = True
                obs = f"{folgas} folgas regulares (maior descanso contínuo: {maior_gap:.1f}h)."

        avaliacoes.append(
            AvaliacaoDescansoSemanal(
                semana_indice=idx,
                data_inicio=d_ini,
                data_fim=d_fim,
                folgas_na_semana=folgas,
                minimo_folgas_exigido=min_folgas,
                horas_maior_descanso_continuo=maior_gap,
                conforme=conforme,
                observacao=obs,
                incompleta=incompleta,
            )
        )

    return avaliacoes
