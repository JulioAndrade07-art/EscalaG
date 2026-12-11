"""Testes de cálculo de jornada: turnos normais, meia-noite, intervalos, ciclos e dias consecutivos."""

from datetime import date, timedelta

from escala_app.dominio.jornada import calcular_jornada_profissional
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    IntervaloBloco,
    Profissional,
    TipoBloco,
)
from escala_app.dominio.tempo import duracao_entre_horarios, formatar_duracao, inicio_fim_reais, minutos_noturnos


def test_turno_normal_8h_efetivas():
    p = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)  # Segunda
    atrs = [
        Atribuicao(
            id=f"a{i}",
            profissional_id="p1",
            data=d0 + timedelta(days=i),
            tipo_bloco=TipoBloco.TURNO if i < 5 else TipoBloco.FOLGA,
            rotulo="05-14" if i < 5 else "F",
            hora_inicio_min=300 if i < 5 else None,
            duracao_presenca_min=540 if i < 5 else 0,
            intervalos=[IntervaloBloco(240, 60, True, True)] if i < 5 else [],
        )
        for i in range(7)
    ]
    esc = Escala("e1", "Teste", d0, num_semanas=1, profissionais=[p], atribuicoes=atrs)
    res = calcular_jornada_profissional(esc, p)
    assert res.total_dias_trabalhados == 5
    assert res.total_dias_folga == 2
    assert res.total_horas_efetivas_min == 40 * 60
    assert res.max_jornada_diaria_min == 8 * 60
    assert res.max_dias_consecutivos == 5
    assert formatar_duracao(res.total_horas_efetivas_min) == "40h00"


def test_turno_atravessando_meia_noite():
    d0 = date(2026, 12, 21)
    # 22:00 às 06:00 = 8h (480 min) atravessando meia-noite
    assert duracao_entre_horarios(22 * 60, 6 * 60) == 480
    ini, fim = inicio_fim_reais(d0, 22 * 60, 480)
    assert ini.day == 21 and ini.hour == 22
    assert fim.day == 22 and fim.hour == 6
    # 22:00 às 05:00 = 7h noturnas (420 min)
    assert minutos_noturnos(22 * 60, 480) == 420
    # 05:00 às 21:00 = 0 min noturnos
    assert minutos_noturnos(5 * 60, 9 * 60) == 0


def test_modelo_a_calcula_8h34_e_42h50():
    p = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)
    atrs = [
        Atribuicao(
            id=f"a{i}",
            profissional_id="p1",
            data=d0 + timedelta(days=i),
            tipo_bloco=TipoBloco.TURNO if i < 5 else TipoBloco.FOLGA,
            rotulo="05:00-14:34" if i < 5 else "F",
            hora_inicio_min=300 if i < 5 else None,
            duracao_presenca_min=574 if i < 5 else 0,  # 9h34
            intervalos=[IntervaloBloco(240, 60, True, True)] if i < 5 else [],
        )
        for i in range(7)
    ]
    esc = Escala("eA", "Modelo A", d0, num_semanas=1, profissionais=[p], atribuicoes=atrs)
    res = calcular_jornada_profissional(esc, p)
    assert formatar_duracao(res.max_jornada_diaria_min) == "8h34"
    assert formatar_duracao(res.total_horas_efetivas_min) == "42h50"
