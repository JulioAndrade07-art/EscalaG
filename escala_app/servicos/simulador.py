"""Simulador 'E Se?': testa faltas, férias, trocas de turno, ajuste de entrada e aumento de demanda sem alterar a original."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from escala_app.dominio.cobertura import (
    ResultadoCobertura,
    SituacaoCobertura,
    calcular_cobertura_escala,
    calcular_fluxo_dia,
)
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    FaixaDemanda,
    OrigemAtribuicao,
    Semaforo,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.otimizacao import criar_atribuicao_de_turno, criar_atribuicao_folga
from escala_app.dominio.pontuacao import PontuacaoEscala, calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import formatar_faixa_curta, min_relogio_para_hm
from escala_app.dominio.validacao import ResultadoValidacao, validar_atribuicao_candidata, validar_escala


@dataclass
class SugestaoSubstituicao:
    profissional_id: str
    profissional_codigo: str
    profissional_nome: str
    data: date
    acao: str
    turno_sugerido_rotulo: str
    semaforo_pos_troca: Semaforo
    impacto_alteracoes: int
    melhoria_cobertura: str
    atribuicao_proposta: Atribuicao


@dataclass
class ResultadoSimulacao:
    titulo: str
    descricao: str
    escala_original: Escala
    escala_simulada: Escala
    validacao_original: ResultadoValidacao
    validacao_simulada: ResultadoValidacao
    cobertura_original: ResultadoCobertura
    cobertura_simulada: ResultadoCobertura
    pontuacao_original: PontuacaoEscala
    pontuacao_simulada: PontuacaoEscala
    horarios_descobertos: list[str] = field(default_factory=list)
    sugestoes: list[SugestaoSubstituicao] = field(default_factory=list)

    def resumo_comparacao(self) -> dict[str, Any]:
        return {
            "titulo": self.titulo,
            "semaforo_original": self.validacao_original.semaforo_geral.value,
            "semaforo_simulado": self.validacao_simulada.semaforo_geral.value,
            "nota_original": self.pontuacao_original.nota_final,
            "nota_simulada": self.pontuacao_simulada.nota_final,
            "piso_original": self.cobertura_original.pior_dia_faixa_2h,
            "piso_simulado": self.cobertura_simulada.pior_dia_faixa_2h,
            "alertas_vermelhos_original": self.validacao_original.total_vermelhos,
            "alertas_vermelhos_simulado": self.validacao_simulada.total_vermelhos,
            "horarios_descobertos": self.horarios_descobertos,
            "qtd_sugestoes": len(self.sugestoes),
        }


def _identificar_horarios_descobertos(
    escala_orig: Escala,
    escala_sim: Escala,
    datas_foco: list[date],
) -> list[str]:
    descobertos: list[str] = []
    for d in datas_foco:
        f_orig = calcular_fluxo_dia(escala_orig, d)
        f_sim = calcular_fluxo_dia(escala_sim, d)
        for h in range(f_sim.hora_inicio, f_sim.hora_fim):
            sit = f_sim.situacao_por_hora[h]
            dif = f_sim.trabalhando_por_hora[h] - f_orig.trabalhando_por_hora[h]
            if sit == SituacaoCobertura.ABAIXO:
                descobertos.append(
                    f"{d.strftime('%d/%m')} {h:02d}h–{h+1:02d}h: {f_sim.trabalhando_por_hora[h]:.1f} trabalhando "
                    f"(mínimo exigido: {f_sim.demanda_por_hora[h]})"
                )
            elif dif <= -0.5 and f_sim.trabalhando_por_hora[h] < 4.5:
                descobertos.append(
                    f"{d.strftime('%d/%m')} {h:02d}h–{h+1:02d}h: queda para {f_sim.trabalhando_por_hora[h]:.1f} trabalhando "
                    f"(antes: {f_orig.trabalhando_por_hora[h]:.1f})"
                )
    return descobertos


def sugerir_substituicoes_conformes(
    escala_sim: Escala,
    regras: ConjuntoRegras,
    dia: date,
    turno_referencia: Atribuicao,
    excluir_prof_ids: set[str] | None = None,
    max_sugestoes: int = 5,
) -> list[SugestaoSubstituicao]:
    """Busca profissionais de folga no `dia` que podem cobrir o turno SEM provocar violações trabalhistas."""
    excluidos = excluir_prof_ids or set()
    mapa = escala_sim.mapa_atribuicoes()
    val_atual = validar_escala(escala_sim, regras)
    sugestoes: list[SugestaoSubstituicao] = []

    if turno_referencia.hora_inicio_min is None:
        return sugestoes

    for p in escala_sim.profissionais:
        if p.id in excluidos or not p.ativo:
            continue
        atual = mapa.get((p.id, dia))
        # Só considera quem está em folga (não trabalha no dia e não está em férias/afastamento)
        if atual is not None and not atual.tipo_bloco.eh_descanso_semanal:
            continue

        proposta = Atribuicao(
            id=novo_id("sim_atr_"),
            profissional_id=p.id,
            data=dia,
            tipo_bloco=TipoBloco.TURNO,
            turno_id=turno_referencia.turno_id,
            rotulo=turno_referencia.rotulo,
            hora_inicio_min=turno_referencia.hora_inicio_min,
            duracao_presenca_min=turno_referencia.duracao_presenca_min,
            intervalos=list(turno_referencia.intervalos),
            cor_hex=turno_referencia.cor_hex,
            origem=OrigemAtribuicao.SIMULACAO,
        )

        # Testa se a substituição pura respeita todas as regras (ex.: sem quebrar 40h/42h ou 2 folgas)
        check = validar_atribuicao_candidata(escala_sim, proposta, regras)
        if check.permitido and check.semaforo != Semaforo.VERMELHO:
            j_p = val_atual.jornadas.get(p.id)
            horas_sem = (j_p.media_semanal_efetiva_min / 60.0) if j_p else 0.0
            sugestoes.append(
                SugestaoSubstituicao(
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    profissional_nome=p.nome,
                    data=dia,
                    acao=f"Alocar {p.codigo} no turno {turno_referencia.rotulo} (cobertura direta conforme)",
                    turno_sugerido_rotulo=turno_referencia.rotulo,
                    semaforo_pos_troca=check.semaforo,
                    impacto_alteracoes=1,
                    melhoria_cobertura=f"+1 técnica em {formatar_faixa_curta(turno_referencia.hora_inicio_min, turno_referencia.duracao_presenca_min)} (carga atual {horas_sem:.1f}h/sem)",
                    atribuicao_proposta=proposta,
                )
            )
            continue

        # Caso cobrir diretamente exceda 5 dias/40h na semana, tenta TRANSFERIR a folga da técnica para outro dia da mesma semana!
        seg = dia - timedelta(days=dia.weekday())
        for offset_d in range(7):
            outro_dia = seg + timedelta(days=offset_d)
            if outro_dia == dia:
                continue
            at_outro = mapa.get((p.id, outro_dia))
            if at_outro is None or at_outro.tipo_bloco != TipoBloco.TURNO or at_outro.bloqueada:
                continue
            # Simula troca de folga: trabalha em `dia`, folga em `outro_dia`
            copia = escala_sim.clonar(manter_id=True)
            copia.profissionais = [p]
            copia.atribuicoes = [a for a in copia.atribuicoes if a.profissional_id == p.id]
            copia.definir_atribuicao(proposta)
            copia.definir_atribuicao(criar_atribuicao_folga(p.id, outro_dia, TipoBloco.FOLGA, OrigemAtribuicao.SIMULACAO))
            val_troca = validar_escala(copia, regras)
            if val_troca.semaforo_geral != Semaforo.VERMELHO:
                sugestoes.append(
                    SugestaoSubstituicao(
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        profissional_nome=p.nome,
                        data=dia,
                        acao=(
                            f"Trocar folga de {p.codigo}: cobrir {dia.strftime('%d/%m')} ({turno_referencia.rotulo}) "
                            f"e folgar em {outro_dia.strftime('%d/%m')}"
                        ),
                        turno_sugerido_rotulo=turno_referencia.rotulo,
                        semaforo_pos_troca=val_troca.semaforo_geral,
                        impacto_alteracoes=2,
                        melhoria_cobertura="Mantém 40h/sem, 2 folgas e descanso regular",
                        atribuicao_proposta=proposta,
                    )
                )
                break

    # Prioriza: 1) Verde sobre Amarelo, 2) Menor número de alterações, 3) Código
    sugestoes.sort(key=lambda s: (s.semaforo_pos_troca.prioridade, s.impacto_alteracoes, s.profissional_codigo))
    return sugestoes[:max_sugestoes]


def _avaliar_cenario(
    titulo: str,
    descricao: str,
    escala_orig: Escala,
    escala_sim: Escala,
    regras: ConjuntoRegras,
    datas_foco: list[date],
    sugestoes: list[SugestaoSubstituicao],
) -> ResultadoSimulacao:
    v_orig = validar_escala(escala_orig, regras)
    v_sim = validar_escala(escala_sim, regras)
    c_orig = calcular_cobertura_escala(escala_orig)
    c_sim = calcular_cobertura_escala(escala_sim)
    p_orig = calcular_pontuacao_escala(escala_orig, regras, v_orig, c_orig)
    p_sim = calcular_pontuacao_escala(escala_sim, regras, v_sim, c_sim)
    desc = _identificar_horarios_descobertos(escala_orig, escala_sim, datas_foco)
    return ResultadoSimulacao(
        titulo=titulo,
        descricao=descricao,
        escala_original=escala_orig,
        escala_simulada=escala_sim,
        validacao_original=v_orig,
        validacao_simulada=v_sim,
        cobertura_original=c_orig,
        cobertura_simulada=c_sim,
        pontuacao_original=p_orig,
        pontuacao_simulada=p_sim,
        horarios_descobertos=desc,
        sugestoes=sugestoes,
    )


def simular_falta(
    escala: Escala,
    profissional_id: str,
    dia: date,
    regras: ConjuntoRegras,
) -> ResultadoSimulacao:
    """Simula: 'E se a técnica X faltar no dia Y?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Falta]")
    prof = next((p for p in sim.profissionais if p.id == profissional_id), None)
    cod = prof.codigo if prof else profissional_id
    original_at = sim.obter_atribuicao(profissional_id, dia)
    sim.definir_atribuicao(criar_atribuicao_folga(profissional_id, dia, TipoBloco.AFASTAMENTO, OrigemAtribuicao.SIMULACAO))

    sugestoes: list[SugestaoSubstituicao] = []
    if original_at is not None and original_at.tipo_bloco == TipoBloco.TURNO:
        sugestoes = sugerir_substituicoes_conformes(sim, regras, dia, original_at, excluir_prof_ids={profissional_id})

    return _avaliar_cenario(
        titulo=f"Falta de {cod} em {dia.strftime('%d/%m/%Y')}",
        descricao=f"Simulação de ausência imprevista de {cod} no dia {dia.strftime('%d/%m/%Y')}.",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=[dia],
        sugestoes=sugestoes,
    )


