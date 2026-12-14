"""Testes obrigatórios de referência das Escalas A até G (com domingo como folga obrigatória)."""

from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import Semaforo, TipoBloco
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.dominio.tempo import formatar_duracao
from escala_app.dominio.validacao import validar_escala
from escala_app.servicos.importar import construir_modelos_biblioteca


def test_casos_referencia_obrigatorios_modelo_a_e_b():
    """Casos obrigatórios:
    - Modelo A: 42h50 — irregular (VERMELHO, sem selo de conformidade).
    - Modelo B: 40h00 — regular (VERDE, CONFORME), domingo como folga obrigatória.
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

    # Modelo B
    val_b = validar_escala(modelos["modelo_B"], regras)
    cob_b = calcular_cobertura_escala(modelos["modelo_B"])
    pont_b = calcular_pontuacao_escala(modelos["modelo_B"], regras, val_b, cob_b)
    j_b = next(iter(val_b.jornadas.values()))
    assert formatar_duracao(int(round(j_b.media_semanal_efetiva_min))) == "40h00"
    assert val_b.semaforo_geral == Semaforo.VERDE
    assert pont_b.selo_conformidade == "CONFORME"
    assert all(j.domingos_trabalhados == 0 for j in val_b.jornadas.values())


def test_todos_modelos_a_ate_g_respeitam_domingo_folga_obrigatoria():
    regras = carregar_conjunto_regras()
    modelos = {m.id: m for m in construir_modelos_biblioteca()}

    esperado = {
        "modelo_A":   Semaforo.VERMELHO,
        "modelo_A42": Semaforo.AMARELO,
        "modelo_B":   Semaforo.VERDE,
        "modelo_C":   Semaforo.VERDE,
        "modelo_D":   Semaforo.AMARELO,
        "modelo_E":   Semaforo.VERDE,
        "modelo_F":   Semaforo.VERDE,
        "modelo_G":   Semaforo.VERDE,
    }

    for mid, sem_esp in esperado.items():
        m = modelos[mid]
        # Nenhuma atribuição de turno no domingo
        for a in m.atribuicoes:
            if a.data.weekday() == 6:
                assert a.tipo_bloco != TipoBloco.TURNO, f"{mid}: turno encontrado no domingo {a.data}"
        val = validar_escala(m, regras)
        assert val.semaforo_geral == sem_esp, f"{mid}: esperado {sem_esp}, obtido {val.semaforo_geral}"
        assert all(j.domingos_trabalhados == 0 for j in val.jornadas.values())
