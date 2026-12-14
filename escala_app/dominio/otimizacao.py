"""Algoritmo de geração automática e otimização de rodízios com classificação de restrições."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    FaixaDemanda,
    IntervaloBloco,
    OrigemAtribuicao,
    Profissional,
    Semaforo,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import formatar_faixa_curta
from escala_app.dominio.validacao import validar_escala

# Sequência canônica de pares de folga do Modelo F (recua 1 par por semana — garante max 5 dias seguidos!)
# Ordem: Sáb+Dom (5,6) -> Sex+Sáb (4,5) -> Qui+Sex (3,4) -> Qua+Qui (2,3) -> Ter+Qua (1,2) -> Seg+Ter (0,1) -> Dom+Seg (6,0)
PARES_FOLGA_CANONICOS: list[tuple[int, int]] = [
    (5, 6),  # Sáb + Dom
    (4, 5),  # Sex + Sáb
    (3, 4),  # Qui + Sex
    (2, 3),  # Qua + Qui
    (1, 2),  # Ter + Qua
    (0, 1),  # Seg + Ter
    (6, 0),  # Dom + Seg (folga Seg na semana e Dom da mesma semana civil)
]

# Quando domingo é folga obrigatória para todos, a 2ª folga rotaciona entre Sábado e Segunda
PARES_FOLGA_DOMINGO_OBRIGATORIO: list[tuple[int, int]] = [
    (5, 6),  # Sáb + Dom
    (4, 6),  # Sex + Dom
    (3, 6),  # Qui + Dom
    (2, 6),  # Qua + Dom
    (1, 6),  # Ter + Dom
    (0, 6),  # Seg + Dom
]


@dataclass
class ParametrosGeracao:
    nome_escala: str
    data_inicio: date
    profissionais: list[Profissional]
    turnos: list[Turno]
    num_semanas: int = 7
    folgas_por_semana: int = 2
    frequencia_rodizio_semanas: int = 1     # 1 = semanal (Modelo F/G), 4 = mensal (Modelo B/C/E), 0 = fixo
    regime: str = "5x2"                     # "5x2" ou "12x36"
    demanda: list[FaixaDemanda] = field(default_factory=list)
    restricoes_individuais: dict[str, dict[str, Any]] = field(default_factory=dict)
    distribuicao_turnos: dict[str, int] | None = None   # {turno_id: quantidade_profissionais}
    preferir_folgas_consecutivas: bool = True
    ondas_intervalo: tuple[int, int, int] = (240, 300, 360)  # 4h, 5h, 6h após a entrada


@dataclass
class ResultadoGeracao:
    sucesso: bool
    escala: Escala | None
    mensagem: str
    restricoes_obrigatorias_impeditivas: list[str] = field(default_factory=list)
    restricoes_condicionais: list[str] = field(default_factory=list)
    preferencias_flexibilizadas: list[str] = field(default_factory=list)
    nota_qualidade: float = 0.0
    semaforo: Semaforo = Semaforo.CINZA


def criar_atribuicao_de_turno(
    profissional_id: str,
    dia: date,
    turno: Turno,
    onda_offset_min: int | None = None,
    origem: OrigemAtribuicao = OrigemAtribuicao.AUTOMATICO,
) -> Atribuicao:
    """Constrói uma Atribuicao a partir de um Turno e da onda de intervalo."""
    offset = onda_offset_min if onda_offset_min is not None else turno.intervalo_offset_min
    # Garante que o intervalo cabe dentro do turno
    if turno.duracao_presenca_min > turno.intervalo_min > 0:
        max_offset = max(0, turno.duracao_presenca_min - turno.intervalo_min - 30)
        offset = min(offset, max_offset)
        intervalos = [
            IntervaloBloco(
                inicio_offset_min=offset,
                duracao_min=turno.intervalo_min,
                gozado=turno.intervalo_gozado,
                desconta_jornada=turno.intervalo_gozado,
            )
        ]
    else:
        intervalos = []

    rotulo = turno.codigo or formatar_faixa_curta(turno.hora_inicio_min, turno.duracao_presenca_min)
    return Atribuicao(
        id=novo_id("atr_"),
        profissional_id=profissional_id,
        data=dia,
        tipo_bloco=TipoBloco.TURNO,
        turno_id=turno.id,
        rotulo=rotulo,
        hora_inicio_min=turno.hora_inicio_min,
        duracao_presenca_min=turno.duracao_presenca_min,
        intervalos=intervalos,
        cor_hex=turno.cor_hex,
        origem=origem,
    )


def criar_atribuicao_folga(
    profissional_id: str,
    dia: date,
    tipo: TipoBloco = TipoBloco.FOLGA,
    origem: OrigemAtribuicao = OrigemAtribuicao.AUTOMATICO,
) -> Atribuicao:
    rotulos = {
        TipoBloco.FOLGA: "F",
        TipoBloco.FOLGA_COMPENSATORIA: "FC",
        TipoBloco.FERIADO: "FER",
        TipoBloco.FERIAS: "FÉR",
        TipoBloco.AFASTAMENTO: "AFA",
    }
    cores = {
        TipoBloco.FOLGA: "#3D4250",
        TipoBloco.FOLGA_COMPENSATORIA: "#4A5568",
        TipoBloco.FERIADO: "#A63A4B",
        TipoBloco.FERIAS: "#2E7D6B",
        TipoBloco.AFASTAMENTO: "#7A4B2E",
    }
    return Atribuicao(
        id=novo_id("atr_"),
        profissional_id=profissional_id,
        data=dia,
        tipo_bloco=tipo,
        rotulo=rotulos.get(tipo, "F"),
        hora_inicio_min=None,
        duracao_presenca_min=0,
        intervalos=[],
        cor_hex=cores.get(tipo, "#3D4250"),
        origem=origem,
    )


def _verificar_viabilidade_matematica(
    params: ParametrosGeracao,
    regras: ConjuntoRegras,
) -> tuple[list[str], list[str]]:
    """Verifica antes da busca se as restrições obrigatórias são matematicamente viáveis."""
    impeditivas: list[str] = []
    condicionais: list[str] = []

    if not params.profissionais:
        impeditivas.append("Nenhum profissional informado para compor a escala.")
    if not params.turnos:
        impeditivas.append("Nenhum turno disponível foi configurado.")
    if params.num_semanas < 1:
        impeditivas.append("A duração do ciclo deve ter ao menos 1 semana.")

    if impeditivas:
        return impeditivas, condicionais

    data_ref = params.data_inicio + timedelta(days=params.num_semanas * 7 - 1)
    lim_sem_h, _ = regras.limite_semanal_horas(data_ref, regime=params.regime)
    lim_dia_h, _ = regras.limite_diario_horas(data_ref, regime=params.regime)
    min_folgas, _ = regras.repousos_semanais_minimos(data_ref, regime=params.regime)

    if params.regime != "12x36":
        if params.folgas_por_semana < min_folgas:
            impeditivas.append(
                f"Restrição obrigatória violada: solicitadas {params.folgas_por_semana} folga(s)/semana, "
                f"mas a regra vigente em {data_ref.strftime('%d/%m/%Y')} exige no mínimo {min_folgas} repousos semanais."
            )

        dias_trab_sem = 7 - params.folgas_por_semana
        turnos_validos = []
        for t in params.turnos:
            efet_h = t.jornada_efetiva_min / 60.0
            if efet_h <= lim_dia_h + 1e-6 and (efet_h * dias_trab_sem) <= lim_sem_h + 1e-6:
                turnos_validos.append(t)
        if not turnos_validos:
            impeditivas.append(
                f"Nenhum turno configurado respeita simultaneamente o teto diário de {lim_dia_h:.2f}h "
                f"e o teto semanal de {lim_sem_h:.2f}h em {dias_trab_sem} dias/semana."
            )
    else:
        cct_ok = bool(regras.obter_valor("CCT_12X36_AUTORIZADA", False, data_ref=data_ref, regime="12x36"))
        if not cct_ok:
            condicionais.append(
                "Regime 12x36 selecionado sem CCT/ACT válida cadastrada — a escala gerada ficará como CONDICIONAL (amarela)."
            )

    # Verifica demanda mínima contra capacidade máxima teórica de profissionais
    if params.demanda:
        n_profs = len(params.profissionais)
        max_por_dia = (n_profs // 2) if params.regime == "12x36" else int((n_profs * (7 - params.folgas_por_semana)) // 7)
        for fd in params.demanda:
            if fd.minimo_profissionais is not None and fd.minimo_profissionais > max_por_dia:
                impeditivas.append(
                    f"Demanda inviável na faixa {fd.hora_inicio_min // 60:02d}h–{fd.hora_fim_min // 60:02d}h: "
                    f"exigidas {fd.minimo_profissionais} profissionais simultâneas, mas com {n_profs} profissionais "
                    f"no regime {params.regime} há no máximo {max_por_dia} escaladas por dia."
                )

        # Verifica se há pelo menos um turno cobrindo cada faixa com demanda > 0
        for fd in params.demanda:
            if fd.minimo_profissionais and fd.minimo_profissionais > 0:
                cobre = any(
                    t.hora_inicio_min <= fd.hora_inicio_min and (t.hora_inicio_min + t.duracao_presenca_min) >= fd.hora_fim_min
                    for t in params.turnos
                )
                if not cobre:
                    # Verifica cobertura combinada minuto a minuto
                    minutos_cobertos = all(
                        any(
                            t.hora_inicio_min <= m < (t.hora_inicio_min + t.duracao_presenca_min)
                            for t in params.turnos
                        )
                        for m in range(fd.hora_inicio_min, fd.hora_fim_min, 30)
                    )
                    if not minutos_cobertos:
                        impeditivas.append(
                            f"Faixa {fd.hora_inicio_min // 60:02d}h–{fd.hora_fim_min // 60:02d}h possui demanda "
                            f"mínima de {fd.minimo_profissionais}, mas os turnos disponíveis não cobrem todo esse horário."
                        )

    return impeditivas, condicionais


def _alocar_profissionais_em_turnos(
    profissionais: list[Profissional],
    turnos: list[Turno],
    distribuicao_explicita: dict[str, int] | None,
    demanda: list[FaixaDemanda],
) -> dict[str, Turno]:
    """Define qual turno fixo cada profissional opera (preservando preferência quando possível)."""
    n = len(profissionais)
    k = len(turnos)
    alocacao: dict[str, Turno] = {}

    if distribuicao_explicita:
        fila_turnos: list[Turno] = []
        mapa_t = {t.id: t for t in turnos}
        for tid, qtd in distribuicao_explicita.items():
            if tid in mapa_t:
                fila_turnos.extend([mapa_t[tid]] * qtd)
        while len(fila_turnos) < n:
            fila_turnos.append(turnos[len(fila_turnos) % k])
        for p, t in zip(profissionais, fila_turnos):
            alocacao[p.id] = t
        return alocacao

    # Se há demanda configurada, pondera distribuição conforme demanda nas horas de cada turno
    if demanda and any(d.minimo_profissionais for d in demanda):
        pesos: list[float] = []
        for t in turnos:
            peso = 1.0
            for d in demanda:
                if d.minimo_profissionais and t.hora_inicio_min < d.hora_fim_min and (t.hora_inicio_min + t.duracao_presenca_min) > d.hora_inicio_min:
                    peso += float(d.minimo_profissionais)
            pesos.append(peso)
        soma_p = sum(pesos)
        qtds = [max(1, int(round(n * p / soma_p))) for p in pesos]
        while sum(qtds) > n:
            idx = max(range(k), key=lambda i: qtds[i])
            qtds[idx] -= 1
        while sum(qtds) < n:
            idx = max(range(k), key=lambda i: pesos[i] / max(1, qtds[i]))
            qtds[idx] += 1
        fila: list[Turno] = []
        for t, q in zip(turnos, qtds):
            fila.extend([t] * q)
        for p, t in zip(profissionais, fila):
            alocacao[p.id] = t
        return alocacao

    # Distribuição balanceada entre turnos disponíveis
    base, resto = divmod(n, k)
    idx_p = 0
    for i, t in enumerate(turnos):
        qtd = base + (1 if i < resto else 0)
        for _ in range(qtd):
            alocacao[profissionais[idx_p].id] = t
            idx_p += 1
    return alocacao


def gerar_escala_automatica(
    params: ParametrosGeracao,
    regras: ConjuntoRegras,
) -> ResultadoGeracao:
    """Gera automaticamente uma escala otimizada respeitando restrições obrigatórias e explicando inviabilidades."""
    impeditivas, condicionais = _verificar_viabilidade_matematica(params, regras)
    if impeditivas:
        return ResultadoGeracao(
            sucesso=False,
            escala=None,
            mensagem="Não foi possível gerar escala viável com as restrições obrigatórias informadas.",
            restricoes_obrigatorias_impeditivas=impeditivas,
            restricoes_condicionais=condicionais,
            semaforo=Semaforo.VERMELHO,
        )

    preferencias_flex: list[str] = []
    # Alinha data de início para segunda-feira se necessário apenas na lógica de semana civil
    escala = Escala(
        id=novo_id("esc_"),
        nome=params.nome_escala,
        data_inicio=params.data_inicio,
        num_semanas=params.num_semanas,
        semana_inicial=1,
        ciclo_repeticao_semanas=params.num_semanas,
        regime_padrao=params.regime,
        profissionais=[Profissional.from_dict(p.to_dict()) for p in params.profissionais],
        turnos=[Turno.from_dict(t.to_dict()) for t in params.turnos],
        demanda=[FaixaDemanda.from_dict(f.to_dict()) for f in params.demanda],
        versao_regras_aplicada=regras.versao,
        descricao="Gerada automaticamente pelo motor de otimização de rodízios.",
    )

    alocacao_turno = _alocar_profissionais_em_turnos(
        escala.profissionais,
        escala.turnos,
        params.distribuicao_turnos,
        params.demanda,
    )

    # Agrupa profissionais por turno para escalonar fases de folga e ondas de intervalo de modo equilibrado
    por_turno: dict[str, list[Profissional]] = {}
    for p in escala.profissionais:
        t = alocacao_turno[p.id]
        p.regime_jornada = params.regime
        p.turno_preferencial_id = t.id
        por_turno.setdefault(t.id, []).append(p)

    ondas = params.ondas_intervalo or (240, 300, 360)
    domingo_obrig = bool(regras.obter_valor("DESCANSO_DOMINGO_OBRIGATORIO", False, data_ref=params.data_inicio, regime=params.regime))

    if params.regime == "12x36":
        # Divide cada turno em Grupo X (dias pares) e Grupo Y (dias ímpares), respeitando domingo obrigatório se ativo
        for tid, grupo in por_turno.items():
            turno = next(t for t in escala.turnos if t.id == tid)
            for idx, p in enumerate(grupo):
                paridade = idx % 2
                p.onda_intervalo = idx % len(ondas)
                offset_iv = ondas[p.onda_intervalo]
                for d_off in range(params.num_semanas * 7):
                    dia = params.data_inicio + timedelta(days=d_off)
                    if domingo_obrig and dia.weekday() == 6:
                        escala.atribuicoes.append(criar_atribuicao_folga(p.id, dia))
                    elif d_off % 2 == paridade:
                        escala.atribuicoes.append(
                            criar_atribuicao_de_turno(p.id, dia, turno, onda_offset_min=offset_iv)
                        )
                    else:
                        escala.atribuicoes.append(criar_atribuicao_folga(p.id, dia))
    else:
        # Escala 5x2 (ou com folgas configuráveis) com balanceamento de fases por dia da semana
        pares_uso = PARES_FOLGA_DOMINGO_OBRIGATORIO if domingo_obrig else PARES_FOLGA_CANONICOS
        contagem_folgas_dia = [0] * 7
        fases_iniciais: dict[str, int] = {}

        for tid, grupo in por_turno.items():
            contagem_turno_dia = [0] * 7
            for idx, p in enumerate(grupo):
                p.onda_intervalo = idx % len(ondas)
                rest = params.restricoes_individuais.get(p.id, {})
                folga_fixa = rest.get("dia_folga_obrigatorio")  # 0..6

                candidatas = list(range(len(pares_uso)))
                if folga_fixa is not None:
                    filtradas = [c for c in candidatas if folga_fixa in pares_uso[c]]
                    if filtradas:
                        candidatas = filtradas

                melhor_fase = min(
                    candidatas,
                    key=lambda c: (
                        contagem_turno_dia[pares_uso[c][0]] + contagem_turno_dia[pares_uso[c][1]],
                        contagem_folgas_dia[pares_uso[c][0]] + contagem_folgas_dia[pares_uso[c][1]],
                        c,
                    ),
                )
                fases_iniciais[p.id] = melhor_fase
                d1, d2 = pares_uso[melhor_fase]
                contagem_turno_dia[d1] += 1
                contagem_turno_dia[d2] += 1
                contagem_folgas_dia[d1] += 1
                contagem_folgas_dia[d2] += 1

        # Constrói todas as semanas aplicando o passo do rodízio
        for p in escala.profissionais:
            turno = alocacao_turno[p.id]
            fase0 = fases_iniciais[p.id]
            offset_iv = ondas[p.onda_intervalo % len(ondas)]
            rest = params.restricoes_individuais.get(p.id, {})
            ferias_dias: set[date] = set(rest.get("ferias_datas", []))
            afast_dias: set[date] = set(rest.get("afastamento_datas", []))

            for sem in range(params.num_semanas):
                if params.frequencia_rodizio_semanas > 0:
                    passos = sem // params.frequencia_rodizio_semanas
                    fase = (fase0 + passos) % len(pares_uso)
                else:
                    fase = fase0

                folgas_wd = set(pares_uso[fase])
                if params.folgas_por_semana > 2:
                    extra = (pares_uso[fase][0] - 1) % 6 if domingo_obrig else (pares_uso[fase][0] - 1) % 7
                    folgas_wd.add(extra)

                for dia_idx in range(7):
                    dia = params.data_inicio + timedelta(days=sem * 7 + dia_idx)
                    if dia in ferias_dias:
                        escala.atribuicoes.append(criar_atribuicao_folga(p.id, dia, TipoBloco.FERIAS))
                    elif dia in afast_dias:
                        escala.atribuicoes.append(criar_atribuicao_folga(p.id, dia, TipoBloco.AFASTAMENTO))
                    elif dia.weekday() in folgas_wd:
                        escala.atribuicoes.append(criar_atribuicao_folga(p.id, dia, TipoBloco.FOLGA))
                    else:
                        escala.atribuicoes.append(
                            criar_atribuicao_de_turno(p.id, dia, turno, onda_offset_min=offset_iv)
                        )

    # Valida solução gerada — nunca produz escala irregular fingindo ser válida!
    val = validar_escala(escala, regras)
    cob = calcular_cobertura_escala(escala)
    pont = calcular_pontuacao_escala(escala, regras, validacao=val, cobertura=cob)

    if val.semaforo_geral == Semaforo.VERMELHO:
        motivos = [f"{a.titulo}: {a.mensagem}" for a in val.alertas if a.nivel == Semaforo.VERMELHO][:5]
        return ResultadoGeracao(
            sucesso=False,
            escala=escala,
            mensagem="A solução encontrada ainda viola regras obrigatórias. Ajuste os parâmetros ou turnos.",
            restricoes_obrigatorias_impeditivas=motivos,
            restricoes_condicionais=condicionais,
            nota_qualidade=pont.nota_final,
            semaforo=val.semaforo_geral,
        )

    if cob.demanda_configurada and cob.faixas_abaixo_demanda > 0:
        preferencias_flex.append(
            f"{cob.faixas_abaixo_demanda} faixa(s) horária(s) ficaram abaixo da demanda mínima no pior dia "
            f"(piso atual: {cob.pior_dia_faixa_2h:.1f}). Considere redistribuir turnos ou aumentar equipe."
        )

    return ResultadoGeracao(
        sucesso=True,
        escala=escala,
        mensagem=(
            f"Escala gerada com sucesso ({len(escala.profissionais)} profissionais, {escala.num_semanas} semana(s), "
            f"nota de qualidade {pont.nota_final:.1f}/100, status {val.semaforo_geral.value.upper()})."
        ),
        restricoes_condicionais=condicionais,
        preferencias_flexibilizadas=preferencias_flex,
        nota_qualidade=pont.nota_final,
        semaforo=val.semaforo_geral,
    )
