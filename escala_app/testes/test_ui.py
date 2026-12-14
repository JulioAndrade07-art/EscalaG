"""Testes automatizados de interface PySide6 (arrastar, encaixar, rejeitar, redimensionar, Undo/Redo, biblioteca)."""

from __future__ import annotations

from datetime import date, timedelta
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
import pytest

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.modelos import Escala, Profissional, Semaforo, TipoBloco, Turno
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.ui.janela_principal import JanelaPrincipal
from escala_app.ui.temas.escuro import QSS_TEMA_ESCURO


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(QSS_TEMA_ESCURO)
    return app


def test_janela_principal_navegacao_e_modelos_biblioteca(qapp, tmp_path: Path):
    repo = RepositorioSQLite(tmp_path / "ui_nav.db")
    regras = carregar_conjunto_regras()
    win = JanelaPrincipal(repo=repo, regras=regras)
    qapp.processEvents()

    # Navega pelas 4 telas principais sem erros
    for idx in (0, 1, 2, 3, 0):
        win.ir_para_tela(idx)
        qapp.processEvents()
        assert win.stack.currentIndex() == idx

    # Abre Modelo B da biblioteca -> cria cópia editável sem alterar o original da biblioteca
    modelos_antes = repo.listar_escalas(apenas_modelos=True)
    modelo_b = next(m for m in modelos_antes if m.id == "modelo_B")
    win.tela_biblioteca._clonar_e_abrir(modelo_b)
    qapp.processEvents()

    assert win.stack.currentIndex() == 0
    assert win.tela_montar.escala is not None
    assert win.tela_montar.escala.id != "modelo_B"
    assert not win.tela_montar.escala.eh_modelo_biblioteca
    win.close()


def test_editor_encaixar_rejeitar_redimensionar_undo_redo_copiar_e_padrao(qapp, tmp_path: Path):
    repo = RepositorioSQLite(tmp_path / "ui_editor.db")
    regras = carregar_conjunto_regras()
    win = JanelaPrincipal(repo=repo, regras=regras)

    t_manha = Turno("tm", "05-14", "Manhã", 5 * 60, 9 * 60, 60, True, 240, "#2D7FF9", TipoBloco.TURNO, "5x2")
    t_tarde = Turno("tt", "12-21", "Tarde", 12 * 60, 9 * 60, 60, True, 240, "#8B5CF6", TipoBloco.TURNO, "5x2")
    p1 = Profissional("p1", "T01", "Técnica 01")
    d0 = date(2026, 12, 21)

    esc = Escala(
        id="esc_ui_teste",
        nome="Teste Editor",
        data_inicio=d0,
        num_semanas=1,
        profissionais=[p1],
        turnos=[t_manha, t_tarde],
    )
    repo.salvar_escala(esc)
    win.tela_montar.carregar_escala(esc)
    qapp.processEvents()

    cena = win.tela_montar.cena

    # 1. Encaixar turno 12-21 na Segunda (row=0, col=0) -> permitido
    ok = cena.aplicar_peca_paleta({"tipo_bloco": TipoBloco.TURNO.value, "turno": t_tarde.to_dict()}, 0, 0)
    assert ok
    assert win.tela_montar.escala.obter_atribuicao("p1", d0).rotulo == "12-21"

    # 2. Tentar encaixar turno 05-14 na Terça (row=0, col=1) -> REJEITADO (descanso 8h < 11h)
    rejeitado = cena.aplicar_peca_paleta({"tipo_bloco": TipoBloco.TURNO.value, "turno": t_manha.to_dict()}, 0, 1)
    assert not rejeitado
    assert win.tela_montar.escala.obter_atribuicao("p1", d0 + timedelta(days=1)) is None

    # 3. Encaixar 12-21 na Terça -> permitido (15h descanso)
    ok2 = cena.aplicar_peca_paleta({"tipo_bloco": TipoBloco.TURNO.value, "turno": t_tarde.to_dict()}, 0, 1)
    assert ok2

    # 4. Redimensionar bloco em -15 min na saída (12:00-20:45 = 7h45 efetiva -> permitido!)
    bloco_seg = cena._blocos_itens[(0, 0)]
    cena.finalizar_resize_bloco(bloco_seg, "resize_right", -15)
    at_seg = win.tela_montar.escala.obter_atribuicao("p1", d0)
    assert at_seg.duracao_presenca_min == 525  # 8h45 presença

    # 5. Desfazer (Ctrl+Z) restaura duração 540 min; Refazer (Ctrl+Y) volta para 525 min
    assert win.tela_montar.desfazer()
    assert win.tela_montar.escala.obter_atribuicao("p1", d0).duracao_presenca_min == 540
    assert win.tela_montar.refazer()
    assert win.tela_montar.escala.obter_atribuicao("p1", d0).duracao_presenca_min == 525

    # 6. Copiar e colar bloco na Quarta (col=2)
    cena.selecionar_celula(0, 1)
    assert cena.copiar_selecao() == 1
    cena.selecionar_celula(0, 2)
    assert cena.colar_na_selecao() == 1
    assert win.tela_montar.escala.obter_atribuicao("p1", d0 + timedelta(days=2)).rotulo == "12-21"

    # 7. Duplicar semana
    assert win.tela_montar.duplicar_semana_atual()
    assert win.tela_montar.escala.num_semanas == 2

    # 8. Aplicar padrão Rodízio F (7 semanas)
    assert win.tela_montar.aplicar_padrao("rodizio_f_7s")
    assert win.tela_montar.escala.num_semanas == 7
    assert win.tela_montar.validacao.semaforo_geral == Semaforo.VERDE

    win.close()
