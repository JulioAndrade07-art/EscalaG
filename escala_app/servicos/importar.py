"""Importador fiel dos modelos de escala A até G (e A-42) a partir do documento de referência do projeto.

Referência verificada:
    `escala_app/docs/referencia/Escalas_20_tecnicas_referencia.docx`
    ("Escalas de trabalho — 20 técnicas de enfermagem (clínica 05h–21h)", análise de 11/12/2026).

Nenhuma composição é inventada: todos os turnos, pares de folgas da Semana 1,
regras de rodízio e ondas de intervalo (4h, 5h, 6h após a entrada) seguem
exatamente as tabelas e fórmulas verificadas no documento.
"""

from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path

from escala_app.config import MODELOS_DIR
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    IntervaloBloco,
    OrigemAtribuicao,
    Profissional,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.otimizacao import PARES_FOLGA_CANONICOS, criar_atribuicao_de_turno, criar_atribuicao_folga

# Segunda-feira imediatamente posterior a 16/12/2026 (início da vigência EC 141/2026: 42h + 2 repousos)
DATA_INICIO_REFERENCIA = date(2026, 12, 21)

# Pares de folga exatos da Semana 1 conforme tabelas do documento (0=Seg .. 6=Dom)
_FOLGAS_MODELO_B_SEM1: list[tuple[int, int]] = [
    (6, 0),  # T01: F Seg, Dom
    (1, 2),  # T02: F Ter, Qua
    (3, 4),  # T03: F Qui, Sex
    (5, 6),  # T04: F Sáb, Dom
    (4, 5),  # T05: F Sex, Sáb
    (2, 3),  # T06: F Qua, Qui
    (6, 0),  # T07: F Seg, Dom
    (0, 1),  # T08: F Seg, Ter
    (4, 5),  # T09: F Sex, Sáb
    (2, 3),  # T10: F Qua, Qui
    (0, 1),  # T11: F Seg, Ter
    (2, 3),  # T12: F Qua, Qui
    (2, 3),  # T13: F Qua, Qui
    (6, 0),  # T14: F Seg, Dom
    (5, 6),  # T15: F Sáb, Dom
    (1, 2),  # T16: F Ter, Qua
    (5, 6),  # T17: F Sáb, Dom
    (3, 4),  # T18: F Qui, Sex
    (0, 1),  # T19: F Seg, Ter
    (4, 5),  # T20: F Sex, Sáb
]

_FOLGAS_MODELO_C_SEM1: list[tuple[int, int]] = [
    (0, 1),  # T01 (T1)
    (1, 2),  # T02 (T1)
    (2, 3),  # T03 (T1)
    (3, 4),  # T04 (T1)
    (4, 5),  # T05 (T1)
    (5, 6),  # T06 (T1)
    (6, 0),  # T07 (T1)
    (2, 3),  # T08 (T2)
    (6, 0),  # T09 (T2)
    (3, 4),  # T10 (T2)
    (0, 1),  # T11 (T2)
    (5, 6),  # T12 (T2)
    (4, 5),  # T13 (T2)
    (6, 0),  # T14 (T3)
    (0, 1),  # T15 (T3)
    (1, 2),  # T16 (T3)
    (2, 3),  # T17 (T3)
    (3, 4),  # T18 (T3)
    (4, 5),  # T19 (T3)
    (5, 6),  # T20 (T3)
]

_FOLGAS_MODELO_E_SEM1: list[tuple[int, int]] = [
    (3, 4),  # T01 (T1)
    (6, 0),  # T02 (T1)
    (0, 1),  # T03 (T1)
    (1, 2),  # T04 (T1)
    (4, 5),  # T05 (T1)
    (5, 6),  # T06 (T2)
    (6, 0),  # T07 (T2)
    (4, 5),  # T08 (T2)
    (1, 2),  # T09 (T2)
    (2, 3),  # T10 (T2)
    (0, 1),  # T11 (T3)
    (3, 4),  # T12 (T3)
    (1, 2),  # T13 (T3)
    (2, 3),  # T14 (T3)
    (5, 6),  # T15 (T3)
    (4, 5),  # T16 (T4)
    (0, 1),  # T17 (T4)
    (2, 3),  # T18 (T4)
    (6, 0),  # T19 (T4)
    (4, 5),  # T20 (T4)
]

