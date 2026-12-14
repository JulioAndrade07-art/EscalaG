"""Testes de geração automática de rodízios: viável, inviável, demanda impossível e justiça."""

from datetime import date

from escala_app.dominio.modelos import FaixaDemanda, Semaforo, TipoBloco, Turno
from escala_app.dominio.otimizacao import ParametrosGeracao, gerar_escala_automatica
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.dominio.validacao import validar_escala
from escala_app.servicos.importar import criar_20_tecnicas


def test_geracao_automatica_viavel_7_semanas_justa():
    regras = carregar_conjunto_regras()
    profs = criar_20_tecnicas()
    turnos = [
        Turno("t1", "05-14", "Manhã", 300, 540, 60, True, 240, "#2D7FF9", TipoBloco.TURNO, "5x2"),
        Turno("t2", "12-21", "Tarde", 720, 540, 60, True, 240, "#8B5CF6", TipoBloco.TURNO, "5x2"),
    ]
    params = ParametrosGeracao(
        nome_escala="Auto 7s",
        data_inicio=date(2026, 12, 21),
        profissionais=profs,
        turnos=turnos,
        num_semanas=7,
        folgas_por_semana=2,
        frequencia_rodizio_semanas=1,
    )
    res = gerar_escala_automatica(params, regras)
    assert res.sucesso
    assert res.escala is not None
    assert res.semaforo == Semaforo.VERDE

    val = validar_escala(res.escala, regras)
    domingos = [j.domingos_trabalhados for j in val.jornadas.values()]
    assert all(d == 0 for d in domingos)
    assert all(j.max_dias_consecutivos <= 6 for j in val.jornadas.values())


def test_geracao_inviavel_explica_restricoes_impeditivas():
    regras = carregar_conjunto_regras()
    profs = criar_20_tecnicas()[:4]  # Apenas 4 técnicas
    turnos = [Turno("t1", "05-14", "Manhã", 300, 540, 60, True, 240, "#2D7FF9", TipoBloco.TURNO, "5x2")]

    # Demanda impossível (exige 10 simultâneas com apenas 4 técnicas) + apenas 1 folga/semana (proibido em 21/12/2026)
    params = ParametrosGeracao(
        nome_escala="Inviável",
        data_inicio=date(2026, 12, 21),
        profissionais=profs,
        turnos=turnos,
        num_semanas=2,
        folgas_por_semana=1,
        demanda=[FaixaDemanda(5 * 60, 14 * 60, minimo_profissionais=10)],
    )
    res = gerar_escala_automatica(params, regras)
    assert not res.sucesso
    assert res.escala is None
    assert len(res.restricoes_obrigatorias_impeditivas) >= 2
