"""Testes do motor de regras JSON: vigências EC 141/2026, versionamento histórico e regime 12x36 condicional."""

from datetime import date, timedelta
from pathlib import Path
import shutil

from escala_app.config import SEED_DATA_DIR
from escala_app.dominio.modelos import Atribuicao, Escala, IntervaloBloco, Profissional, Semaforo, TipoBloco
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.dominio.validacao import validar_escala


def test_vigencia_progressiva_ec_141_2026():
    regras = carregar_conjunto_regras()
    assert regras.limite_semanal_horas(date(2026, 12, 10))[0] == 44.0
    assert regras.limite_semanal_horas(date(2026, 12, 21))[0] == 42.0
    assert regras.limite_semanal_horas(date(2027, 12, 20))[0] == 40.0

    assert regras.repousos_semanais_minimos(date(2026, 12, 10))[0] == 1
    assert regras.repousos_semanais_minimos(date(2026, 12, 21))[0] == 2


def test_atualizacao_regra_preserva_versao_historica(tmp_path: Path):
    dst = tmp_path / "regras"
    shutil.copytree(SEED_DATA_DIR / "regras", dst)
    conj = carregar_conjunto_regras(dst)
    versao_antes = conj.versao

    nova = conj.atualizar_regra_preservando_historico(
        regra_id="DESCANSO_INTERJORNADA_001",
        novo_valor=12.0,
        nova_vigencia_inicio=date(2027, 1, 1),
        nova_referencia="CCT 2027",
    )
    assert nova.valor == 12.0
    assert nova.versao_regra == 2
    assert conj.versao != versao_antes
    assert len(conj.historico_regras) == 1

    # Avaliação histórica (2026) continua usando 11h; futura (2027) usa 12h!
    recarregado = carregar_conjunto_regras(dst)
    assert recarregado.obter_valor("DESCANSO_INTERJORNADA_001", 0, data_ref=date(2026, 12, 21)) == 11.0
    assert recarregado.obter_valor("DESCANSO_INTERJORNADA_001", 0, data_ref=date(2027, 2, 1)) == 12.0


def test_escala_vazia_e_regime_nao_informado_ficam_cinza():
    regras = carregar_conjunto_regras()
    p = Profissional("p1", "T01", "Técnica 01", regime_jornada="nao_informado")
    esc = Escala("e1", "Sem regime", date(2026, 12, 21), num_semanas=1, profissionais=[p])
    val = validar_escala(esc, regras)
    assert val.semaforo_geral == Semaforo.CINZA


def test_12x36_sem_cct_fica_amarelo_condicional():
    regras = carregar_conjunto_regras()
    p = Profissional("p1", "T01", "Técnica 01", regime_jornada="12x36")
    d0 = date(2026, 12, 21)
    atrs = []
    for i in range(14):
        d = d0 + timedelta(days=i)
        if i % 2 == 0 and d.weekday() != 6:
            atrs.append(Atribuicao(f"a{i}", "p1", d, TipoBloco.TURNO, rotulo="05-17", hora_inicio_min=300, duracao_presenca_min=720, intervalos=[IntervaloBloco(240, 60, True, True)]))
        else:
            atrs.append(Atribuicao(f"a{i}", "p1", d, TipoBloco.FOLGA, rotulo="F"))
    esc = Escala("e12", "12x36", d0, num_semanas=2, regime_padrao="12x36", profissionais=[p], atribuicoes=atrs)
    val = validar_escala(esc, regras)
    assert val.semaforo_geral == Semaforo.AMARELO
    assert "REGIME_12X36_EXIGE_INSTRUMENTO" in val.regras_pendentes