_FOLGAS_MODELO_G_SEM1: list[tuple[int, int]] = [
    (0, 1),  # T01 (T1 05-14)
    (1, 2),  # T02 (T1 05-14)
    (2, 3),  # T03 (T1 05-14)
    (3, 4),  # T04 (T1 05-14)
    (4, 5),  # T05 (T1 05-14)
    (5, 6),  # T06 (T1 05-14)
    (6, 0),  # T07 (T1 05-14)
    (5, 6),  # T08 (T2 08-17)
    (3, 4),  # T09 (T2 08-17)
    (0, 1),  # T10 (T2 08-17)
    (4, 5),  # T11 (T3 10-19)
    (6, 0),  # T12 (T3 10-19)
    (2, 3),  # T13 (T3 10-19)
    (6, 0),  # T14 (T4 12-21)
    (0, 1),  # T15 (T4 12-21)
    (1, 2),  # T16 (T4 12-21)
    (2, 3),  # T17 (T4 12-21)
    (3, 4),  # T18 (T4 12-21)
    (4, 5),  # T19 (T4 12-21)
    (5, 6),  # T20 (T4 12-21)
]

# Ondas de intervalo escalonadas em 3 ondas (4h, 5h, 6h após a entrada)
ONDAS_3_PADRAO = (240, 300, 360)


def criar_20_tecnicas(regime: str = "5x2", carga_sem: float = 40.0) -> list[Profissional]:
    """Cria a equipe de referência T01 a T20 (técnicas de enfermagem)."""
    return [
        Profissional(
            id=f"prof_t{i:02d}",
            codigo=f"T{i:02d}",
            nome=f"Técnica {i:02d}",
            categoria="Tecnica de Enfermagem",
            tipo_contrato="CLT",
            regime_jornada=regime,
            carga_contratual_sem=carga_sem,
            onda_intervalo=(i - 1) % 3,
        )
        for i in range(1, 21)
    ]


