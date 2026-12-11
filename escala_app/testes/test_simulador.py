"""Testes do simulador 'E Se?': faltas, férias, sugestões estritamente conformes e preservação da original."""

from datetime import date

from escala_app.dominio.modelos import Semaforo, TipoBloco
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.servicos.importar import construir_modelos_biblioteca
from escala_app.servicos.simulador import simular_aumento_demanda, simular_falta, simular_ferias


def test_simular_falta_nao_altera_original_e_sugere_substituicoes_conformes():
    regras = carregar_conjunto_regras()
    modelo_g = next(m for m in construir_modelos_biblioteca() if m.id == "modelo_G").clonar()
    dia = date(2026, 12, 24)  # Quinta-feira (T05 trabalha 05-14)
    at_antes = modelo_g.obter_atribuicao("prof_t05", dia)
    assert at_antes is not None and at_antes.tipo_bloco == TipoBloco.TURNO

    res = simular_falta(modelo_g, "prof_t05", dia, regras)

    # Original permanece intacta!
    assert modelo_g.obter_atribuicao("prof_t05", dia).tipo_bloco == TipoBloco.TURNO
    # Simulada marca afastamento
    assert res.escala_simulada.obter_atribuicao("prof_t05", dia).tipo_bloco == TipoBloco.AFASTAMENTO
    # Sugestões nunca violam regras trabalhistas!
    assert len(res.sugestoes) >= 1
    assert all(s.semaforo_pos_troca != Semaforo.VERMELHO for s in res.sugestoes)


def test_simular_ferias_e_aumento_demanda():
    regras = carregar_conjunto_regras()
    modelo_g = next(m for m in construir_modelos_biblioteca() if m.id == "modelo_G").clonar()

    res_f = simular_ferias(modelo_g, ["prof_t01", "prof_t02"], date(2026, 12, 21), date(2026, 12, 27), regras)
    assert res_f.escala_simulada.obter_atribuicao("prof_t01", date(2026, 12, 23)).tipo_bloco == TipoBloco.FERIAS
    assert res_f.cobertura_simulada.pior_dia_faixa_2h <= res_f.cobertura_original.pior_dia_faixa_2h

    res_d = simular_aumento_demanda(modelo_g, acrescimo_minimo=2, regras=regras, demanda_base_padrao=5)
    assert res_d.cobertura_simulada.demanda_configurada
    assert res_d.cobertura_simulada.faixas_abaixo_demanda > 0
