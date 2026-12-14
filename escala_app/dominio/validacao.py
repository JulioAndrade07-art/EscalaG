"""Motor principal de validação trabalhista e geração do Semáforo de Conformidade."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from escala_app.dominio.descanso import (
    AvaliacaoDescansoSemanal,
    IntervaloDescansoEntreTurnos,
    avaliar_descanso_semanal,
    calcular_descansos_entre_turnos,
)
from escala_app.dominio.jornada import ResumoJornadaProfissional, calcular_jornada_profissional
from escala_app.dominio.modelos import Atribuicao, ClassificacaoRegra, Escala, Profissional, Semaforo, TipoBloco
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import datas_da_escala, formatar_duracao, min_relogio_para_hm


@dataclass
class AlertaValidacao:
    nivel: Semaforo                      # VERMELHO, AMARELO, CINZA ou VERDE (informativo)
    regra_id: str
    titulo: str
    mensagem: str
    classificacao: str = ClassificacaoRegra.LEGAL_GERAL.value
    referencia_normativa: str = ""
    profissional_id: str | None = None
    profissional_codigo: str | None = None
    data: date | None = None
    alternativa: str = ""
    eh_informativo: bool = False


@dataclass
class ResultadoValidacao:
    semaforo_geral: Semaforo
    versao_regras: str
    alertas: list[AlertaValidacao] = field(default_factory=list)
    semaforo_celulas: dict[tuple[str, date], Semaforo] = field(default_factory=dict)
    alertas_celulas: dict[tuple[str, date], list[AlertaValidacao]] = field(default_factory=dict)
    semaforo_profissionais: dict[str, Semaforo] = field(default_factory=dict)
    jornadas: dict[str, ResumoJornadaProfissional] = field(default_factory=dict)
    descansos: dict[str, list[IntervaloDescansoEntreTurnos]] = field(default_factory=dict)
    descansos_semanais: dict[str, list[AvaliacaoDescansoSemanal]] = field(default_factory=dict)
    regras_violadas: list[str] = field(default_factory=list)
    regras_pendentes: list[str] = field(default_factory=list)
    dados_ausentes: list[str] = field(default_factory=list)

    @property
    def total_vermelhos(self) -> int:
        return sum(1 for a in self.alertas if a.nivel == Semaforo.VERMELHO)

    @property
    def total_amarelos(self) -> int:
        return sum(1 for a in self.alertas if a.nivel == Semaforo.AMARELO)

    @property
    def total_cinzas(self) -> int:
        return sum(1 for a in self.alertas if a.nivel == Semaforo.CINZA)


@dataclass
class ResultadoValidacaoCandidata:
    permitido: bool                      # False se gerar violação VERMELHA na célula/profissional
    semaforo: Semaforo
    motivo: str
    regra_violada: str = ""
    alternativa: str = ""
    alertas: list[AlertaValidacao] = field(default_factory=list)


def _registrar_alerta(
    res: ResultadoValidacao,
    alerta: AlertaValidacao,
    celulas_afetadas: list[tuple[str, date]] | None = None,
) -> None:
    res.alertas.append(alerta)
    if alerta.nivel == Semaforo.VERMELHO and alerta.regra_id not in res.regras_violadas:
        res.regras_violadas.append(alerta.regra_id)
    elif alerta.nivel == Semaforo.AMARELO and alerta.regra_id not in res.regras_pendentes:
        res.regras_pendentes.append(alerta.regra_id)
    elif alerta.nivel == Semaforo.CINZA and alerta.titulo not in res.dados_ausentes:
        res.dados_ausentes.append(alerta.titulo)

    if celulas_afetadas:
        for chave in celulas_afetadas:
            atual = res.semaforo_celulas.get(chave, Semaforo.VERDE)
            res.semaforo_celulas[chave] = Semaforo.combinar([atual, alerta.nivel])
            res.alertas_celulas.setdefault(chave, []).append(alerta)


def validar_escala(escala: Escala, regras: ConjuntoRegras) -> ResultadoValidacao:
    """Executa validação completa da escala contra o conjunto de regras vigente nas datas reais."""
    res = ResultadoValidacao(
        semaforo_geral=Semaforo.CINZA,
        versao_regras=regras.versao,
    )
    datas = datas_da_escala(escala.data_inicio, escala.num_semanas)

    if not escala.profissionais:
        _registrar_alerta(
            res,
            AlertaValidacao(
                nivel=Semaforo.CINZA,
                regra_id="DADOS_PROFISSIONAIS",
                titulo="Nenhum profissional cadastrado na escala",
                mensagem="Cadastre ao menos um profissional para avaliar a conformidade da escala.",
                classificacao=ClassificacaoRegra.PARAMETRO_CONFIGURAVEL.value,
            ),
        )
        return res

    if not regras.regras:
        _registrar_alerta(
            res,
            AlertaValidacao(
                nivel=Semaforo.CINZA,
                regra_id="REGRAS_AUSENTES",
                titulo="Nenhuma regra carregada",
                mensagem="Não há regras cadastradas em dados/regras/. Não é possível classificar conformidade.",
                classificacao=ClassificacaoRegra.HIPOTESE_NAO_VALIDADA.value,
            ),
        )
        return res

    # Aviso transparente quando não há demanda assistencial definida (não torna a escala irregular, apenas informa)
    if not any(d.minimo_profissionais is not None for d in escala.demanda):
        res.dados_ausentes.append("Demanda assistencial mínima por faixa horária não cadastrada")

    # Inicializa células preenchidas como VERDE e vazias como CINZA
    mapa = escala.mapa_atribuicoes()
    for p in escala.profissionais:
        for d in datas:
            chave = (p.id, d)
            res.semaforo_celulas[chave] = Semaforo.VERDE if chave in mapa else Semaforo.CINZA

    for p in escala.profissionais:
        regime = p.regime_jornada or escala.regime_padrao
        if not regime or regime == "nao_informado":
            _registrar_alerta(
                res,
                AlertaValidacao(
                    nivel=Semaforo.CINZA,
                    regra_id="REGIME_NAO_INFORMADO",
                    titulo="Regime de jornada não informado",
                    mensagem=f"{p.codigo} ({p.nome}) não possui regime de jornada configurado.",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                ),
                [(p.id, d) for d in datas],
            )
            res.semaforo_profissionais[p.id] = Semaforo.CINZA
            continue

        jornada = calcular_jornada_profissional(escala, p, regras=regras)
        descansos = calcular_descansos_entre_turnos(escala, p, regras)
        dsr_lista = avaliar_descanso_semanal(escala, p, regras)

        res.jornadas[p.id] = jornada
        res.descansos[p.id] = descansos
        res.descansos_semanais[p.id] = dsr_lista

        eh_12x36 = regime == "12x36"
        estados_prof: list[Semaforo] = []

        # 1. Regime 12x36 — condicional à CCT/ACT formalizada
        if eh_12x36:
            cct_12x36_ok = bool(
                regras.obter_valor(
                    "CCT_12X36_AUTORIZADA",
                    False,
                    data_ref=escala.data_inicio,
                    categoria=p.categoria,
                    regime="12x36",
                )
            )
            if not cct_12x36_ok and not p.convencao_coletiva.strip():
                al = AlertaValidacao(
                    nivel=Semaforo.AMARELO,
                    regra_id="REGIME_12X36_EXIGE_INSTRUMENTO",
                    titulo="Regime 12x36: conformidade pendente de validação documental",
                    mensagem=(
                        f"{p.codigo}: regime 12x36 depende de convenção/acordo coletivo válido cadastrado "
                        f"e de regulamentação federal pendente (EC 141/2026 art. 7º, § 3º)."
                    ),
                    classificacao=ClassificacaoRegra.INSTRUMENTO_COLETIVO.value,
                    referencia_normativa="CLT art. 59-A; EC 141/2026 art. 7º, § 3º",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    alternativa="Cadastrar CCT/ACT válida nas Configurações ou adotar regime 5x2 (40h).",
                )
                celulas_turno = [
                    (p.id, d) for d in datas
                    if (p.id, d) in mapa and mapa[(p.id, d)].tipo_bloco == TipoBloco.TURNO
                ]
                _registrar_alerta(res, al, celulas_turno)
                estados_prof.append(Semaforo.AMARELO)

        # 2. Validação diária por célula (limite diário + intervalo intrajornada + feriado)
        for d in datas:
            a = mapa.get((p.id, d))
            if a is None:
                continue
            if a.tipo_bloco != TipoBloco.TURNO:
                continue

            # 2a. Limite de jornada diária
            lim_dia_h, regra_dia = regras.limite_diario_horas(d, categoria=p.categoria, regime=regime)
            lim_dia_min = int(round(lim_dia_h * 60))
            if eh_12x36:
                # Em 12x36 verifica presença <= 12h (720 min)
                if a.duracao_presenca_min > lim_dia_min:
                    al = AlertaValidacao(
                        nivel=Semaforo.VERMELHO,
                        regra_id=regra_dia.id if regra_dia else "REGIME_12X36_PLANTAO",
                        titulo="Plantão 12x36 acima de 12 horas",
                        mensagem=(
                            f"{p.codigo} em {d.strftime('%d/%m')}: presença de {formatar_duracao(a.duracao_presenca_min)} "
                            f"excede o limite de {formatar_duracao(lim_dia_min)}."
                        ),
                        referencia_normativa=regra_dia.referencia_normativa if regra_dia else "CLT art. 59-A",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=d,
                        alternativa="Ajustar o plantão para 12h de duração total (ex.: 05h–17h ou 09h–21h).",
                    )
                    _registrar_alerta(res, al, [(p.id, d)])
                    estados_prof.append(Semaforo.VERMELHO)
            else:
                if a.jornada_efetiva_min > lim_dia_min:
                    al = AlertaValidacao(
                        nivel=Semaforo.VERMELHO,
                        regra_id=regra_dia.id if regra_dia else "JORNADA_DIARIA_GERAL",
                        titulo="Excesso de jornada diária efetiva",
                        mensagem=(
                            f"{p.codigo} em {d.strftime('%d/%m')}: jornada efetiva de "
                            f"{formatar_duracao(a.jornada_efetiva_min)} excede o teto de {formatar_duracao(lim_dia_min)}."
                        ),
                        classificacao=regra_dia.classificacao.value if regra_dia else ClassificacaoRegra.LEGAL_GERAL.value,
                        referencia_normativa=regra_dia.referencia_normativa if regra_dia else "CF art. 7º, XIII",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=d,
                        alternativa="Reduzir o turno para 8h efetivas (9h de presença com 1h de intervalo).",
                    )
                    _registrar_alerta(res, al, [(p.id, d)])
                    estados_prof.append(Semaforo.VERMELHO)
                elif regra_dia is not None and regra_dia.status == "pendente_validacao" and a.jornada_efetiva_min > 480:
                    al = AlertaValidacao(
                        nivel=Semaforo.AMARELO,
                        regra_id=regra_dia.id,
                        titulo="Jornada diária em regra transitória pendente de confirmação",
                        mensagem=(
                            f"{p.codigo} em {d.strftime('%d/%m')}: {formatar_duracao(a.jornada_efetiva_min)} "
                            f"depende da vigência da liminar (8h24) ou de acordo coletivo até 15/12/2027."
                        ),
                        classificacao=regra_dia.classificacao.value,
                        referencia_normativa=regra_dia.referencia_normativa,
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=d,
                        alternativa="Adotar 8h efetivas por dia para conformidade definitiva sem risco de horas extras.",
                    )
                    _registrar_alerta(res, al, [(p.id, d)])
                    estados_prof.append(Semaforo.AMARELO)

            # 2b. Intervalo intrajornada
            iv_min_6h = int(regras.obter_valor("INTERVALO_ACIMA_6H_MIN", 60, data_ref=d, categoria=p.categoria, regime=regime))
            iv_max_6h = int(regras.obter_valor("INTERVALO_ACIMA_6H_MAX", 120, data_ref=d, categoria=p.categoria, regime=regime))
            iv_min_4h = int(regras.obter_valor("INTERVALO_4H_A_6H_MIN", 15, data_ref=d, categoria=p.categoria, regime=regime))
            iv_gozado_total = sum(iv.duracao_min for iv in a.intervalos if iv.gozado)
            iv_indenizado_total = sum(iv.duracao_min for iv in a.intervalos if not iv.gozado)

            if a.duracao_presenca_min > 360:
                if iv_gozado_total < iv_min_6h:
                    if eh_12x36 and iv_indenizado_total >= iv_min_6h:
                        al = AlertaValidacao(
                            nivel=Semaforo.AMARELO,
                            regra_id="INTERVALO_DESCONTA_JORNADA",
                            titulo="Intervalo indenizado em 12x36 requer validação jurídica",
                            mensagem=(
                                f"{p.codigo} em {d.strftime('%d/%m')}: intervalo de {iv_indenizado_total} min marcado como indenizado; "
                                f"confirmar previsão em convenção coletiva."
                            ),
                            classificacao=ClassificacaoRegra.INSTRUMENTO_COLETIVO.value,
                            referencia_normativa="CLT art. 59-A e art. 71",
                            profissional_id=p.id,
                            profissional_codigo=p.codigo,
                            data=d,
                        )
                        _registrar_alerta(res, al, [(p.id, d)])
                        estados_prof.append(Semaforo.AMARELO)
                    else:
                        al = AlertaValidacao(
                            nivel=Semaforo.VERMELHO,
                            regra_id="INTERVALO_ACIMA_6H_MIN",
                            titulo="Intervalo intrajornada insuficiente",
                            mensagem=(
                                f"{p.codigo} em {d.strftime('%d/%m')}: turno de {formatar_duracao(a.duracao_presenca_min)} "
                                f"tem apenas {iv_gozado_total} min de intervalo; mínimo legal é {iv_min_6h} min."
                            ),
                            referencia_normativa="CLT art. 71, caput",
                            profissional_id=p.id,
                            profissional_codigo=p.codigo,
                            data=d,
                            alternativa=f"Incluir intervalo gozado de pelo menos {iv_min_6h} minutos no turno.",
                        )
                        _registrar_alerta(res, al, [(p.id, d)])
                        estados_prof.append(Semaforo.VERMELHO)
                elif iv_gozado_total > iv_max_6h:
                    al = AlertaValidacao(
                        nivel=Semaforo.AMARELO,
                        regra_id="INTERVALO_ACIMA_6H_MAX",
                        titulo="Intervalo acima de 2 horas exige acordo formal",
                        mensagem=(
                            f"{p.codigo} em {d.strftime('%d/%m')}: intervalo de {iv_gozado_total} min excede {iv_max_6h} min "
                            f"(exige acordo escrito ou CCT)."
                        ),
                        referencia_normativa="CLT art. 71, caput",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=d,
                    )
                    _registrar_alerta(res, al, [(p.id, d)])
                    estados_prof.append(Semaforo.AMARELO)
            elif a.duracao_presenca_min > 240 and iv_gozado_total < iv_min_4h:
                al = AlertaValidacao(
                    nivel=Semaforo.VERMELHO,
                    regra_id="INTERVALO_4H_A_6H_MIN",
                    titulo="Intervalo intrajornada de 15 min ausente",
                    mensagem=(
                        f"{p.codigo} em {d.strftime('%d/%m')}: jornada acima de 4h exige intervalo mínimo de {iv_min_4h} min."
                    ),
                    referencia_normativa="CLT art. 71, § 1º",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    data=d,
                    alternativa="Adicionar intervalo intrajornada de 15 minutos.",
                )
                _registrar_alerta(res, al, [(p.id, d)])
                estados_prof.append(Semaforo.VERMELHO)

            # 2c. Domingo como folga obrigatória (quando configurado)
            if d.weekday() == 6:
                dom_obrig = bool(
                    regras.obter_valor(
                        "DESCANSO_DOMINGO_OBRIGATORIO",
                        False,
                        data_ref=d,
                        categoria=p.categoria,
                        regime=regime,
                    )
                )
                if dom_obrig:
                    al = AlertaValidacao(
                        nivel=Semaforo.VERMELHO,
                        regra_id="DESCANSO_DOMINGO_OBRIGATORIO",
                        titulo="Domingo é folga obrigatória",
                        mensagem=(
                            f"{p.codigo} em {d.strftime('%d/%m/%Y')}: domingo é folga obrigatória para todos os funcionários."
                        ),
                        classificacao=ClassificacaoRegra.INTERNA.value,
                        referencia_normativa="Política interna obrigatória (DESCANSO_DOMINGO_OBRIGATORIO)",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=d,
                        alternativa="Alocar Folga (F) no domingo e distribuir os 5 dias de trabalho entre segunda e sábado.",
                    )
                    _registrar_alerta(res, al, [(p.id, d)])
                    estados_prof.append(Semaforo.VERMELHO)

            # 2d. Trabalho em feriado (alerta operacional informativo — não torna escala 5x2 regular em irregular)
            feriado = regras.eh_feriado(d)
            if feriado is not None:
                al = AlertaValidacao(
                    nivel=Semaforo.VERDE,
                    regra_id="FERIADO_COMPENSACAO",
                    titulo=f"Trabalho em feriado ({feriado.nome})",
                    mensagem=(
                        f"{p.codigo} escalada no feriado {feriado.nome} ({d.strftime('%d/%m/%Y')}): "
                        f"prever folga compensatória ou pagamento em dobro (Lei 605/1949 e CCT)."
                    ),
                    classificacao=ClassificacaoRegra.LEGAL_GERAL.value,
                    referencia_normativa="Lei 605/1949 art. 9º",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    data=d,
                    alternativa="Aplicar fila de rodízio de feriados, folga compensatória ou pagamento em dobro.",
                    eh_informativo=True,
                )
                _registrar_alerta(res, al, [(p.id, d)])

        # 3. Validação de descanso entre jornadas (interjornada, DSR + 11h, 12x36 36h)
        for it in descansos:
            if not it.conforme:
                al = AlertaValidacao(
                    nivel=Semaforo.VERMELHO,
                    regra_id="REGIME_12X36_DESCANSO" if eh_12x36 else "DESCANSO_INTERJORNADA_001",
                    titulo="Descanso entre jornadas insuficiente",
                    mensagem=(
                        f"{p.codigo} ({it.data_turno_anterior.strftime('%d/%m')} → {it.data_turno_seguinte.strftime('%d/%m')}): "
                        f"{it.motivo}"
                    ),
                    referencia_normativa="CLT art. 66 / Portaria MTE 2.041/2026",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    data=it.data_turno_seguinte,
                    alternativa=(
                        "Manter o mesmo turno (evitar troca tarde → manhã) ou atrasar o horário de entrada "
                        f"para garantir ao menos {it.minimo_exigido_horas:.0f}h de descanso."
                    ),
                )
                _registrar_alerta(res, al, [(p.id, it.data_turno_anterior), (p.id, it.data_turno_seguinte)])
                estados_prof.append(Semaforo.VERMELHO)

        # 4. Validação semanal (teto semanal + repousos semanais)
        for sem, dsr in zip(jornada.semanas, dsr_lista):
            lim_sem_h, regra_sem = regras.limite_semanal_horas(sem.data_fim, categoria=p.categoria, regime=regime)
            lim_sem_min = int(round(lim_sem_h * 60))
            celulas_sem = [
                (p.id, d) for d in datas
                if sem.data_inicio <= d <= sem.data_fim and (p.id, d) in mapa and mapa[(p.id, d)].tipo_bloco == TipoBloco.TURNO
            ]

            if eh_12x36:
                # Em 12x36 avalia a média semanal do ciclo contra o teto
                if jornada.media_semanal_efetiva_min > lim_sem_min + 1e-6:
                    al = AlertaValidacao(
                        nivel=Semaforo.VERMELHO,
                        regra_id=regra_sem.id if regra_sem else "JORNADA_SEMANAL_40H",
                        titulo="Média semanal 12x36 acima do limite vigente",
                        mensagem=(
                            f"{p.codigo}: média semanal de {formatar_duracao(int(round(jornada.media_semanal_efetiva_min)))} "
                            f"excede o limite de {formatar_duracao(lim_sem_min)}."
                        ),
                        referencia_normativa=regra_sem.referencia_normativa if regra_sem else "EC 141/2026",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=sem.data_inicio,
                        alternativa="Conceder 1h de intervalo gozado (média 38h30/sem) ou migrar para 5x2.",
                    )
                    _registrar_alerta(res, al, celulas_sem)
                    estados_prof.append(Semaforo.VERMELHO)
            else:
                if sem.horas_efetivas_min > lim_sem_min:
                    al = AlertaValidacao(
                        nivel=Semaforo.VERMELHO,
                        regra_id=regra_sem.id if regra_sem else "JORNADA_SEMANAL_42H",
                        titulo="Excesso de jornada semanal",
                        mensagem=(
                            f"{p.codigo} (Semana {sem.semana_indice}): {formatar_duracao(sem.horas_efetivas_min)} efetivas "
                            f"excedem o teto vigente de {formatar_duracao(lim_sem_min)}."
                        ),
                        referencia_normativa=regra_sem.referencia_normativa if regra_sem else "EC 141/2026",
                        profissional_id=p.id,
                        profissional_codigo=p.codigo,
                        data=sem.data_inicio,
                        alternativa="Ajustar turnos para 8h efetivas × 5 dias (40h semanais).",
                    )
                    _registrar_alerta(res, al, celulas_sem)
                    estados_prof.append(Semaforo.VERMELHO)

            if not dsr.conforme:
                celulas_sem_todas = [(p.id, d) for d in datas if sem.data_inicio <= d <= sem.data_fim]
                al = AlertaValidacao(
                    nivel=Semaforo.VERMELHO,
                    regra_id="DESCANSO_SEMANAL_2_DIAS",
                    titulo="Descanso semanal insuficiente",
                    mensagem=f"{p.codigo} (Semana {sem.semana_indice}): {dsr.observacao}",
                    referencia_normativa="EC 141/2026 art. 7º, XV; Portaria MTE 2.041/2026",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    data=sem.data_inicio,
                    alternativa=f"Garantir ao menos {dsr.minimo_folgas_exigido} dias de folga na semana civil.",
                )
                _registrar_alerta(res, al, celulas_sem_todas)
                estados_prof.append(Semaforo.VERMELHO)
            elif dsr.incompleta and sem.dias_trabalhados > 0:
                al = AlertaValidacao(
                    nivel=Semaforo.CINZA,
                    regra_id="DESCANSO_SEMANAL_INCOMPLETO",
                    titulo="Semana em montagem (folgas pendentes)",
                    mensagem=f"{p.codigo} (Semana {sem.semana_indice}): {dsr.observacao}",
                    referencia_normativa="EC 141/2026 art. 7º, XV",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    data=sem.data_inicio,
                    alternativa="Preencha os dias de folga para completar a avaliação semanal.",
                )
                _registrar_alerta(res, al)
                estados_prof.append(Semaforo.CINZA)

        # 5. Dias consecutivos trabalhados
        if not eh_12x36:
            max_consec_lim = int(
                regras.obter_valor(
                    "DIAS_CONSECUTIVOS_MAX",
                    5,
                    data_ref=escala.data_fim,
                    categoria=p.categoria,
                    regime=regime,
                )
            )
            if jornada.max_dias_consecutivos > max_consec_lim:
                al = AlertaValidacao(
                    nivel=Semaforo.VERMELHO,
                    regra_id="DIAS_CONSECUTIVOS_MAX",
                    titulo="Excesso de dias consecutivos trabalhados",
                    mensagem=(
                        f"{p.codigo}: {jornada.max_dias_consecutivos} dias consecutivos sem folga "
                        f"(limite configurado: {max_consec_lim} dias)."
                    ),
                    referencia_normativa="EC 141/2026 art. 7º, XV",
                    profissional_id=p.id,
                    profissional_codigo=p.codigo,
                    alternativa="Inserir folga intermediária para limitar a sequência a 5 dias seguidos.",
                )
                _registrar_alerta(res, al, [(p.id, d) for d in datas if (p.id, d) in mapa])
                estados_prof.append(Semaforo.VERMELHO)

        # Consolida semáforo do profissional
        cels_p = [res.semaforo_celulas[(p.id, d)] for d in datas]
        preenchidas = [c for c in cels_p if c != Semaforo.CINZA]
        if estados_prof:
            res.semaforo_profissionais[p.id] = Semaforo.combinar(estados_prof + preenchidas)
        elif preenchidas:
            res.semaforo_profissionais[p.id] = Semaforo.combinar(preenchidas)
        else:
            res.semaforo_profissionais[p.id] = Semaforo.CINZA

    # Atualiza situação de validação em cada atribuição
    for a in escala.atribuicoes:
        a.situacao_validacao = res.semaforo_celulas.get((a.profissional_id, a.data), Semaforo.CINZA)

    # Semáforo geral da escala
    estados_gerais = list(res.semaforo_profissionais.values())
    if not escala.atribuicoes:
        res.semaforo_geral = Semaforo.CINZA
    else:
        # Se houver qualquer vermelho -> vermelho; senão amarelo -> amarelo; senão se todos cinza -> cinza; senão verde
        if Semaforo.VERMELHO in estados_gerais:
            res.semaforo_geral = Semaforo.VERMELHO
        elif Semaforo.AMARELO in estados_gerais:
            res.semaforo_geral = Semaforo.AMARELO
        elif all(e == Semaforo.CINZA for e in estados_gerais):
            res.semaforo_geral = Semaforo.CINZA
        else:
            res.semaforo_geral = Semaforo.VERDE

    return res


def validar_atribuicao_candidata(
    escala: Escala,
    candidata: Atribuicao,
    regras: ConjuntoRegras,
) -> ResultadoValidacaoCandidata:
    """Testa em cópia isolada se encaixar `candidata` na célula respeita as regras aplicáveis."""
    # Verifica célula bloqueada
    existente = escala.obter_atribuicao(candidata.profissional_id, candidata.data)
    if existente is not None and existente.bloqueada:
        return ResultadoValidacaoCandidata(
            permitido=False,
            semaforo=Semaforo.VERMELHO,
            motivo="Célula bloqueada: desbloqueie a célula antes de substituir o bloco.",
            regra_violada="CELULA_BLOQUEADA",
            alternativa="Clique com o botão direito na célula e selecione 'Desbloquear célula'.",
        )

    copia = escala.clonar(manter_id=True)
    # Remove atribuições de outros profissionais para performance (mantendo só o profissional-alvo)
    prof_alvo = next((p for p in copia.profissionais if p.id == candidata.profissional_id), None)
    if prof_alvo is None:
        return ResultadoValidacaoCandidata(
            permitido=False,
            semaforo=Semaforo.CINZA,
            motivo="Profissional não encontrado na escala.",
        )

    copia.profissionais = [prof_alvo]
    copia.atribuicoes = [a for a in copia.atribuicoes if a.profissional_id == candidata.profissional_id]

    # Verifica estado anterior para não culpar a nova peça por violações pré-existentes em outras semanas
    antes = validar_escala(copia, regras)
    copia.definir_atribuicao(candidata)
    depois = validar_escala(copia, regras)

    alertas_celula = depois.alertas_celulas.get((candidata.profissional_id, candidata.data), [])
    vermelhos_celula = [a for a in alertas_celula if a.nivel == Semaforo.VERMELHO]

    # Também captura novos alertas vermelhos no profissional provocados por esta inserção
    chaves_antes = {(a.regra_id, a.data, a.mensagem) for a in antes.alertas if a.nivel == Semaforo.VERMELHO}
    novos_vermelhos = [
        a for a in depois.alertas
        if a.nivel == Semaforo.VERMELHO and (a.regra_id, a.data, a.mensagem) not in chaves_antes
    ]

    todos_vermelhos = vermelhos_celula or novos_vermelhos
    if todos_vermelhos:
        principal = todos_vermelhos[0]
        return ResultadoValidacaoCandidata(
            permitido=False,
            semaforo=Semaforo.VERMELHO,
            motivo=f"Bloco não permitido: {principal.mensagem}",
            regra_violada=principal.regra_id,
            alternativa=principal.alternativa or "Escolha uma folga ou ajuste o horário do turno.",
            alertas=todos_vermelhos,
        )

    amarelos = [a for a in alertas_celula if a.nivel == Semaforo.AMARELO]
    if amarelos:
        principal = amarelos[0]
        return ResultadoValidacaoCandidata(
            permitido=True,
            semaforo=Semaforo.AMARELO,
            motivo=f"Permitido com ressalva: {principal.mensagem}",
            regra_violada=principal.regra_id,
            alternativa=principal.alternativa,
            alertas=amarelos,
        )

    return ResultadoValidacaoCandidata(
        permitido=True,
        semaforo=depois.semaforo_celulas.get((candidata.profissional_id, candidata.data), Semaforo.VERDE),
        motivo="Encaixe permitido: todas as regras aplicáveis foram respeitadas.",
        alertas=alertas_celula,
    )