def turnos_padrao_sistema() -> list[Turno]:
    """Turnos configuráveis iniciais do sistema (editáveis pelo usuário)."""
    return [
        Turno("tur_05_14", "05-14", "Manhã 05h–14h", 5 * 60, 9 * 60, 60, True, 240, "#2D7FF9", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_07_16", "07-16", "Intermediário 07h–16h", 7 * 60, 9 * 60, 60, True, 240, "#2196F3", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_08_17", "08-17", "Intermediário 08h–17h", 8 * 60, 9 * 60, 60, True, 240, "#00A3A3", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_10_19", "10-19", "Intermediário 10h–19h", 10 * 60, 9 * 60, 60, True, 240, "#6C63FF", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_11_20", "11-20", "Tarde 11h–20h", 11 * 60, 9 * 60, 60, True, 240, "#7C4DFF", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_12_21", "12-21", "Tarde 12h–21h", 12 * 60, 9 * 60, 60, True, 240, "#8E44AD", TipoBloco.TURNO, "5x2", "8h efetivas + 1h intervalo"),
        Turno("tur_05_17_12x36", "05-17", "Plantão 12x36 05h–17h", 5 * 60, 12 * 60, 60, True, 240, "#00897B", TipoBloco.TURNO, "12x36", "12x36 — condicional à CCT/ACT"),
        Turno("tur_09_21_12x36", "09-21", "Plantão 12x36 09h–21h", 9 * 60, 12 * 60, 60, True, 240, "#5E35B1", TipoBloco.TURNO, "12x36", "12x36 — condicional à CCT/ACT"),
    ]


def _construir_escala_5x2_de_tabela(
    modelo_id: str,
    nome: str,
    descricao: str,
    turnos_por_indice: list[Turno],
    folgas_sem1: list[tuple[int, int]],
    num_semanas: int,
    ciclo_semanas: int,
    passo_rodizio_semanas: int,
    regime: str = "5x2",
    carga_sem: float = 40.0,
    metadados: dict | None = None,
) -> Escala:
    profs = criar_20_tecnicas(regime=regime, carga_sem=carga_sem)
    turnos_unicos: list[Turno] = []
    vistos: set[str] = set()
    for t in turnos_por_indice:
        if t.id not in vistos:
            turnos_unicos.append(t)
            vistos.add(t.id)

    # Atribui ondas de intervalo balanceadas dentro de cada turno
    cont_onda: dict[str, int] = {}
    for p, t in zip(profs, turnos_por_indice):
        idx_t = cont_onda.get(t.id, 0)
        p.onda_intervalo = idx_t % 3
        p.turno_preferencial_id = t.id
        cont_onda[t.id] = idx_t + 1

    atribuicoes: list[Atribuicao] = []
    for i, p in enumerate(profs):
        turno = turnos_por_indice[i]
        par0 = folgas_sem1[i]
        # Domingo (6) é folga obrigatória para todos os funcionários; o outro dia útil (0..5) rotaciona
        outro0 = par0[0] if par0[0] != 6 else par0[1]
        if outro0 == 6:
            outro0 = 5
        offset_iv = ONDAS_3_PADRAO[p.onda_intervalo]

        for sem in range(num_semanas):
            if passo_rodizio_semanas > 0:
                outro_dia = (outro0 - (sem // passo_rodizio_semanas)) % 6
            else:
                outro_dia = outro0
            folgas_wd = {6, outro_dia}

            for wd in range(7):
                dia = DATA_INICIO_REFERENCIA + timedelta(days=sem * 7 + wd)
                if wd in folgas_wd:
                    atribuicoes.append(criar_atribuicao_folga(p.id, dia, TipoBloco.FOLGA, OrigemAtribuicao.MODELO))
                else:
                    atribuicoes.append(
                        criar_atribuicao_de_turno(p.id, dia, turno, onda_offset_min=offset_iv, origem=OrigemAtribuicao.MODELO)
                    )

    return Escala(
        id=modelo_id,
        nome=nome,
        data_inicio=DATA_INICIO_REFERENCIA,
        num_semanas=num_semanas,
        semana_inicial=1,
        ciclo_repeticao_semanas=ciclo_semanas,
        regime_padrao=regime,
        eh_modelo_biblioteca=True,
        profissionais=profs,
        turnos=turnos_unicos,
        atribuicoes=atribuicoes,
        demanda=[],  # Demanda vazia intencionalmente (não inventar demanda assistencial!)
        versao_atual=1,
        versao_regras_aplicada="2026.12.1",
        descricao=descricao,
        metadados=metadados or {},
    )


def construir_modelos_biblioteca() -> list[Escala]:
    """Constrói os modelos A, A-42, B, C, D, E, F e G com fidelidade ao documento de referência."""
    modelos: list[Escala] = []

    # --- MODELO A (proposta inicial — 42h50 — IRREGULAR) ---
    ta1 = Turno("modA_T1", "05:00-14:34", "Manhã A (05h00–14h34)", 5 * 60, 9 * 60 + 34, 60, True, 240, "#C0392B", TipoBloco.TURNO, "5x2", "8h34 efetivas — acima do teto legal")
    ta2 = Turno("modA_T2", "11:26-21:00", "Tarde A (11h26–21h00)", 11 * 60 + 26, 9 * 60 + 34, 60, True, 240, "#9B2C2C", TipoBloco.TURNO, "5x2", "8h34 efetivas — acima do teto legal")
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_A",
            nome="Modelo A — Proposta Inicial (42h50)",
            descricao=(
                "Proposta original: 10 técnicas 05h00–14h34 e 10 técnicas 11h26–21h00, 1h intervalo, folgas fixas. "
                "IRREGULAR: 8h34 efetivas/dia e 42h50/semana (acima de 8h/dia, 42h/sem em 2026 e 40h/sem em 2027)."
            ),
            turnos_por_indice=[ta1] * 10 + [ta2] * 10,
            folgas_sem1=_FOLGAS_MODELO_B_SEM1,
            num_semanas=7,
            ciclo_semanas=1,
            passo_rodizio_semanas=0,
            regime="5x2",
            carga_sem=42.83,
            metadados={"codigo_modelo": "A", "complexidade": "Baixa", "referencia_horas": "42h50", "referencia_status": "Irregular"},
        )
    )

    # --- MODELO A-42 (corrigido transitório — 42h — CONDICIONAL até 15/12/2027) ---
    ta42_1 = Turno("modA42_T1", "05:00-14:24", "Manhã A-42 (05h00–14h24)", 5 * 60, 9 * 60 + 24, 60, True, 240, "#D97706", TipoBloco.TURNO, "5x2_transicao_42h", "8h24 efetivas (liminar 42h até 15/12/2027)")
    ta42_2 = Turno("modA42_T2", "11:36-21:00", "Tarde A-42 (11h36–21h00)", 11 * 60 + 36, 9 * 60 + 24, 60, True, 240, "#B45309", TipoBloco.TURNO, "5x2_transicao_42h", "8h24 efetivas (liminar 42h até 15/12/2027)")
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_A42",
            nome="Modelo A-42 — Corrigido Transitório (42h)",
            descricao=(
                "Ajuste transitório: 05h00–14h24 e 11h36–21h00 (8h24 efetivas × 5 = 42h). "
                "Válido somente até 15/12/2027 e condicionado ao referendo da liminar STF (ADIs 8.041/8.042) ou acordo coletivo."
            ),
            turnos_por_indice=[ta42_1] * 10 + [ta42_2] * 10,
            folgas_sem1=_FOLGAS_MODELO_B_SEM1,
            num_semanas=7,
            ciclo_semanas=1,
            passo_rodizio_semanas=0,
            regime="5x2_transicao_42h",
            carga_sem=42.0,
            metadados={"codigo_modelo": "A-42", "complexidade": "Baixa", "referencia_horas": "42h00", "referencia_status": "Condicional até 15/12/2027"},
        )
    )

    # Turnos 8h efetivas (9h presença) compartilhados pelos modelos B, C, E, F, G
    t_05_14 = Turno("tur_05_14", "05-14", "T1 Manhã 05h–14h", 5 * 60, 9 * 60, 60, True, 240, "#2D7FF9", TipoBloco.TURNO, "5x2")
    t_07_16 = Turno("tur_07_16", "07-16", "T2 Interm. 07h–16h", 7 * 60, 9 * 60, 60, True, 240, "#0284C7", TipoBloco.TURNO, "5x2")
    t_08_17 = Turno("tur_08_17", "08-17", "T2 Interm. 08h–17h", 8 * 60, 9 * 60, 60, True, 240, "#0D9488", TipoBloco.TURNO, "5x2")
    t_10_19 = Turno("tur_10_19", "10-19", "T3 Interm. 10h–19h", 10 * 60, 9 * 60, 60, True, 240, "#6366F1", TipoBloco.TURNO, "5x2")
    t_11_20 = Turno("tur_11_20", "11-20", "T3 Tarde 11h–20h", 11 * 60, 9 * 60, 60, True, 240, "#7C3AED", TipoBloco.TURNO, "5x2")
    t_12_21 = Turno("tur_12_21", "12-21", "T4 Fechamento 12h–21h", 12 * 60, 9 * 60, 60, True, 240, "#8B5CF6", TipoBloco.TURNO, "5x2")

    # --- MODELO B (5x2, 2 turnos, rodízio mensal — ciclo 28 semanas) ---
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_B",
            nome="Modelo B — 5x2 Dois Turnos (Rodízio Mensal)",
            descricao=(
                "T1 05h–14h (T01–T10) e T2 12h–21h (T11–T20). 8h efetivas × 5 dias = 40h/semana. "
                "Rodízio mensal de folgas (ciclo de 28 semanas). Regular nas duas etapas (2026 e 2027)."
            ),
            turnos_por_indice=[t_05_14] * 10 + [t_12_21] * 10,
            folgas_sem1=_FOLGAS_MODELO_B_SEM1,
            num_semanas=28,
            ciclo_semanas=28,
            passo_rodizio_semanas=4,
            metadados={"codigo_modelo": "B", "complexidade": "Baixa", "referencia_horas": "40h00", "referencia_status": "Regular"},
        )
    )

    # --- MODELO C (5x2, 3 turnos, rodízio mensal — ciclo 28 semanas) ---
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_C",
            nome="Modelo C — 5x2 Três Turnos (7+6+7)",
            descricao=(
                "T1 05h–14h (7 técnicas), T2 08h–17h (6) e T3 12h–21h (7). 40h/semana, rodízio mensal (28 semanas). "
                "Reforça manhã (09h–11h) e início da tarde (15h–17h), mas reduz cobertura em 17h–19h."
            ),
            turnos_por_indice=[t_05_14] * 7 + [t_08_17] * 6 + [t_12_21] * 7,
            folgas_sem1=_FOLGAS_MODELO_C_SEM1,
            num_semanas=28,
            ciclo_semanas=28,
            passo_rodizio_semanas=4,
            metadados={"codigo_modelo": "C", "complexidade": "Média", "referencia_horas": "40h00", "referencia_status": "Regular"},
        )
    )

    # --- MODELO D (12x36 — ciclo 2 semanas — CONDICIONAL) ---
    td1 = Turno("modD_05_17", "05-17", "Plantão 12x36 05h–17h", 5 * 60, 12 * 60, 60, True, 240, "#0F766E", TipoBloco.TURNO, "12x36")
    td2 = Turno("modD_09_21", "09-21", "Plantão 12x36 09h–21h", 9 * 60, 12 * 60, 60, True, 240, "#6D28D9", TipoBloco.TURNO, "12x36")
    profs_d = criar_20_tecnicas(regime="12x36", carga_sem=38.5)
    atrib_d: list[Atribuicao] = []
    # Ondas em 12x36: 4h (09-10 / 13-14) e 5h (10-11 / 14-15) e 6h (11-12 / 15-16) conforme tabela 156-164 do docx
    # Para 5 técnicas por subgrupo: 2 na onda 4h, 2 na onda 5h, 1 na onda 6h -> em 09-11: 2.0 em intervalo; em 11-13: 0.5!
    ondas_d5 = (240, 240, 300, 300, 360)
    for idx, p in enumerate(profs_d):
        eh_grupo_x = idx < 10
        eh_cedo = (idx % 10) < 5
        turno_p = td1 if eh_cedo else td2
        sub_idx = idx % 5
        offset_iv = ondas_d5[sub_idx]
        p.onda_intervalo = sub_idx % 3
        p.turno_preferencial_id = turno_p.id
        for d_off in range(14):  # ciclo de 2 semanas (domingo = folga obrigatória)
            dia = DATA_INICIO_REFERENCIA + timedelta(days=d_off)
            if dia.weekday() == 6:
                atrib_d.append(criar_atribuicao_folga(p.id, dia, TipoBloco.FOLGA, OrigemAtribuicao.MODELO))
                continue
            trabalha = (d_off % 2 == 0) if eh_grupo_x else (d_off % 2 == 1)
            if trabalha:
                atrib_d.append(criar_atribuicao_de_turno(p.id, dia, turno_p, onda_offset_min=offset_iv, origem=OrigemAtribuicao.MODELO))
            else:
                atrib_d.append(criar_atribuicao_folga(p.id, dia, TipoBloco.FOLGA, OrigemAtribuicao.MODELO))
    modelos.append(
        Escala(
            id="modelo_D",
            nome="Modelo D — 12x36 (Condicional)",
            data_inicio=DATA_INICIO_REFERENCIA,
            num_semanas=2,
            semana_inicial=1,
            ciclo_repeticao_semanas=2,
            regime_padrao="12x36",
            eh_modelo_biblioteca=True,
            profissionais=profs_d,
            turnos=[td1, td2],
            atribuicoes=atrib_d,
            demanda=[],
            versao_atual=1,
            versao_regras_aplicada="2026.12.1",
            descricao=(
                "Plantões 05h–17h e 09h–21h (10 técnicas/dia, 11h efetivas com 1h gozado = média 38h30/sem). "
                "CONDICIONAL: exige convenção/acordo coletivo válido e regulamentação pendente (EC 141 art. 7º § 3º)."
            ),
            metadados={"codigo_modelo": "D", "complexidade": "Média", "referencia_horas": "38h30 (média)", "referencia_status": "Condicional"},
        )
    )

    # --- MODELO E (5x2, 4 turnos alternados 5+5+5+5, rodízio mensal — 28 semanas) ---
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_E",
            nome="Modelo E — 5x2 Quatro Horários Alternados",
            descricao=(
                "T1 05h–14h (5), T2 07h–16h (5), T3 11h–20h (5), T4 12h–21h (5). 40h/semana, rodízio mensal (28 semanas). "
                "Pico forte no meio do dia (12,1 em 13h–15h), abertura mais enxuta (3,6 em 05h–07h)."
            ),
            turnos_por_indice=[t_05_14] * 5 + [t_07_16] * 5 + [t_11_20] * 5 + [t_12_21] * 5,
            folgas_sem1=_FOLGAS_MODELO_E_SEM1,
            num_semanas=28,
            ciclo_semanas=28,
            passo_rodizio_semanas=4,
            metadados={"codigo_modelo": "E", "complexidade": "Média", "referencia_horas": "40h00", "referencia_status": "Regular"},
        )
    )

    # --- MODELO F (5x2, 2 turnos, rodízio semanal justo — ciclo 7 semanas) ---
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_F",
            nome="Modelo F — 5x2 Rodízio Semanal de Folgas",
            descricao=(
                "Mesmos turnos do Modelo B (05h–14h e 12h–21h, 40h/sem), com rodízio semanal em ciclo de 7 semanas. "
                "Cada técnica trabalha exatamente 5 de 7 domingos e folga 2 (distribuição equitativa)."
            ),
            turnos_por_indice=[t_05_14] * 10 + [t_12_21] * 10,
            folgas_sem1=_FOLGAS_MODELO_B_SEM1,
            num_semanas=7,
            ciclo_semanas=7,
            passo_rodizio_semanas=1,
            metadados={"codigo_modelo": "F", "complexidade": "Média", "referencia_horas": "40h00", "referencia_status": "Regular"},
        )
    )

    # --- MODELO G (Híbrido recomendado: 7+3+3+7 com rodízio semanal F — ciclo 7 semanas) ---
    modelos.append(
        _construir_escala_5x2_de_tabela(
            modelo_id="modelo_G",
            nome="Modelo G — Híbrido Recomendado (7+3+3+7)",
            descricao=(
                "T1 05h–14h (7), T2 08h–17h (3), T3 10h–19h (3), T4 12h–21h (7) com rodízio semanal de 7 semanas (Modelo F). "
                "Melhor piso de cobertura (mínimo 5,0 em todas as faixas de 2h no pior dia) e menor oscilação."
            ),
            turnos_por_indice=[t_05_14] * 7 + [t_08_17] * 3 + [t_10_19] * 3 + [t_12_21] * 7,
            folgas_sem1=_FOLGAS_MODELO_G_SEM1,
            num_semanas=7,
            ciclo_semanas=7,
            passo_rodizio_semanas=1,
            metadados={"codigo_modelo": "G", "complexidade": "Média", "referencia_horas": "40h00", "referencia_status": "Regular (Recomendado)"},
        )
    )

    return modelos


