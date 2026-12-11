"""Testes de descanso entre jornadas (interjornada), descanso semanal (DSR + 11h) e 12x36."""

from datetime import date, timedelta

from escala_app.dominio.descanso import avaliar_descanso_semanal, calcular_descansos_entre_turnos
from escala_app.dominio.modelos import Atribuicao, Escala, IntervaloBloco, Profissional, Semaforo, TipoBloco
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.dominio.validacao import validar_atribuicao_candidata, validar_escala


def test_interjornada_21h_para_05h_violada():
    """Sair às 21h e voltar às 05h do dia seguinte = 8h de descanso (< 11h exigidas)."""
    regras = carregar_conjunto_regras()
    p = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)
    a1 = Atribuicao("a1", "p1", d0, TipoBloco.TURNO, rotulo="12-21", hora_inicio_min=12 * 60, duracao_presenca_min=9 * 60, intervalos=[IntervaloBloco(240, 60)])
    a2 = Atribuicao("a2", "p1", d0 + timedelta(days=1), TipoBloco.TURNO, rotulo="05-14", hora_inicio_min=5 * 60, duracao_presenca_min=9 * 60, intervalos=[IntervaloBloco(240, 60)])
    esc = Escala("e1", "Teste Interjornada", d0, num_semanas=1, profissionais=[p], atribuicoes=[a1])

    cand = validar_atribuicao_candidata(esc, a2, regras)
    assert not cand.permitido
    assert cand.semaforo == Semaforo.VERMELHO
    assert "8h00" in cand.motivo
    assert "11" in cand.motivo


def test_troca_tarde_para_manha_apos_2_folgas_56h_abaixo_de_59h():
    """Referência do Modelo F: sair 21h + 2 folgas + entrar 05h = 56h (< 59h = 11h + 2*24h)."""
    regras = carregar_conjunto_regras()
    p = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)
    atrs = [
        Atribuicao("a0", "p1", d0, TipoBloco.TURNO, rotulo="12-21", hora_inicio_min=12 * 60, duracao_presenca_min=9 * 60, intervalos=[IntervaloBloco(240, 60)]),
        Atribuicao("a1", "p1", d0 + timedelta(days=1), TipoBloco.FOLGA, rotulo="F"),
        Atribuicao("a2", "p1", d0 + timedelta(days=2), TipoBloco.FOLGA, rotulo="F"),
        Atribuicao("a3", "p1", d0 + timedelta(days=3), TipoBloco.TURNO, rotulo="05-14", hora_inicio_min=5 * 60, duracao_presenca_min=9 * 60, intervalos=[IntervaloBloco(240, 60)]),
    ]
    esc = Escala("e2", "Teste 56h vs 59h", d0, num_semanas=1, profissionais=[p], atribuicoes=atrs)
    desc = calcular_descansos_entre_turnos(esc, p, regras)
    assert len(desc) == 1
    assert abs(desc[0].horas_descanso - 56.0) < 0.01
    assert abs(desc[0].minimo_exigido_horas - 59.0) < 0.01
    assert not desc[0].conforme


def test_descanso_semanal_exige_2_folgas_apos_16_12_2026():
    regras = carregar_conjunto_regras()
    p = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)
    # 6 dias trabalhados + 1 folga (6x1) -> irregular após 16/12/2026
    atrs = [
        Atribuicao(
            f"a{i}", "p1", d0 + timedelta(days=i),
            TipoBloco.TURNO if i < 6 else TipoBloco.FOLGA,
            rotulo="05-14" if i < 6 else "F",
            hora_inicio_min=300 if i < 6 else None,
            duracao_presenca_min=540 if i < 6 else 0,
            intervalos=[IntervaloBloco(240, 60)] if i < 6 else [],
        )
        for i in range(7)
    ]
    esc = Escala("e3", "6x1 Irregular", d0, num_semanas=1, profissionais=[p], atribuicoes=atrs)
    dsr = avaliar_descanso_semanal(esc, p, regras)
    assert not dsr[0].conforme
    val = validar_escala(esc, regras)
    assert val.semaforo_geral == Semaforo.VERMELHO
    assert "DESCANSO_SEMANAL_2_DIAS" in val.regras_violadas
