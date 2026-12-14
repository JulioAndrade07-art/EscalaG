"""Janela principal do EscalaBlocos com menu lateral escuro, atalhos globais e sincronização entre telas."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from escala_app.config import APP_NAME, APP_SHORT_NAME, APP_VERSION
from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.modelos import Escala, novo_id
from escala_app.dominio.regras import ConjuntoRegras, carregar_conjunto_regras
from escala_app.servicos.importar import inicializar_banco_com_modelos
from escala_app.ui.telas.tela_biblioteca import TelaBiblioteca
from escala_app.ui.telas.tela_configuracoes import TelaConfiguracoes
from escala_app.ui.telas.tela_fluxo import TelaFluxoRelatorios
from escala_app.ui.telas.tela_montar import TelaMontar
from escala_app.ui.temas.escuro import PALETA


class JanelaPrincipal(QMainWindow):
    """Janela desktop principal com navegação entre MONTAR, BIBLIOTECA, FLUXO E RELATÓRIOS e CONFIGURAÇÕES."""

    def __init__(
        self,
        repo: RepositorioSQLite | None = None,
        regras: ConjuntoRegras | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1440, 880)
        self.setMinimumSize(1120, 700)

        self.repo = repo or RepositorioSQLite()
        self.regras = regras or carregar_conjunto_regras()
        inicializar_banco_com_modelos(self.repo)

        # Layout raiz: Sidebar esquerda + Conteúdo principal
        central = QWidget()
        self.setCentralWidget(central)
        lay_root = QHBoxLayout(central)
        lay_root.setContentsMargins(0, 0, 0, 0)
        lay_root.setSpacing(0)

        # --- Sidebar ---
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(218)
        lay_sb = QVBoxLayout(sidebar)
        lay_sb.setContentsMargins(12, 16, 12, 14)
        lay_sb.setSpacing(8)

        lbl_brand = QLabel(f"🧩 {APP_SHORT_NAME}")
        lbl_brand.setStyleSheet("font-size: 18px; font-weight: 800; color: #FFFFFF;")
        lay_sb.addWidget(lbl_brand)

        lbl_sub = QLabel("Escalas em Blocos • Offline")
        lbl_sub.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 11px; margin-bottom: 10px;")
        lay_sb.addWidget(lbl_sub)

        # Seletor de escala ativa de trabalho
        lbl_esc = QLabel("ESCALA EM EDIÇÃO")
        lbl_esc.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10px; font-weight: 700;")
        lay_sb.addWidget(lbl_esc)

        self.cmb_escala_ativa = QComboBox()
        self.cmb_escala_ativa.currentIndexChanged.connect(self._on_trocar_escala_ativa)
        lay_sb.addWidget(self.cmb_escala_ativa)

        btn_nova_esc = QPushButton("+ Nova Escala em Branco")
        btn_nova_esc.clicked.connect(self._criar_nova_escala)
        lay_sb.addWidget(btn_nova_esc)

        lay_sb.addSpacing(12)
        lbl_nav = QLabel("NAVEGAÇÃO")
        lbl_nav.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10px; font-weight: 700;")
        lay_sb.addWidget(lbl_nav)

        self._nav_buttons: list[QPushButton] = []
        nav_itens = [
            ("🧩  MONTAR", 0),
            ("📚  BIBLIOTECA (A–G)", 1),
            ("📊  FLUXO E RELATÓRIOS", 2),
            ("⚙  CONFIGURAÇÕES", 3),
        ]
        for texto, idx in nav_itens:
            btn = QPushButton(texto)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self.ir_para_tela(i))
            lay_sb.addWidget(btn)
            self._nav_buttons.append(btn)

        lay_sb.addStretch(1)

        # Indicador de regras e modo offline
        card_rod = QFrame()
        card_rod.setObjectName("CardInner")
        rl = QVBoxLayout(card_rod)
        rl.setContentsMargins(9, 8, 9, 8)
        rl.setSpacing(2)
        self.lbl_regras_sb = QLabel(f"Regras JSON: v{self.regras.versao}")
        self.lbl_regras_sb.setStyleSheet("font-size: 11px; font-weight: 700; color: #C4B5FD;")
        lbl_off = QLabel("● 100% Offline • SQLite Local")
        lbl_off.setStyleSheet(f"font-size: 10.5px; color: {PALETA['verde']};")
        rl.addWidget(self.lbl_regras_sb)
        rl.addWidget(lbl_off)
        lay_sb.addWidget(card_rod)

        lay_root.addWidget(sidebar)

        # --- Stack de telas ---
        self.stack = QStackedWidget()
        self.tela_montar = TelaMontar(self.repo, self.regras)
        self.tela_biblioteca = TelaBiblioteca(self.repo, self.regras)
        self.tela_fluxo = TelaFluxoRelatorios(self.repo, self.regras)
        self.tela_config = TelaConfiguracoes(self.repo, self.regras)

        self.stack.addWidget(self.tela_montar)
        self.stack.addWidget(self.tela_biblioteca)
        self.stack.addWidget(self.tela_fluxo)
        self.stack.addWidget(self.tela_config)
        lay_root.addWidget(self.stack, 1)

        # Conexões entre telas
        self.tela_montar.escala_salva.connect(self._on_escala_salva)
        self.tela_montar.escala_modificada.connect(self._on_escala_modificada)
        self.tela_biblioteca.abrir_no_editor_solicitado.connect(self._abrir_escala_no_editor)
        self.tela_fluxo.aplicar_escala_no_editor.connect(self._abrir_escala_no_editor)
        self.tela_config.regras_atualizadas.connect(self._on_regras_atualizadas)
        self.tela_config.cadastros_atualizados.connect(self._on_cadastros_atualizados)

        self._configurar_atalhos()
        self._recarregar_combo_escalas()
        self.ir_para_tela(0)
        self._atualizar_status_bar()

    def _configurar_atalhos(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, activated=lambda: self.tela_montar.salvar_escala("atalho_ctrl_s", "Salvamento rápido (Ctrl+S)"))
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self.tela_montar.desfazer)
        QShortcut(QKeySequence("Ctrl+Y"), self, activated=self.tela_montar.refazer)
        QShortcut(QKeySequence("Ctrl+C"), self, activated=self.tela_montar.cena.copiar_selecao)
        QShortcut(QKeySequence("Ctrl+V"), self, activated=self.tela_montar.cena.colar_na_selecao)
        QShortcut(QKeySequence("Delete"), self, activated=self.tela_montar.cena.limpar_selecao)

    def ir_para_tela(self, indice: int) -> None:
        self.stack.setCurrentIndex(indice)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == indice)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if indice == 1:
            self.tela_biblioteca.recarregar()
        elif indice == 2 and self.tela_montar.escala is not None:
            self.tela_fluxo.carregar_escala(self.tela_montar.escala)
        elif indice == 3:
            self.tela_config.recarregar_tudo()

    def _recarregar_combo_escalas(self, selecionar_id: str | None = None) -> None:
        escalas = self.repo.listar_escalas(apenas_modelos=False)
        self.cmb_escala_ativa.blockSignals(True)
        self.cmb_escala_ativa.clear()
        for e in escalas:
            self.cmb_escala_ativa.addItem(f"{e.nome} (v{e.versao_atual})", e.id)
        if selecionar_id:
            idx = self.cmb_escala_ativa.findData(selecionar_id)
            if idx >= 0:
                self.cmb_escala_ativa.setCurrentIndex(idx)
        self.cmb_escala_ativa.blockSignals(False)

        if escalas:
            eid = self.cmb_escala_ativa.currentData()
            esc = self.repo.carregar_escala(eid) if eid else escalas[0]
            if esc is not None:
                self.tela_montar.carregar_escala(esc)
                self.tela_fluxo.carregar_escala(esc)

    def _on_trocar_escala_ativa(self) -> None:
        eid = self.cmb_escala_ativa.currentData()
        if not eid:
            return
        esc = self.repo.carregar_escala(eid)
        if esc is not None:
            self.tela_montar.carregar_escala(esc)
            self.tela_fluxo.carregar_escala(esc)
            self._atualizar_status_bar()

    def _criar_nova_escala(self) -> None:
        profs = self.repo.listar_profissionais(somente_ativos=True)
        turnos = self.repo.listar_turnos()
        nova = Escala(
            id=novo_id("esc_"),
            nome=f"Nova Escala ({date.today().strftime('%d/%m/%Y')})",
            data_inicio=date(2026, 12, 21),
            num_semanas=4,
            semana_inicial=1,
            ciclo_repeticao_semanas=4,
            regime_padrao="5x2",
            profissionais=profs,
            turnos=turnos,
            versao_regras_aplicada=self.regras.versao,
        )
        self.repo.salvar_escala(nova, tipo_alteracao="criacao", descricao_versao="Nova escala em branco")
        self._recarregar_combo_escalas(selecionar_id=nova.id)
        self.ir_para_tela(0)

    def _abrir_escala_no_editor(self, escala: Escala) -> None:
        self._recarregar_combo_escalas(selecionar_id=escala.id)
        self.tela_montar.carregar_escala(escala)
        self.tela_fluxo.carregar_escala(escala)
        self.ir_para_tela(0)
        self._atualizar_status_bar()

    def _on_escala_salva(self, escala: Escala) -> None:
        self._recarregar_combo_escalas(selecionar_id=escala.id)
        self.tela_fluxo.carregar_escala(escala)
        self._atualizar_status_bar()

    def _on_escala_modificada(self, escala: Escala) -> None:
        self._atualizar_status_bar()

    def _on_regras_atualizadas(self, novas_regras: ConjuntoRegras) -> None:
        self.regras = novas_regras
        self.lbl_regras_sb.setText(f"Regras JSON: v{self.regras.versao}")
        self.tela_montar.atualizar_regras(novas_regras)
        self.tela_biblioteca.atualizar_regras(novas_regras)
        self.tela_fluxo.atualizar_regras(novas_regras)
        self._atualizar_status_bar()

    def _on_cadastros_atualizados(self) -> None:
        if self.tela_montar.escala is not None:
            self.tela_montar.painel_paleta.carregar_paleta(self.tela_montar.escala, self.repo.listar_turnos())
            self.tela_fluxo.carregar_escala(self.tela_montar.escala)

    def _atualizar_status_bar(self) -> None:
        esc = self.tela_montar.escala
        if esc is not None:
            self.statusBar().showMessage(
                f"Escala: {esc.nome} (v{esc.versao_atual}) | Regras: v{self.regras.versao} | "
                f"Atalhos: Ctrl+S Salvar • Ctrl+Z Desfazer • Ctrl+C/V Copiar/Colar • Del Limpar | Banco: {self.repo.db_path}"
            )
        else:
            self.statusBar().showMessage(f"EscalaBlocos v{APP_VERSION} • Offline • {self.repo.db_path}")
