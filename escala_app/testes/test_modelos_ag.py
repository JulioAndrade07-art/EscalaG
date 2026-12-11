"""Testes obrigatórios de referência contra os cálculos verificados das Escalas A até G."""

from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import Semaforo
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.dominio.tempo import formatar_duracao
from escala_app.dominio.validacao import validar_escala
from escala_app.servicos.importar import construir_modelos_biblioteca


def test_casos_referencia_obrigatorios_modelo_a_e_b():
    """Casos obrigatórios da Seção 20:
    - Modelo A: 42h50 — irregular (VERMELHO, sem selo de conformidade).
    - Modelo B: 40h — regular (VERDE, CONFORME).
    """
    regras = carregar_conjunto_regras()
    modelos = {m.id: m for m in construir_modelos_biblioteca()}

    # Modelo A
    val_a = validar_escala(modelos["modelo_A"], regras)
    cob_a = calcular_cobertura_escala(modelos["modelo_A"])
    pont_a = calcular_pontuacao_escala(modelos["modelo_A"], regras, val_a, cob_a)
    j_a = next(iter(val_a.jornadas.values()))
    assert formatar_duracao(int(round(j_a.media_semanal_efetiva_min))) == "42h50"
    assert formatar_duracao(j_a.max_jornada_diaria_min) == "8h34"
    assert val_a.semaforo_geral == Semaforo.VERMELHO
    assert pont_a.selo_conformidade == "IRREGULAR"
    assert abs(cob_a.piso_faixa_2h - 4.6) < 0.15
    assert abs(cob_a.pico_faixa_2h - 12.7) < 0.15

    # Modelo B
    val_b = validar_escala(modelos["modelo_B"], regras)
    cob_b = calcular_cobertura_escala(modelos["modelo_B"])
    pont_b = calcular_pontuacao_escala(modelos["modelo_B"], regras, val_b, cob_b)
    j_b = next(iter(val_b.jornadas.values()))
    assert formatar_duracao(int(round(j_b.media_semanal_efetiva_min))) == "40h00"
    assert val_b.semaforo_geral == Semaforo.VERDE
    assert pont_b.selo_conformidade == "CONFORME"
    assert abs(cob_b.piso_faixa_2h - 4.6) < 0.15
    assert abs(cob_b.pico_faixa_2h - 10.7) < 0.15


def test_todos_modelos_a_ate_g_reproduzem_documento_referencia():
    regras = carregar_conjunto_regras()
    modelos = {m.id: m for m in construir_modelos_biblioteca()}

    esperado = {
        "modelo_A":   (Semaforo.VERMELHO, 4.6, 12.7, 4.0),
        "modelo_A42": (Semaforo.AMARELO,  4.6, 12.1, 4.0),
        "modelo_B":   (Semaforo.VERDE,    4.6, 10.7, 4.0),
        "modelo_C":   (Semaforo.VERDE,    3.6, 10.4, 3.0),
        "modelo_D":   (Semaforo.AMARELO,  5.0,  9.5, 5.0),
        "modelo_E":   (Semaforo.VERDE,    3.6, 12.1, 3.0),
        "modelo_F":   (Semaforo.VERDE,    4.6, 10.7, 4.0),
        "modelo_G":   (Semaforo.VERDE,    5.0, 10.7, 5.0),
    }

    for mid, (sem_esp, piso_esp, pico_esp, pior_esp) in esperado.items():
        m = modelos[mid]
        val = validar_escala(m, regras)
        cob = calcular_cobertura_escala(m)
        assert val.semaforo_geral == sem_esp, f"{mid}: esperado {sem_esp}, obtido {val.semaforo_geral}"
        assert abs(cob.piso_faixa_2h - piso_esp) < 0.15, f"{mid}: piso {cob.piso_faixa_2h} != {piso_esp}"
        assert abs(cob.pico_faixa_2h - pico_esp) < 0.15, f"{mid}: pico {cob.pico_faixa_2h} != {pico_esp}"
        assert abs(cob.pior_dia_faixa_2h - pior_esp) < 0.15, f"{mid}: pior {cob.pior_dia_faixa_2h} != {pior_esp}"

    # No Modelo F e G (ciclo 7 semanas), TODAS as 20 técnicas trabalham exatamente 5 de 7 domingos!
    for mid in ("modelo_F", "modelo_G"):
        val = validar_escala(modelos[mid], regras)
        for j in val.jornadas.values():
            assert j.domingos_trabalhados == 5
            assert j.total_domingos_ciclo == 7
            assert j.max_dias_consecutivos <= 5