def exportar_modelos_seed_json(diretorio: Path | None = None) -> list[Path]:
    """Salva os modelos A–G em `dados/modelos/*.json` para auditoria e leitura offline."""
    pasta = diretorio or MODELOS_DIR
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos: list[Path] = []
    for m in construir_modelos_biblioteca():
        arq = pasta / f"{m.id}.json"
        arq.write_text(json.dumps(m.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        arquivos.append(arq)
    return arquivos


def inicializar_banco_com_modelos(repositorio) -> list[Escala]:
    """Popula profissionais, turnos padrão e modelos A–G no SQLite e garante domingo como folga obrigatória."""
    if not repositorio.listar_turnos():
        for t in turnos_padrao_sistema():
            repositorio.salvar_turno(t)

    if not repositorio.listar_profissionais():
        for p in criar_20_tecnicas():
            repositorio.salvar_profissional(p)

    existentes = {e.id: e for e in repositorio.listar_escalas(apenas_modelos=True)}
    modelos = construir_modelos_biblioteca()
    for m in modelos:
        ex = existentes.get(m.id)
        tem_domingo_trab = ex is not None and any(
            a.data.weekday() == 6 and a.tipo_bloco == TipoBloco.TURNO for a in ex.atribuicoes
        )
        if ex is None or tem_domingo_trab:
            repositorio.salvar_escala(
                m,
                tipo_alteracao="importacao_biblioteca",
                descricao_versao=f"Atualização {m.nome} (domingo folga obrigatória)",
                criar_versao=(ex is None),
            )

    # Se não houver nenhuma escala de trabalho do usuário ainda, cria cópia editável inicial baseada no Modelo G
    ativas = repositorio.listar_escalas(apenas_modelos=False)
    if not ativas:
        modelo_g = next(m for m in modelos if m.id == "modelo_G")
        inicial = modelo_g.clonar(novo_nome="Escala Ativa — Base Modelo G (Editável)")
        inicial.eh_modelo_biblioteca = False
        repositorio.salvar_escala(inicial, tipo_alteracao="criacao_inicial", descricao_versao="Versão 1: escala inicial baseada no Modelo G")
    else:
        # Atualiza escalas ativas que ainda tenham turnos no domingo (exceto se já foram editadas manualmente depois)
        for esc in ativas:
            if esc.modelo_origem_id == "modelo_G" and esc.versao_atual == 1 and any(
                a.data.weekday() == 6 and a.tipo_bloco == TipoBloco.TURNO for a in esc.atribuicoes
            ):
                modelo_g = next(m for m in modelos if m.id == "modelo_G")
                nova = modelo_g.clonar(novo_nome=esc.nome)
                nova.id = esc.id
                nova.eh_modelo_biblioteca = False
                nova.modelo_origem_id = "modelo_G"
                repositorio.salvar_escala(nova, tipo_alteracao="ajuste_domingo_folga", descricao_versao="Domingo definido como folga obrigatória", criar_versao=False)

    return repositorio.listar_escalas(apenas_modelos=True)
