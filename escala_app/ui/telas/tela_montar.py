"""Módulo MONTAR — Editor Interativo de Escalas em Blocos (3 áreas + régua de cobertura + Undo/Redo)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import Atribuicao, Escala, Semaforo, novo_id
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.validacao import ResultadoValidacao, validar_atribuicao_candidata, validar_escala
from escala_app.servicos.gerar_rodizio import aplicar_padrao_na_escala
from escala_app.servicos.versionamento import restaurar_versao
from escala_app.ui.blocos.cena_grade import CenaGradeEscala, VisualizadorGradeEscala
from escala_app.ui.componentes.dialogos import (
    DialogoConfigurarCiclo,
    DialogoDemanda,
    DialogoEditarBloco,
    DialogoHistoricoVersoes,
    DialogoTurno,
)
from escala_app.ui.componentes.painel_paleta import PainelPaleta
from escala_app.ui.componentes.painel_qualidade import PainelQualidade
from escala_app.ui.componentes.regua_cobertura import ReguaCobertura
from escala_app.ui.temas.escuro import PALETA


class TelaMontar(QWidget):
    """Tela principal do editor visual com Undo/Redo, multi-semanas, validação em tempo real e persistência."""

    escala_salva = Signal(Escala)
    escala_modificada = Signal(Escala)

    def __init__(
        self,
        repo: RepositorioSQLite,
        regras: ConjuntoRegras,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.regras = regras
        self.escala: Escala | None = None
        self.validacao: ResultadoValidacao | None = None

        self._undo_stack: list[dict[str, Any]] = []
        self._redo_stack: list[dict[str, Any]] = []
        self._filtro_texto = ""
        self._ultima_celula: tuple[str, date] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Barra superior limpa e minimalista (apenas ações essenciais + menu 'Mais')
        toolbar = QFrame()
        toolbar.setObjectName("Panel")
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(12, 8, 12, 8)
        tb.setSpacing(8)

        self.lbl_titulo = QLabel("Escala")
        self.lbl_titulo.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {PALETA['text_primary']};")
        tb.addWidget(self.lbl_titulo)

        self.lbl_versao = QLabel("v1")
        self.lbl_versao.setStyleSheet(
            f"background-color: {PALETA['accent_soft']}; color: {PALETA['accent']}; padding: 2px 8px; "
            f"border-radius: 5px; font-size: 11px; font-weight: 700;"
        )
        tb.addWidget(self.lbl_versao)

        tb.addSpacing(8)
        self.cmb_semana = QComboBox()
        self.cmb_semana.setMinimumWidth(185)
        self.cmb_semana.currentIndexChanged.connect(self._on_semana_mudou)
        tb.addWidget(self.cmb_semana)

        self.btn_undo = QPushButton("Desfazer")
        self.btn_undo.setToolTip("Desfazer última alteração (Ctrl+Z)")
        self.btn_undo.clicked.connect(self.desfazer)
        tb.addWidget(self.btn_undo)

        self.btn_redo = QPushButton("Refazer")
        self.btn_redo.setToolTip("Refazer alteração (Ctrl+Y)")
        self.btn_redo.clicked.connect(self.refazer)
        tb.addWidget(self.btn_redo)

        tb.addStretch(1)

        # Menu 'Mais ações' mantém a barra limpa sem esconder nenhuma funcionalidade
        self.btn_mais = QPushButton("Mais ações ▾")
        menu_mais = QMenu(self)
        act_dup = QAction("Duplicar semana atual", menu_mais)
        act_dup.triggered.connect(self.duplicar_semana_atual)
        menu_mais.addAction(act_dup)

        act_limp = QAction("Limpar semana atual", menu_mais)
        act_limp.triggered.connect(self.limpar_semana_atual)
        menu_mais.addAction(act_limp)

        act_ciclo = QAction("Configurar ciclo e datas...", menu_mais)
        act_ciclo.triggered.connect(self.abrir_config_ciclo)
        menu_mais.addAction(act_ciclo)

        act_ver = QAction("Histórico e comparação de versões...", menu_mais)
        act_ver.triggered.connect(self.abrir_historico_versoes)
        menu_mais.addAction(act_ver)

        menu_mais.addSeparator()
        self.act_modo_livre = QAction("Permitir encaixe com alerta (rascunho)", menu_mais)
        self.act_modo_livre.setCheckable(True)
        self.act_modo_livre.toggled.connect(self._on_modo_livre)
        menu_mais.addAction(self.act_modo_livre)

        self.btn_mais.setMenu(menu_mais)
        tb.addWidget(self.btn_mais)

        self.btn_salvar = QPushButton("Salvar versão")
        self.btn_salvar.setObjectName("PrimaryButton")
        self.btn_salvar.setToolTip("Salvar alterações no banco SQLite criando nova versão (Ctrl+S).")
        self.btn_salvar.clicked.connect(lambda: self.salvar_escala("edicao_manual", "Salvamento manual no editor"))
        tb.addWidget(self.btn_salvar)

        root.addWidget(toolbar)

        # Corpo em 3 colunas (Paleta | Grade Central + Régua | Painel Qualidade)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.painel_paleta = PainelPaleta()
        self.painel_paleta.peca_clicada.connect(self._on_peca_paleta_clicada)
        self.painel_paleta.filtro_alterado.connect(self._on_filtro_alterado)
        self.painel_paleta.padrao_solicitado.connect(self.aplicar_padrao)
        self.painel_paleta.novo_turno_solicitado.connect(self._criar_novo_turno)
        self.painel_paleta.editar_intervalo_solicitado.connect(self._editar_celula_atual)
        splitter.addWidget(self.painel_paleta)

        # Centro: Grade + Régua inferior
        centro = QWidget()
        lay_c = QVBoxLayout(centro)
        lay_c.setContentsMargins(0, 0, 0, 0)
        lay_c.setSpacing(8)

        self.cena = CenaGradeEscala()
        self.cena.escala_alterada.connect(self._on_cena_alterada)
        self.cena.celula_selecionada.connect(self._on_celula_selecionada)
        self.cena.feedback_emitido.connect(self._on_feedback)
        self.cena.editar_celula_solicitado.connect(self.abrir_editor_celula)

        self.view = VisualizadorGradeEscala(self.cena)
        lay_c.addWidget(self.view, 1)

        self.regua = ReguaCobertura()
        self.regua.configurar_demanda_solicitado.connect(self.abrir_config_demanda)
        lay_c.addWidget(self.regua)

        splitter.addWidget(centro)

        self.painel_qualidade = PainelQualidade()
        self.painel_qualidade.alerta_clicado.connect(self._ir_para_alerta)
        splitter.addWidget(self.painel_qualidade)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        root.addWidget(splitter, 1)

        self._atualizar_botoes_undo()

    def carregar_escala(self, escala: Escala, limpar_historico: bool = True) -> None:
        self.escala = escala
        self.escala.versao_regras_aplicada = self.regras.versao
        if limpar_historico:
            self._undo_stack.clear()
            self._redo_stack.clear()
            self._push_snapshot()
        self._popular_seletor_semanas()
        self.painel_paleta.carregar_paleta(self.escala, self.repo.listar_turnos())
        self.revalidar_e_redesenhar()

    def atualizar_regras(self, regras: ConjuntoRegras) -> None:
        self.regras = regras
        if self.escala is not None:
            self.escala.versao_regras_aplicada = regras.versao
            self.revalidar_e_redesenhar()

    def _popular_seletor_semanas(self) -> None:
        if self.escala is None:
            return
        idx_atual = self.cmb_semana.currentIndex()
        self.cmb_semana.blockSignals(True)
        self.cmb_semana.clear()
        for s in range(self.escala.num_semanas):
            d0 = self.escala.data_inicio + timedelta(days=s * 7)
            d6 = d0 + timedelta(days=6)
            self.cmb_semana.addItem(
                f"Semana {self.escala.semana_inicial + s} ({d0.strftime('%d/%m')}–{d6.strftime('%d/%m')})",
                s,
            )
        if self.escala.num_semanas > 1:
            self.cmb_semana.addItem(f"Todas as {self.escala.num_semanas} semanas", -1)
        if 0 <= idx_atual < self.cmb_semana.count():
            self.cmb_semana.setCurrentIndex(idx_atual)
        else:
            self.cmb_semana.setCurrentIndex(0)
        self.cmb_semana.blockSignals(False)

    def _semana_visivel_atual(self) -> int:
        data = self.cmb_semana.currentData()
        return int(data) if data is not None else 0

    def revalidar_e_redesenhar(self) -> None:
        if self.escala is None:
            return
        self.lbl_titulo.setText(self.escala.nome)
        self.lbl_versao.setText(f"v{self.escala.versao_atual} • {self.escala.num_semanas}s")

        self.validacao = validar_escala(self.escala, self.regras)
        cob = calcular_cobertura_escala(self.escala)
        pont = calcular_pontuacao_escala(self.escala, self.regras, self.validacao, cob)

        sem_vis = self._semana_visivel_atual()
        self.cena.configurar(self.escala, self.regras, self.validacao, semana_visivel=sem_vis, filtro_texto=self._filtro_texto)
        self.painel_qualidade.atualizar(pont, self.validacao)
        dia_foco = self._ultima_celula[1] if self._ultima_celula else self.escala.data_inicio
        self.regua.atualizar(self.escala, semana_visivel=sem_vis, dia_selecionado=dia_foco)

        if self._ultima_celula:
            self.painel_qualidade.atualizar_detalhe_celula(self.escala, self.validacao, self._ultima_celula[0], self._ultima_celula[1])
        self._atualizar_botoes_undo()

    # --- Undo / Redo ---
    def _push_snapshot(self) -> None:
        if self.escala is None:
            return
        self._undo_stack.append(self.escala.to_dict())
        if len(self._undo_stack) > 50:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._atualizar_botoes_undo()

    def _atualizar_botoes_undo(self) -> None:
        self.btn_undo.setEnabled(len(self._undo_stack) > 1)
        self.btn_redo.setEnabled(len(self._redo_stack) > 0)

    def desfazer(self) -> bool:
        if len(self._undo_stack) <= 1:
            return False
        atual = self._undo_stack.pop()
        self._redo_stack.append(atual)
        self.escala = Escala.from_dict(self._undo_stack[-1])
        self._popular_seletor_semanas()
        self.revalidar_e_redesenhar()
        self.painel_qualidade.mostrar_feedback("Alteração desfeita.", Semaforo.VERDE.value)
        self.escala_modificada.emit(self.escala)
        return True

    def refazer(self) -> bool:
        if not self._redo_stack:
            return False
        proximo = self._redo_stack.pop()
        self._undo_stack.append(proximo)
        self.escala = Escala.from_dict(proximo)
        self._popular_seletor_semanas()
        self.revalidar_e_redesenhar()
        self.painel_qualidade.mostrar_feedback("Alteração refeita.", Semaforo.VERDE.value)
        self.escala_modificada.emit(self.escala)
        return True

    # --- Ações do editor ---
    def _on_cena_alterada(self, descricao: str) -> None:
        self._push_snapshot()
        self.revalidar_e_redesenhar()
        if self.escala is not None:
            self.escala_modificada.emit(self.escala)

    def _on_celula_selecionada(self, prof_id: str, dia: date) -> None:
        self._ultima_celula = (prof_id, dia)
        if self.escala is not None and self.validacao is not None:
            self.painel_qualidade.atualizar_detalhe_celula(self.escala, self.validacao, prof_id, dia)
            self.regua.atualizar(self.escala, semana_visivel=self._semana_visivel_atual(), dia_selecionado=dia)

    def _on_feedback(self, msg: str, sem: str, alt: str) -> None:
        self.painel_qualidade.mostrar_feedback(msg, sem, alt)

    def _on_semana_mudou(self) -> None:
        self.revalidar_e_redesenhar()

    def _on_filtro_alterado(self, texto: str) -> None:
        self._filtro_texto = texto
        self.revalidar_e_redesenhar()

    def _on_modo_livre(self, checked: bool) -> None:
        self.cena.permitir_forcar_irregular = checked

    def _on_peca_paleta_clicada(self, payload: dict[str, Any]) -> None:
        if not self.cena.celulas_selecionadas:
            self.painel_qualidade.mostrar_feedback(
                "Selecione uma ou mais células na grade ou arraste a peça diretamente até a célula.",
                Semaforo.AMARELO.value,
            )
            return
        self.cena.aplicar_peca_em_selecionadas(payload)

    def _ir_para_alerta(self, prof_id: str, dia: date) -> None:
        if self.escala is None:
            return
        sem_idx = (dia - self.escala.data_inicio).days // 7
        if 0 <= sem_idx < self.escala.num_semanas and self._semana_visivel_atual() != -1:
            self.cmb_semana.setCurrentIndex(sem_idx)
        self.cena.destacar_celula(prof_id, dia)

    def _editar_celula_atual(self) -> None:
        if self._ultima_celula is None:
            self.painel_qualidade.mostrar_feedback("Clique em uma célula da grade antes de editar o intervalo.", Semaforo.AMARELO.value)
            return
        self.abrir_editor_celula(self._ultima_celula[0], self._ultima_celula[1])

    def abrir_editor_celula(self, prof_id: str, dia: date) -> None:
        if self.escala is None:
            return
        prof = next((p for p in self.escala.profissionais if p.id == prof_id), None)
        if prof is None:
            return
        atual = self.escala.obter_atribuicao(prof_id, dia)
        dlg = DialogoEditarBloco(prof, dia, atual, self)
        if dlg.exec() == DialogoEditarBloco.DialogCode.Accepted:
            nova = dlg.construir_atribuicao()
            # Se estava bloqueada, respeita o novo estado de bloqueio definido no diálogo
            if atual is not None and atual.bloqueada and not nova.bloqueada:
                atual.bloqueada = False
            check = validar_atribuicao_candidata(self.escala, nova, self.regras)
            if not check.permitido and not self.cena.permitir_forcar_irregular:
                self.painel_qualidade.mostrar_feedback(check.motivo, check.semaforo.value, check.alternativa)
                QMessageBox.warning(self, "Encaixe não permitido", f"{check.motivo}\n\nSugestão: {check.alternativa}")
                return
            self.escala.definir_atribuicao(nova)
            self._push_snapshot()
            self.revalidar_e_redesenhar()
            self.painel_qualidade.mostrar_feedback(check.motivo, check.semaforo.value, check.alternativa)
            self.escala_modificada.emit(self.escala)

    def duplicar_semana_atual(self) -> bool:
        """Duplica os blocos da semana visível para a semana seguinte (adicionando semana se necessário)."""
        if self.escala is None:
            return False
        s_orig = max(0, self._semana_visivel_atual())
        s_dest = s_orig + 1
        if s_dest >= self.escala.num_semanas:
            self.escala.num_semanas = s_dest + 1
            self.escala.ciclo_repeticao_semanas = max(self.escala.ciclo_repeticao_semanas, self.escala.num_semanas)

        d0_orig = self.escala.data_inicio + timedelta(days=s_orig * 7)
        d0_dest = self.escala.data_inicio + timedelta(days=s_dest * 7)
        copiados = 0
        for p in self.escala.profissionais:
            for wd in range(7):
                at = self.escala.obter_atribuicao(p.id, d0_orig + timedelta(days=wd))
                if at is not None:
                    novo = Atribuicao.from_dict(at.to_dict())
                    novo.id = novo_id("atr_")
                    novo.data = d0_dest + timedelta(days=wd)
                    novo.bloqueada = False
                    self.escala.definir_atribuicao(novo)
                    copiados += 1

        self._push_snapshot()
        self._popular_seletor_semanas()
        self.cmb_semana.setCurrentIndex(s_dest)
        self.revalidar_e_redesenhar()
        self.painel_qualidade.mostrar_feedback(
            f"Semana {s_orig + 1} duplicada para Semana {s_dest + 1} ({copiados} blocos).",
            Semaforo.VERDE.value,
        )
        self.escala_modificada.emit(self.escala)
        return True

    def limpar_semana_atual(self) -> int:
        if self.escala is None:
            return 0
        s_idx = max(0, self._semana_visivel_atual())
        d0 = self.escala.data_inicio + timedelta(days=s_idx * 7)
        d6 = d0 + timedelta(days=6)
        antes = len(self.escala.atribuicoes)
        self.escala.atribuicoes = [
            a for a in self.escala.atribuicoes
            if not (d0 <= a.data <= d6 and not a.bloqueada)
        ]
        removidos = antes - len(self.escala.atribuicoes)
        if removidos > 0:
            self._push_snapshot()
            self.revalidar_e_redesenhar()
            self.painel_qualidade.mostrar_feedback(f"Semana {s_idx + 1} limpa ({removidos} blocos removidos).", Semaforo.AMARELO.value)
            self.escala_modificada.emit(self.escala)
        return removidos

    def aplicar_padrao(self, padrao_codigo: str) -> bool:
        if self.escala is None:
            return False
        res = aplicar_padrao_na_escala(self.escala, padrao_codigo, self.regras)
        if res.escala is None:
            msg = "\n".join(res.restricoes_obrigatorias_impeditivas) or res.mensagem
            self.painel_qualidade.mostrar_feedback(res.mensagem, Semaforo.VERMELHO.value)
            QMessageBox.warning(self, "Padrão inviável", msg)
            return False
        self.escala = res.escala
        self._push_snapshot()
        self._popular_seletor_semanas()
        self.painel_paleta.carregar_paleta(self.escala, self.repo.listar_turnos())
        self.revalidar_e_redesenhar()
        self.painel_qualidade.mostrar_feedback(res.mensagem, res.semaforo.value)
        self.escala_modificada.emit(self.escala)
        return True

    def abrir_config_ciclo(self) -> None:
        if self.escala is None:
            return
        dlg = DialogoConfigurarCiclo(self.escala, self)
        if dlg.exec() == DialogoConfigurarCiclo.DialogCode.Accepted:
            dlg.aplicar_em(self.escala)
            self._push_snapshot()
            self._popular_seletor_semanas()
            self.revalidar_e_redesenhar()
            self.escala_modificada.emit(self.escala)

    def abrir_config_demanda(self) -> None:
        if self.escala is None:
            return
        dlg = DialogoDemanda(self.escala.demanda, self)
        if dlg.exec() == DialogoDemanda.DialogCode.Accepted:
            self.escala.demanda = dlg.obter_demanda()
            self._push_snapshot()
            self.revalidar_e_redesenhar()
            self.escala_modificada.emit(self.escala)

    def _criar_novo_turno(self) -> None:
        dlg = DialogoTurno(None, self)
        if dlg.exec() == DialogoTurno.DialogCode.Accepted:
            turno = dlg.obter_turno()
            self.repo.salvar_turno(turno)
            if self.escala is not None:
                self.escala.turnos.append(turno)
                self.painel_paleta.carregar_paleta(self.escala, self.repo.listar_turnos())
            self.painel_qualidade.mostrar_feedback(f"Turno '{turno.codigo}' adicionado à paleta.", Semaforo.VERDE.value)

    def salvar_escala(self, tipo_alteracao: str = "edicao_manual", descricao: str = "") -> int:
        if self.escala is None:
            return 0
        self.escala.eh_modelo_biblioteca = False
        self.escala.versao_regras_aplicada = self.regras.versao
        v = self.repo.salvar_escala(self.escala, tipo_alteracao=tipo_alteracao, descricao_versao=descricao)
        self.lbl_versao.setText(f"v{v} • {self.escala.num_semanas}s")
        self.painel_qualidade.mostrar_feedback(f"Escala salva com sucesso (Versão v{v}).", Semaforo.VERDE.value)
        self.escala_salva.emit(self.escala)
        return v

    def abrir_historico_versoes(self) -> None:
        if self.escala is None:
            return
        dlg = DialogoHistoricoVersoes(self.repo, self.escala, self)
        if dlg.exec() == DialogoHistoricoVersoes.DialogCode.Accepted and dlg.versao_restaurada is not None:
            restaurada = restaurar_versao(self.repo, self.escala.id, dlg.versao_restaurada)
            self.carregar_escala(restaurada, limpar_historico=True)
            self.painel_qualidade.mostrar_feedback(
                f"Versão v{dlg.versao_restaurada} restaurada como v{restaurada.versao_atual}.",
                Semaforo.VERDE.value,
            )
            self.escala_salva.emit(restaurada)
