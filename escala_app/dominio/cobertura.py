"""Cálculo minuto a minuto de cobertura assistencial, intervalos escalonados e mapa de calor de demanda."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from escala_app.config import HORA_ABERTURA_PADRAO, HORA_FECHAMENTO_PADRAO
from escala_app.dominio.modelos import Escala, FaixaDemanda, TipoBloco
from escala_app.dominio.tempo import datas_da_escala, min_relogio_para_hm


class SituacaoCobertura(str, Enum):
    NAO_AVALIADO = "nao_avaliado"    # Demanda mínima não configurada (nunca inventar!)
    ABAIXO = "abaixo"                # Cobertura abaixo do mínimo configurado
    DENTRO = "dentro"                # Cobertura dentro da demanda configurada
    ACIMA = "acima"                  # Cobertura acima do ideal (ou +2 sobre o mínimo)


@dataclass
class FaixaCoberturaResultado:
    hora_inicio_min: int
    hora_fim_min: int
    rotulo: str
    escaladas_media: float
    em_intervalo_media: float
    trabalhando_media: float
    folga_media_dia: float
    pior_dia_trabalhando: float
    melhor_dia_trabalhando: float
    minimo_minuto_critico: int
    demanda_minima: int | None
    situacao: SituacaoCobertura


@dataclass
class FluxoMinutoDia:
    data: date
    hora_inicio: int
    hora_fim: int
    trabalhando_por_hora: dict[int, float] = field(default_factory=dict)
    em_intervalo_por_hora: dict[int, float] = field(default_factory=dict)
    escaladas_por_hora: dict[int, float] = field(default_factory=dict)
    quem_trabalha_por_hora: dict[int, list[str]] = field(default_factory=dict)
    quem_entra_por_hora: dict[int, list[str]] = field(default_factory=dict)
    quem_sai_por_hora: dict[int, list[str]] = field(default_factory=dict)
    quem_intervalo_por_hora: dict[int, list[str]] = field(default_factory=dict)
    minimo_por_hora: dict[int, int] = field(default_factory=dict)
    demanda_por_hora: dict[int, int | None] = field(default_factory=dict)
    situacao_por_hora: dict[int, SituacaoCobertura] = field(default_factory=dict)


@dataclass
class ResultadoCobertura:
    faixas_1h: list[FaixaCoberturaResultado] = field(default_factory=list)
    faixas_2h: list[FaixaCoberturaResultado] = field(default_factory=list)
    demanda_configurada: bool = False
    media_trabalhando_geral: float = 0.0
    piso_faixa_2h: float = 0.0
    pico_faixa_2h: float = 0.0
    pior_dia_faixa_2h: float = 0.0
    minimo_minuto_global: int = 0
    faixas_abaixo_demanda: int = 0
    cenarios_abaixo_n: dict[int, int] = field(default_factory=dict)   # {4: x, 5: y, 6: z, 7: w}


def _demanda_para_faixa(
    demandas: list[FaixaDemanda],
    inicio_min: int,
    fim_min: int,
    dia_semana: int | None = None,
) -> tuple[int | None, int | None]:
    """Busca demanda mínima e ideal configuradas para a faixa. Se não houver, retorna (None, None)."""
    minimos: list[int] = []
    ideais: list[int] = []
    for d in demandas:
        if d.minimo_profissionais is None:
            continue
        if dia_semana is not None and d.dia_semana is not None and d.dia_semana != dia_semana:
            continue
        # Sobreposição de intervalos
        if d.hora_inicio_min < fim_min and d.hora_fim_min > inicio_min:
            minimos.append(d.minimo_profissionais)
            if d.ideal_profissionais is not None:
                ideais.append(d.ideal_profissionais)
    if not minimos:
        return None, None
    return max(minimos), (max(ideais) if ideais else None)


def _classificar_cobertura(
    trabalhando: float,
    demanda_min: int | None,
    demanda_ideal: int | None = None,
) -> SituacaoCobertura:
    if demanda_min is None:
        return SituacaoCobertura.NAO_AVALIADO
    if trabalhando + 1e-6 < demanda_min:
        return SituacaoCobertura.ABAIXO
    teto_acima = demanda_ideal if demanda_ideal is not None else (demanda_min + 2)
    if trabalhando > teto_acima + 1e-6:
        return SituacaoCobertura.ACIMA
    return SituacaoCobertura.DENTRO


def _calcular_vetores_dia(escala: Escala, dia: date) -> tuple[list[int], list[int], int]:
    """Retorna (escaladas[1440], em_intervalo[1440], folgas_no_dia) minuto a minuto para `dia`."""
    escaladas = [0] * 1440
    intervalo = [0] * 1440
    folgas = 0

    from datetime import timedelta
    dia_anterior = dia - timedelta(days=1)

    for a in escala.atribuicoes:
        if a.data == dia:
            if a.tipo_bloco.eh_descanso_semanal:
                folgas += 1
            elif a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None:
                ini = a.hora_inicio_min
                fim = min(1440, ini + a.duracao_presenca_min)
                for m in range(max(0, ini), fim):
                    escaladas[m] += 1
                for iv in a.intervalos:
                    if not iv.gozado:
                        continue
                    iv_ini = ini + iv.inicio_offset_min
                    iv_fim = min(1440, iv_ini + iv.duracao_min)
                    for m in range(max(0, iv_ini), iv_fim):
                        intervalo[m] += 1
        elif a.data == dia_anterior and a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None:
            # Turno do dia anterior que atravessou a meia-noite
            fim_abs = a.hora_inicio_min + a.duracao_presenca_min
            if fim_abs > 1440:
                fim_hoje = min(1440, fim_abs - 1440)
                for m in range(0, fim_hoje):
                    escaladas[m] += 1
                for iv in a.intervalos:
                    if not iv.gozado:
                        continue
                    iv_ini_abs = a.hora_inicio_min + iv.inicio_offset_min
                    iv_fim_abs = iv_ini_abs + iv.duracao_min
                    if iv_fim_abs > 1440:
                        for m in range(max(0, iv_ini_abs - 1440), min(1440, iv_fim_abs - 1440)):
                            intervalo[m] += 1

    return escaladas, intervalo, folgas


def calcular_cobertura_escala(
    escala: Escala,
    datas_recorte: list[date] | None = None,
    hora_abertura: int = HORA_ABERTURA_PADRAO,
    hora_fechamento: int = HORA_FECHAMENTO_PADRAO,
) -> ResultadoCobertura:
    """Calcula cobertura minuto a minuto nas faixas de 1h e 2h para o recorte informado (ou ciclo completo)."""
    datas = datas_recorte if datas_recorte is not None else datas_da_escala(escala.data_inicio, escala.num_semanas)
    if not datas:
        return ResultadoCobertura()

    vetores_por_dia = [_calcular_vetores_dia(escala, d) for d in datas]
    media_folgas = sum(v[2] for v in vetores_por_dia) / len(vetores_por_dia)
    demanda_configurada = any(d.minimo_profissionais is not None for d in escala.demanda)

    def _agregar_faixas(passo_horas: int) -> list[FaixaCoberturaResultado]:
        lista: list[FaixaCoberturaResultado] = []
        for h in range(hora_abertura, hora_fechamento, passo_horas):
            ini_m = h * 60
            fim_m = min(hora_fechamento * 60, (h + passo_horas) * 60)
            dur = fim_m - ini_m
            if dur <= 0:
                continue

            esc_dias: list[float] = []
            int_dias: list[float] = []
            trab_dias: list[float] = []
            min_critico = 10**9

            for esc_v, int_v, _ in vetores_por_dia:
                soma_esc = sum(esc_v[ini_m:fim_m])
                soma_int = sum(int_v[ini_m:fim_m])
                soma_trab = soma_esc - soma_int
                esc_dias.append(soma_esc / dur)
                int_dias.append(soma_int / dur)
                trab_dias.append(soma_trab / dur)
                for m in range(ini_m, fim_m):
                    t_m = esc_v[m] - int_v[m]
                    if t_m < min_critico:
                        min_critico = t_m

            esc_med = sum(esc_dias) / len(esc_dias)
            int_med = sum(int_dias) / len(int_dias)
            trab_med = sum(trab_dias) / len(trab_dias)
            pior_dia = min(trab_dias)
            melhor_dia = max(trab_dias)
            dem_min, dem_ideal = _demanda_para_faixa(escala.demanda, ini_m, fim_m)
            # Classifica usando pior dia quando houver demanda configurada (garante piso real)
            sit = _classificar_cobertura(pior_dia if dem_min is not None else trab_med, dem_min, dem_ideal)

            rotulo = f"{h:02d}h–{fim_m // 60:02d}h"
            lista.append(
                FaixaCoberturaResultado(
                    hora_inicio_min=ini_m,
                    hora_fim_min=fim_m,
                    rotulo=rotulo,
                    escaladas_media=round(esc_med, 2),
                    em_intervalo_media=round(int_med, 2),
                    trabalhando_media=round(trab_med, 2),
                    folga_media_dia=round(media_folgas, 2),
                    pior_dia_trabalhando=round(pior_dia, 2),
                    melhor_dia_trabalhando=round(melhor_dia, 2),
                    minimo_minuto_critico=0 if min_critico == 10**9 else min_critico,
                    demanda_minima=dem_min,
                    situacao=sit,
                )
            )
        return lista

    faixas_1h = _agregar_faixas(1)
    faixas_2h = _agregar_faixas(2)

    piso_2h = min((f.trabalhando_media for f in faixas_2h), default=0.0)
    pico_2h = max((f.trabalhando_media for f in faixas_2h), default=0.0)
    pior_2h = min((f.pior_dia_trabalhando for f in faixas_2h), default=0.0)
    min_global = min((f.minimo_minuto_critico for f in faixas_2h), default=0)
    media_geral = sum(f.trabalhando_media for f in faixas_2h) / len(faixas_2h) if faixas_2h else 0.0
    abaixo_dem = sum(1 for f in faixas_1h if f.situacao == SituacaoCobertura.ABAIXO)

    cenarios = {
        n: sum(1 for f in faixas_2h if f.pior_dia_trabalhando + 1e-6 < n)
        for n in (4, 5, 6, 7)
    }

    return ResultadoCobertura(
        faixas_1h=faixas_1h,
        faixas_2h=faixas_2h,
        demanda_configurada=demanda_configurada,
        media_trabalhando_geral=round(media_geral, 2),
        piso_faixa_2h=round(piso_2h, 2),
        pico_faixa_2h=round(pico_2h, 2),
        pior_dia_faixa_2h=round(pior_2h, 2),
        minimo_minuto_global=min_global,
        faixas_abaixo_demanda=abaixo_dem,
        cenarios_abaixo_n=cenarios,
    )


def calcular_fluxo_dia(
    escala: Escala,
    dia: date,
    hora_abertura: int = HORA_ABERTURA_PADRAO,
    hora_fechamento: int = HORA_FECHAMENTO_PADRAO,
) -> FluxoMinutoDia:
    """Calcula a linha do tempo detalhada de um único dia (quem trabalha, entra, sai e faz intervalo por hora)."""
    fluxo = FluxoMinutoDia(data=dia, hora_inicio=hora_abertura, hora_fim=hora_fechamento)
    prof_map = {p.id: f"{p.codigo} ({p.nome})" if p.nome != p.codigo else p.codigo for p in escala.profissionais}
    atrib_dia = [a for a in escala.atribuicoes if a.data == dia and a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None]

    esc_v, int_v, _ = _calcular_vetores_dia(escala, dia)

    for h in range(hora_abertura, hora_fechamento):
        ini_m = h * 60
        fim_m = (h + 1) * 60
        soma_esc = sum(esc_v[ini_m:fim_m]) / 60.0
        soma_int = sum(int_v[ini_m:fim_m]) / 60.0
        trab = soma_esc - soma_int
        min_h = min((esc_v[m] - int_v[m]) for m in range(ini_m, fim_m))

        fluxo.escaladas_por_hora[h] = round(soma_esc, 2)
        fluxo.em_intervalo_por_hora[h] = round(soma_int, 2)
        fluxo.trabalhando_por_hora[h] = round(trab, 2)
        fluxo.minimo_por_hora[h] = min_h

        dem_min, dem_ideal = _demanda_para_faixa(escala.demanda, ini_m, fim_m, dia_semana=dia.weekday())
        fluxo.demanda_por_hora[h] = dem_min
        fluxo.situacao_por_hora[h] = _classificar_cobertura(min_h if dem_min is not None else trab, dem_min, dem_ideal)

        trabalhando_lista: list[str] = []
        entrando_lista: list[str] = []
        saindo_lista: list[str] = []
        intervalo_lista: list[str] = []

        for a in atrib_dia:
            nome = prof_map.get(a.profissional_id, a.profissional_id)
            a_ini = a.hora_inicio_min or 0
            a_fim = a_ini + a.duracao_presenca_min
            if ini_m <= a_ini < fim_m:
                entrando_lista.append(f"{nome} ({min_relogio_para_hm(a_ini)})")
            if ini_m < a_fim <= fim_m:
                saindo_lista.append(f"{nome} ({min_relogio_para_hm(a_fim)})")
            if a_ini < fim_m and a_fim > ini_m:
                em_iv = False
                for iv in a.intervalos:
                    if not iv.gozado:
                        continue
                    iv_ini = a_ini + iv.inicio_offset_min
                    iv_fim = iv_ini + iv.duracao_min
                    if iv_ini < fim_m and iv_fim > ini_m:
                        em_iv = True
                        intervalo_lista.append(f"{nome} ({min_relogio_para_hm(iv_ini)}–{min_relogio_para_hm(iv_fim)})")
                if not em_iv:
                    trabalhando_lista.append(nome)

        fluxo.quem_trabalha_por_hora[h] = trabalhando_lista
        fluxo.quem_entra_por_hora[h] = entrando_lista
        fluxo.quem_sai_por_hora[h] = saindo_lista
        fluxo.quem_intervalo_por_hora[h] = intervalo_lista

    return fluxo