def simular_ferias(
    escala: Escala,
    profissionais_ids: list[str],
    data_inicio: date,
    data_fim: date,
    regras: ConjuntoRegras,
) -> ResultadoSimulacao:
    """Simula: 'E se 1 ou mais técnicas saírem de férias no período?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Férias]")
    datas_foco: list[date] = []
    sugestoes: list[SugestaoSubstituicao] = []

    cursor = data_inicio
    while cursor <= data_fim:
        datas_foco.append(cursor)
        for pid in profissionais_ids:
            at_orig = sim.obter_atribuicao(pid, cursor)
            sim.definir_atribuicao(criar_atribuicao_folga(pid, cursor, TipoBloco.FERIAS, OrigemAtribuicao.SIMULACAO))
            if len(sugestoes) < 8 and at_orig is not None and at_orig.tipo_bloco == TipoBloco.TURNO:
                sugs = sugerir_substituicoes_conformes(sim, regras, cursor, at_orig, excluir_prof_ids=set(profissionais_ids), max_sugestoes=2)
                sugestoes.extend(sugs)
        cursor += timedelta(days=1)

    cods = [p.codigo for p in sim.profissionais if p.id in profissionais_ids]
    return _avaliar_cenario(
        titulo=f"Férias de {', '.join(cods)} ({data_inicio.strftime('%d/%m')} a {data_fim.strftime('%d/%m')})",
        descricao=f"Simulação de férias simultâneas para {len(cods)} profissional(is).",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=datas_foco,
        sugestoes=sugestoes[:8],
    )


def simular_troca_turno(
    escala: Escala,
    profissional_id: str,
    novo_turno: Turno,
    regras: ConjuntoRegras,
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> ResultadoSimulacao:
    """Simula: 'E se uma técnica trocar de turno no período?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Troca de Turno]")
    d_ini = data_inicio or sim.data_inicio
    d_fim = data_fim or sim.data_fim
    prof = next((p for p in sim.profissionais if p.id == profissional_id), None)
    cod = prof.codigo if prof else profissional_id
    datas_foco: list[date] = []

    for a in list(sim.atribuicoes):
        if a.profissional_id == profissional_id and d_ini <= a.data <= d_fim and a.tipo_bloco == TipoBloco.TURNO:
            datas_foco.append(a.data)
            nova = criar_atribuicao_de_turno(profissional_id, a.data, novo_turno, origem=OrigemAtribuicao.SIMULACAO)
            sim.definir_atribuicao(nova)

    return _avaliar_cenario(
        titulo=f"Troca de turno de {cod} → {novo_turno.codigo}",
        descricao=f"Simulação de mudança de {cod} para o turno {novo_turno.nome}.",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=datas_foco[:7],
        sugestoes=[],
    )


