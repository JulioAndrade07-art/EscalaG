"""Módulo BIBLIOTECA — Cards visuais dos Modelos A até G com miniaturas, comparador lado a lado e 'ABRIR NO EDITOR'."""

from __future__ import annotations

from datetime import timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from escala_app.config import DIAS_SEMANA
from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.cobertura import ResultadoCobertura, calcular_cobertura_escala
from escala_app.dominio.modelos import Escala, Semaforo, TipoBloco
from escala_app.dominio.pontuacao import PontuacaoEscala, calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import formatar_duracao
from escala_app.dominio.validacao import ResultadoValidacao, validar_escala
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL, cor_pastel_bloco


class MiniGradeWidget(QWidget):
    """Miniatura visual da Semana 1 do modelo (profissionais × 7 dias) pintada com as cores reais dos blocos."""

    def __init__(self, escala: Escala, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.escala = escala
        self.setFixedHeight(86)
        self.setMinimumWidth(210)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        p.fillRect(0, 0, w, h, QColor("#F8FAFC"))

        profs = self.escala.profissionais[:20]
        if not profs:
            return
        mapa = self.escala.mapa_atribuicoes()
        pad = 4
        cw = (w - 2 * pad) / 7.0
        ch = (h - 2 * pad) / len(profs)

        for r, prof in enumerate(profs):
            for c in range(7):
                dia = self.escala.data_inicio + timedelta(days=c)
                at = mapa.get((prof.id, dia))
                if at is None:
                    cor = QColor("#E2E8F0")
                elif at.tipo_bloco == TipoBloco.TURNO:
                    _, cor, _ = cor_pastel_bloco(at.cor_hex, eh_turno=True)
                else:
                    cor = QColor("#E2E8F0")
                x = pad + c * cw + 0.8
                y = pad + r * ch + 0.4
                p.fillRect(int(x), int(y), max(2, int(cw - 1.6)), max(2, int(ch - 0.8)), cor)
        p.end()


class CardModeloBiblioteca(QFrame):
    """Card rico de um modelo A–G com miniatura, KPIs, selo de conformidade e botão ABRIR NO EDITOR."""

    abrir_clicado = Signal(Escala)
    comparar_clicado = Signal(str)

    def __init__(
        self,
        escala: Escala,
        validacao: ResultadoValidacao,
        cobertura: ResultadoCobertura,
        pontuacao: PontuacaoEscala,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.escala = escala
        self.setObjectName("Card")
        self.setMinimumWidth(330)
        self.setFixedHeight(418)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        cor_sem, bg_sem, glyph, desc_sem = SEMAFORO_VISUAL[validacao.semaforo_geral]

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        # Cabeçalho do card
        topo = QHBoxLayout()
        lbl_nome = QLabel(escala.nome)
        lbl_nome.setWordWrap(True)
        lbl_nome.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {PALETA['text_primary']};")
        topo.addWidget(lbl_nome, 1)

        lbl_badge = QLabel(f"{glyph} {pontuacao.selo_conformidade.title()}")
        lbl_badge.setStyleSheet(
            f"background-color: {bg_sem}; color: {cor_sem}; "
            f"border-radius: 6px; padding: 3px 8px; font-size: 10.5px; font-weight: 700;"
        )
        topo.addWidget(lbl_badge, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(topo)

        # Miniatura da grade
        lay.addWidget(MiniGradeWidget(escala))

        # Métricas principais
        jornadas = list(validacao.jornadas.values())
        h_sem_str = formatar_duracao(int(round(jornadas[0].media_semanal_efetiva_min))) if jornadas else "0h00"
        folgas_sem = round(sum(j.total_dias_folga for j in jornadas) / max(1, len(jornadas) * escala.num_semanas), 1) if jornadas else 0
        dom_min = min((j.domingos_trabalhados for j in jornadas), default=0)
        dom_max = max((j.domingos_trabalhados for j in jornadas), default=0)
        dom_tot = jornadas[0].total_domingos_ciclo if jornadas else 0
        dom_str = f"{dom_min}/{dom_tot}" if dom_min == dom_max else f"{dom_min}–{dom_max}/{dom_tot}"

        grid_kpi = QGridLayout()
        grid_kpi.setSpacing(6)
        kpis = [
            ("Ciclo", f"{escala.ciclo_repeticao_semanas} sem."),
            ("Horas/sem", h_sem_str),
            ("Folgas/sem", f"{folgas_sem:.1f}"),
            ("Domingos", dom_str),
            ("Cobertura 2h", f"{cobertura.piso_faixa_2h:.1f}–{cobertura.pico_faixa_2h:.1f} (pior {cobertura.pior_dia_faixa_2h:.1f})"),
            ("Nota Qualidade", f"{pontuacao.nota_final:.1f}/100"),
        ]
        for idx, (k, v) in enumerate(kpis):
            box = QFrame()
            box.setObjectName("CardInner")
            box.setMinimumHeight(42)
            bl = QVBoxLayout(box)
            bl.setContentsMargins(7, 5, 7, 5)
            bl.setSpacing(2)
            lk = QLabel(k)
            lk.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 10px;")
            lv = QLabel(v)
            lv.setStyleSheet(f"color: {PALETA['text_primary']}; font-size: 11.5px; font-weight: 700;")
            bl.addWidget(lk)
            bl.addWidget(lv)
            grid_kpi.addWidget(box, idx // 2, idx % 2)
        lay.addLayout(grid_kpi)

        lbl_desc = QLabel(escala.descricao)
        lbl_desc.setWordWrap(True)
        lbl_desc.setMaximumHeight(56)
        lbl_desc.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px;")
        lay.addWidget(lbl_desc)

        lay.addStretch(1)

        # Botões de ação
        acoes = QHBoxLayout()
        btn_abrir = QPushButton("ABRIR NO EDITOR")
        btn_abrir.setObjectName("PrimaryButton")
        btn_abrir.setToolTip("Cria uma cópia editável no editor sem alterar o modelo original da biblioteca.")
        btn_abrir.clicked.connect(lambda: self.abrir_clicado.emit(self.escala))
        acoes.addWidget(btn_abrir, 1)

        btn_comp = QPushButton("Comparar")
        btn_comp.clicked.connect(lambda: self.comparar_clicado.emit(self.escala.id))
        acoes.addWidget(btn_comp)
        lay.addLayout(acoes)


class TelaBiblioteca(QWidget):
    """Tela BIBLIOTECA com catálogo de modelos A–G e comparador lado a lado."""

    abrir_no_editor_solicitado = Signal(Escala)

    def __init__(
        self,
        repo: RepositorioSQLite,
        regras: ConjuntoRegras,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.regras = regras
        self._cache_modelos: dict[str, tuple[Escala, ResultadoValidacao, ResultadoCobertura, PontuacaoEscala]] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        tit = QLabel("Biblioteca de Modelos (A até G)")
        tit.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {PALETA['text_primary']};")
        hdr.addWidget(tit)
        hdr.addStretch(1)
        lbl_ref = QLabel("20 técnicas (05h–21h) • EC 141/2026")
        lbl_ref.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11.5px;")
        hdr.addWidget(lbl_ref)
        root.addLayout(hdr)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        # Aba 1: Cards dos Modelos
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._cards_widget = QWidget()
        self._cards_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self._grid_cards = QGridLayout(self._cards_widget)
        self._grid_cards.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self._grid_cards.setSpacing(14)
        self._grid_cards.setContentsMargins(8, 8, 8, 8)
        scroll.setWidget(self._cards_widget)
        self.tabs.addTab(scroll, "Catálogo (A–G)")

        # Aba 2: Comparador Lado a Lado
        self._tab_comp = QWidget()
        self._montar_aba_comparador()
        self.tabs.addTab(self._tab_comp, "Comparador lado a lado")

        # Aba 3: Quadro Geral A–G (tabela completa)
        self._tab_quadro = QWidget()
        self._montar_aba_quadro_geral()
        self.tabs.addTab(self._tab_quadro, "Matriz completa")

        self.recarregar()

    def _montar_aba_comparador(self) -> None:
        lay = QVBoxLayout(self._tab_comp)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)

        sel_bar = QHBoxLayout()
        sel_bar.addWidget(QLabel("Modelo 1:"))
        self.cmb_m1 = QComboBox()
        self.cmb_m1.setMinimumWidth(260)
        self.cmb_m1.currentIndexChanged.connect(self._atualizar_comparador)
        sel_bar.addWidget(self.cmb_m1)

        sel_bar.addSpacing(14)
        sel_bar.addWidget(QLabel("Modelo 2:"))
        self.cmb_m2 = QComboBox()
        self.cmb_m2.setMinimumWidth(260)
        self.cmb_m2.currentIndexChanged.connect(self._atualizar_comparador)
        sel_bar.addWidget(self.cmb_m2)

        sel_bar.addStretch(1)
        btn_open1 = QPushButton("Abrir Modelo 1 no Editor")
        btn_open1.clicked.connect(lambda: self._abrir_por_combo(self.cmb_m1))
        btn_open2 = QPushButton("Abrir Modelo 2 no Editor")
        btn_open2.setObjectName("PrimaryButton")
        btn_open2.clicked.connect(lambda: self._abrir_por_combo(self.cmb_m2))
        sel_bar.addWidget(btn_open1)
        sel_bar.addWidget(btn_open2)
        lay.addLayout(sel_bar)

        # Tabela comparativa de indicadores e diferenças
        self.tbl_comp = QTableWidget(0, 4)
        self.tbl_comp.setHorizontalHeaderLabels(["Indicador", "Modelo 1", "Modelo 2", "Diferença / Leitura"])
        self.tbl_comp.horizontalHeader().setStretchLastSection(True)
        self.tbl_comp.setMaximumHeight(290)
        lay.addWidget(self.tbl_comp)

        # Mini-grades lado a lado (Semana 1 completa)
        grades_box = QHBoxLayout()
        self.tbl_grade_m1 = QTableWidget(0, 9)
        self.tbl_grade_m2 = QTableWidget(0, 9)
        for tbl in (self.tbl_grade_m1, self.tbl_grade_m2):
            tbl.setHorizontalHeaderLabels(["Téc", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom", "h/sem"])
            tbl.horizontalHeader().setStretchLastSection(True)
            grades_box.addWidget(tbl, 1)
        lay.addLayout(grades_box, 1)

    def _montar_aba_quadro_geral(self) -> None:
        lay = QVBoxLayout(self._tab_quadro)
        lay.setContentsMargins(10, 10, 10, 10)
        self.tbl_quadro = QTableWidget(0, 10)
        self.tbl_quadro.setHorizontalHeaderLabels([
            "Modelo", "Regime", "Ciclo", "h/sem", "Domingos",
            "Cobertura 2h", "Pior Dia", "Faixas <5", "Nota", "Situação",
        ])
        self.tbl_quadro.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_quadro, 1)

    def atualizar_regras(self, regras: ConjuntoRegras) -> None:
        self.regras = regras
        self.recarregar()

    def recarregar(self) -> None:
        self._cache_modelos.clear()
        modelos = self.repo.listar_escalas(apenas_modelos=True)
        # Ordena A, A42, B, C, D, E, F, G
        modelos.sort(key=lambda m: m.id)

        while self._grid_cards.count():
            it = self._grid_cards.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        self.cmb_m1.blockSignals(True)
        self.cmb_m2.blockSignals(True)
        self.cmb_m1.clear()
        self.cmb_m2.clear()
        self.tbl_quadro.setRowCount(0)

        for idx, esc in enumerate(modelos):
            val = validar_escala(esc, self.regras)
            cob = calcular_cobertura_escala(esc)
            pont = calcular_pontuacao_escala(esc, self.regras, val, cob)
            self._cache_modelos[esc.id] = (esc, val, cob, pont)

            card = CardModeloBiblioteca(esc, val, cob, pont)
            card.abrir_clicado.connect(self._clonar_e_abrir)
            card.comparar_clicado.connect(self._ir_para_comparador)
            self._grid_cards.addWidget(card, idx // 3, idx % 3)

            self.cmb_m1.addItem(esc.nome, esc.id)
            self.cmb_m2.addItem(esc.nome, esc.id)

            # Linha na matriz geral
            r = self.tbl_quadro.rowCount()
            self.tbl_quadro.insertRow(r)
            jornadas = list(val.jornadas.values())
            h_sem = formatar_duracao(int(round(jornadas[0].media_semanal_efetiva_min))) if jornadas else "0h00"
            d_min = min((j.domingos_trabalhados for j in jornadas), default=0)
            d_max = max((j.domingos_trabalhados for j in jornadas), default=0)
            d_tot = jornadas[0].total_domingos_ciclo if jornadas else 0
            vals = [
                esc.nome,
                esc.regime_padrao,
                f"{esc.ciclo_repeticao_semanas} sem.",
                h_sem,
                f"{d_min}/{d_tot}" if d_min == d_max else f"{d_min}–{d_max}/{d_tot}",
                f"{cob.piso_faixa_2h:.1f}–{cob.pico_faixa_2h:.1f}",
                f"{cob.pior_dia_faixa_2h:.1f}",
                str(cob.cenarios_abaixo_n.get(5, 0)),
                f"{pont.nota_final:.1f}",
                pont.selo_conformidade,
            ]
            cor_sem, _, _, _ = SEMAFORO_VISUAL[val.semaforo_geral]
            for c, texto in enumerate(vals):
                it_tbl = QTableWidgetItem(texto)
                if c == 9:
                    it_tbl.setForeground(QColor(cor_sem))
                self.tbl_quadro.setItem(r, c, it_tbl)

        # Seleciona Modelo A vs Modelo G por padrão no comparador
        idx_a = self.cmb_m1.findData("modelo_A")
        idx_g = self.cmb_m2.findData("modelo_G")
        if idx_a >= 0:
            self.cmb_m1.setCurrentIndex(idx_a)
        if idx_g >= 0:
            self.cmb_m2.setCurrentIndex(idx_g)
        elif self.cmb_m2.count() > 1:
            self.cmb_m2.setCurrentIndex(1)

        self.cmb_m1.blockSignals(False)
        self.cmb_m2.blockSignals(False)
        self._atualizar_comparador()

    def _clonar_e_abrir(self, modelo: Escala) -> None:
        copia = modelo.clonar(novo_nome=f"Editável — {modelo.nome}")
        copia.eh_modelo_biblioteca = False
        self.repo.salvar_escala(
            copia,
            tipo_alteracao="copia_biblioteca",
            descricao_versao=f"Cópia editável criada a partir de {modelo.nome}",
        )
        self.abrir_no_editor_solicitado.emit(copia)

    def _abrir_por_combo(self, combo: QComboBox) -> None:
        mid = combo.currentData()
        if mid and mid in self._cache_modelos:
            self._clonar_e_abrir(self._cache_modelos[mid][0])

    def _ir_para_comparador(self, modelo_id: str) -> None:
        idx = self.cmb_m1.findData(modelo_id)
        if idx >= 0:
            self.cmb_m1.setCurrentIndex(idx)
        self.tabs.setCurrentIndex(1)

    def _atualizar_comparador(self) -> None:
        id1 = self.cmb_m1.currentData()
        id2 = self.cmb_m2.currentData()
        if not id1 or not id2 or id1 not in self._cache_modelos or id2 not in self._cache_modelos:
            return

        e1, v1, c1, p1 = self._cache_modelos[id1]
        e2, v2, c2, p2 = self._cache_modelos[id2]

        j1 = list(v1.jornadas.values())
        j2 = list(v2.jornadas.values())
        h_dia1 = formatar_duracao(j1[0].max_jornada_diaria_min) if j1 else "0h00"
        h_dia2 = formatar_duracao(j2[0].max_jornada_diaria_min) if j2 else "0h00"
        h_sem1 = j1[0].media_semanal_efetiva_min if j1 else 0
        h_sem2 = j2[0].media_semanal_efetiva_min if j2 else 0
        tot1 = sum(j.total_horas_efetivas_min for j in j1) / 60.0
        tot2 = sum(j.total_horas_efetivas_min for j in j2) / 60.0

        dom1 = f"{min(j.domingos_trabalhados for j in j1)}–{max(j.domingos_trabalhados for j in j1)}/{j1[0].total_domingos_ciclo}" if j1 else "—"
        dom2 = f"{min(j.domingos_trabalhados for j in j2)}–{max(j.domingos_trabalhados for j in j2)}/{j2[0].total_domingos_ciclo}" if j2 else "—"

        linhas = [
            ("Situação trabalhista", p1.selo_conformidade, p2.selo_conformidade, "Igual" if p1.selo_conformidade == p2.selo_conformidade else f"{p1.selo_conformidade} → {p2.selo_conformidade}"),
            ("Nota de qualidade (0–100)", f"{p1.nota_final:.1f}", f"{p2.nota_final:.1f}", f"{p2.nota_final - p1.nota_final:+.1f} pts"),
            ("Jornada diária efetiva (máx.)", h_dia1, h_dia2, "—" if h_dia1 == h_dia2 else f"{h_dia1} vs {h_dia2}"),
            ("Jornada semanal efetiva (méd.)", formatar_duracao(int(round(h_sem1))), formatar_duracao(int(round(h_sem2))), f"{(h_sem2 - h_sem1) / 60.0:+.2f} h/sem"),
            ("Total de horas do ciclo (equipe)", f"{tot1:.0f} h ({e1.num_semanas}s)", f"{tot2:.0f} h ({e2.num_semanas}s)", f"{tot2 - tot1:+.0f} h"),
            ("Domingos trabalhados no ciclo", dom1, dom2, "Equitativo se mín = máx"),
            ("Cobertura 2h (mín.–máx.)", f"{c1.piso_faixa_2h:.1f}–{c1.pico_faixa_2h:.1f}", f"{c2.piso_faixa_2h:.1f}–{c2.pico_faixa_2h:.1f}", f"Piso: {c2.piso_faixa_2h - c1.piso_faixa_2h:+.1f} | Oscil.: {(c2.pico_faixa_2h - c2.piso_faixa_2h) - (c1.pico_faixa_2h - c1.piso_faixa_2h):+.1f}"),
            ("Pior dia (faixa 2h)", f"{c1.pior_dia_faixa_2h:.1f}", f"{c2.pior_dia_faixa_2h:.1f}", f"{c2.pior_dia_faixa_2h - c1.pior_dia_faixa_2h:+.1f} técnicas"),
            ("Faixas 2h abaixo de 5 técnicas", str(c1.cenarios_abaixo_n.get(5, 0)), str(c2.cenarios_abaixo_n.get(5, 0)), f"{c2.cenarios_abaixo_n.get(5, 0) - c1.cenarios_abaixo_n.get(5, 0):+d} faixas"),
            ("Alertas críticos / condicionais", f"{v1.total_vermelhos} / {v1.total_amarelos}", f"{v2.total_vermelhos} / {v2.total_amarelos}", f"Críticos: {v2.total_vermelhos - v1.total_vermelhos:+d}"),
        ]

        self.tbl_comp.setRowCount(len(linhas))
        for r, (ind, a, b, dif) in enumerate(linhas):
            self.tbl_comp.setItem(r, 0, QTableWidgetItem(ind))
            self.tbl_comp.setItem(r, 1, QTableWidgetItem(a))
            self.tbl_comp.setItem(r, 2, QTableWidgetItem(b))
            self.tbl_comp.setItem(r, 3, QTableWidgetItem(dif))

        self._preencher_grade_semana1(self.tbl_grade_m1, e1, v1)
        self._preencher_grade_semana1(self.tbl_grade_m2, e2, v2)

    def _preencher_grade_semana1(self, tbl: QTableWidget, esc: Escala, val: ResultadoValidacao) -> None:
        tbl.setRowCount(len(esc.profissionais))
        mapa = esc.mapa_atribuicoes()
        for r, p in enumerate(esc.profissionais):
            tbl.setItem(r, 0, QTableWidgetItem(p.codigo))
            for c in range(7):
                d = esc.data_inicio + timedelta(days=c)
                at = mapa.get((p.id, d))
                it = QTableWidgetItem(at.rotulo if at else "—")
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if at and at.tipo_bloco == TipoBloco.TURNO:
                    cor = QColor(at.cor_hex)
                    cor.setAlpha(95)
                    it.setBackground(cor)
                tbl.setItem(r, c + 1, it)
            j = val.jornadas.get(p.id)
            h_s = formatar_duracao(j.semanas[0].horas_efetivas_min) if (j and j.semanas) else "0h00"
            tbl.setItem(r, 8, QTableWidgetItem(h_s))
        tbl.resizeColumnsToContents()
