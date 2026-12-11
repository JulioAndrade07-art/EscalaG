"""Testes de cobertura assistencial minuto a minuto e demanda não configurada vs configurada."""

from datetime import date

from escala_app.dominio.cobertura import SituacaoCobertura, calcular_cobertura_escala, calcular_fluxo_dia
from escala_app.dominio.modelos import FaixaDemanda
from escala_app.servicos.importar import construir_modelos_biblioteca


def test_demanda_vazia_nao_classifica_como_adequada_ou_inadequada():
    modelo_g = next(m for m in construir_modelos_biblioteca() if m.id == "modelo_G")
    cob = calcular_cobertura_escala(modelo_g)
    assert not cob.demanda_configurada
    assert all(f.situacao == SituacaoCobertura.NAO_AVALIADO for f in cob.faixas_1h)
    assert all(f.demanda_minima is None for f in cob.faixas_2h)


def test_demanda_configurada_classifica_abaixo_e_dentro():
    modelo_g = next(m for m in construir_modelos_biblioteca() if m.id == "modelo_G").clonar()
    # No Modelo G, o piso em todas as faixas 2h é 5.0; exigindo 5 -> 0 abaixo; exigindo 7 nas pontas -> abaixo!
    modelo_g.demanda = [FaixaDemanda(5 * 60, 21 * 60, minimo_profissionais=5)]
    cob5 = calcular_cobertura_escala(modelo_g)
    assert cob5.demanda_configurada
    assert all(f.situacao in (SituacaoCobertura.DENTRO, SituacaoCobertura.ACIMA) for f in cob5.faixas_2h)

    modelo_g.demanda = [FaixaDemanda(5 * 60, 7 * 60, minimo_profissionais=7)]
    cob7 = calcular_cobertura_escala(modelo_g)
    faixa_05_07 = cob7.faixas_2h[0]
    assert faixa_05_07.situacao == SituacaoCobertura.ABAIXO


def test_fluxo_dia_detalha_entradas_saidas_e_intervalos():
    modelo_g = next(m for m in construir_modelos_biblioteca() if m.id == "modelo_G")
    fluxo = calcular_fluxo_dia(modelo_g, date(2026, 12, 21))
    assert len(fluxo.quem_entra_por_hora[5]) >= 5
    assert len(fluxo.quem_sai_por_hora[20]) >= 5
    assert sum(len(v) for v in fluxo.quem_intervalo_por_hora.values()) > 0