def simular_deslocamento_entrada(
    escala: Escala,
    delta_minutos: int,
    regras: ConjuntoRegras,
    turno_id: str | None = None,
) -> ResultadoSimulacao:
    """Simula: 'E se o horário de entrada mudar em +/- X minutos?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Entrada {delta_minutos:+d} min]")
    for a in sim.atribuicoes:
        if a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None:
            if turno_id is None or a.turno_id == turno_id:
                novo_ini = (a.hora_inicio_min + delta_minutos) % 1440
                a.hora_inicio_min = novo_ini
                a.rotulo = formatar_faixa_curta(novo_ini, a.duracao_presenca_min)
                a.origem = OrigemAtribuicao.SIMULACAO

    datas_foco = [sim.data_inicio + timedelta(days=i) for i in range(min(7, sim.total_dias))]
    return _avaliar_cenario(
        titulo=f"Deslocamento de entrada ({delta_minutos:+d} min)",
        descricao=f"Alteração de entrada em {delta_minutos:+d} minutos nos turnos selecionados.",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=datas_foco,
        sugestoes=[],
    )


def simular_aumento_demanda(
    escala: Escala,
    acrescimo_minimo: int,
    regras: ConjuntoRegras,
    demanda_base_padrao: int = 5,
) -> ResultadoSimulacao:
    """Simula: 'E se a demanda mínima aumentar em +N profissionais?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Demanda +{acrescimo_minimo}]")
    if not sim.demanda:
        sim.demanda = [
            FaixaDemanda(5 * 60, 7 * 60, demanda_base_padrao + acrescimo_minimo),
            FaixaDemanda(7 * 60, 12 * 60, demanda_base_padrao + acrescimo_minimo),
            FaixaDemanda(12 * 60, 17 * 60, demanda_base_padrao + acrescimo_minimo),
            FaixaDemanda(17 * 60, 21 * 60, demanda_base_padrao + acrescimo_minimo),
        ]
    else:
        for fd in sim.demanda:
            base = fd.minimo_profissionais if fd.minimo_profissionais is not None else demanda_base_padrao
            fd.minimo_profissionais = base + acrescimo_minimo

    datas_foco = [sim.data_inicio + timedelta(days=i) for i in range(min(7, sim.total_dias))]
    return _avaliar_cenario(
        titulo=f"Aumento de demanda (+{acrescimo_minimo} prof.)",
        descricao="Simulação de elevação da demanda assistencial mínima por faixa horária.",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=datas_foco,
        sugestoes=[],
    )


def simular_transferencia_folga(
    escala: Escala,
    profissional_id: str,
    dia_folga_atual: date,
    dia_folga_destino: date,
    regras: ConjuntoRegras,
) -> ResultadoSimulacao:
    """Simula: 'E se a folga da técnica X for transferida de um dia para outro?'."""
    sim = escala.clonar(novo_nome=f"{escala.nome} [Simulação: Transferência de Folga]")
    prof = next((p for p in sim.profissionais if p.id == profissional_id), None)
    cod = prof.codigo if prof else profissional_id

    at_destino = sim.obter_atribuicao(profissional_id, dia_folga_destino)
    if at_destino is not None and at_destino.tipo_bloco == TipoBloco.TURNO:
        # Move o turno do dia destino para o dia que era folga
        novo_turno_at = Atribuicao.from_dict(at_destino.to_dict())
        novo_turno_at.id = novo_id("sim_atr_")
        novo_turno_at.data = dia_folga_atual
        novo_turno_at.origem = OrigemAtribuicao.SIMULACAO
        sim.definir_atribuicao(novo_turno_at)
    sim.definir_atribuicao(criar_atribuicao_folga(profissional_id, dia_folga_destino, TipoBloco.FOLGA, OrigemAtribuicao.SIMULACAO))

    return _avaliar_cenario(
        titulo=f"Transferência de folga de {cod}: {dia_folga_atual.strftime('%d/%m')} → {dia_folga_destino.strftime('%d/%m')}",
        descricao=f"Troca da folga de {cod} entre {dia_folga_atual.strftime('%d/%m/%Y')} e {dia_folga_destino.strftime('%d/%m/%Y')}.",
        escala_orig=escala,
        escala_sim=sim,
        regras=regras,
        datas_foco=[dia_folga_atual, dia_folga_destino],
        sugestoes=[],
    )
