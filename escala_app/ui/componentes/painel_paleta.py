"""Painel esquerdo minimalista: busca, chips pastéis arrastáveis (2 colunas) e padrões rápidos."""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import QByteArray, QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from escala_app.dominio.modelos import Escala, TipoBloco, Turno
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.servicos.gerar_rodizio import PADROES_DISPONIVEIS
from escala_app.ui.blocos.cena_grade import MIME_BLOCO_PALETA
from escala_app.ui.temas.escuro import PALETA, cor_pastel_bloco


class PecaArrastavel(QFrame):
    """Chip compacto em tom pastel arrastável para a grade ou clicável para aplicar em lote."""

    clicada = Signal(dict)

    def __init__(
        self,
        titulo: str,
        subtitulo: str,
        cor_hex: str,
        eh_turno: bool,
        payload: dict[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.titulo = titulo
        self.subtitulo = subtitulo
        self.cor_hex = cor_hex
        self.eh_turno = eh_turno
        self.payload = payload
        self._press_pos: QPoint | None = None

        bg, borda, fg = cor_pastel_bloco(cor_hex, eh_turno=eh_turno)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip(
            f"<b>{titulo}</b> — {subtitulo}<br><i>Arraste até a grade ou clique para aplicar nas células selecionadas.</i>"
        )
        self.setStyleSheet(
            f"""
            PecaArrastavel {{
                background-color: {bg.name()};
                border: 1px solid {borda.name()};
                border-radius: 8px;
            }}
            PecaArrastavel:hover {{
                border: 1.5px solid {PALETA['accent']};
            }}
            """
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(1)

        lbl_t = QLabel(titulo)
        lbl_t.setStyleSheet(f"color: {fg.name()}; font-weight: 700; font-size: 12px; border: none; background: transparent;")
        lbl_s = QLabel(subtitulo)
        lbl_s.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10px; border: none; background: transparent;")
        lay.addWidget(lbl_t)
        lay.addWidget(lbl_s)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (event.buttons() & Qt.MouseButton.LeftButton) and self._press_pos is not None:
            if (event.position().toPoint() - self._press_pos).manhattanLength() >= 6:
                self._iniciar_drag()
                self._press_pos = None
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._press_pos is not None:
            self.clicada.emit(self.payload)
            self._press_pos = None
        super().mouseReleaseEvent(event)

    def _iniciar_drag(self) -> None:
        drag = QDrag(self)
        mime = QMimeData()
        raw = json.dumps(self.payload, ensure_ascii=False).encode("utf-8")
        mime.setData(MIME_BLOCO_PALETA, QByteArray(raw))
        drag.setMimeData(mime)

        bg, borda, fg = cor_pastel_bloco(self.cor_hex, eh_turno=self.eh_turno)
        pix = QPixmap(104, 36)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(bg)
        p.setPen(borda)
        p.drawRoundedRect(1, 1, 102, 34, 8, 8)
        p.setPen(fg)
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, self.titulo[:12])
        p.end()
        drag.setPixmap(pix)
        drag.setHotSpot(QPoint(52, 18))
        drag.exec(Qt.DropAction.CopyAction)


class PainelPaleta(QFrame):
    """Painel lateral esquerdo limpo com filtro, blocos em 2 colunas e padrões."""

    peca_clicada = Signal(dict)
    filtro_alterado = Signal(str)
    padrao_solicitado = Signal(str)
    novo_turno_solicitado = Signal()
    editar_intervalo_solicitado = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(215)
        self.setMaximumWidth(245)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        self.txt_filtro = QLineEdit()
        self.txt_filtro.setPlaceholderText("Filtrar equipe...")
        self.txt_filtro.textChanged.connect(self.filtro_alterado.emit)
        root.addWidget(self.txt_filtro)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._lay_pecas = QVBoxLayout(self._container)
        self._lay_pecas.setContentsMargins(0, 0, 2, 0)
        self._lay_pecas.setSpacing(8)
        scroll.setWidget(self._container)
        root.addWidget(scroll, 1)

        # Rodapé compacto de padrões
        box_padrao = QFrame()
        box_padrao.setObjectName("CardInner")
        lay_p = QVBoxLayout(box_padrao)
        lay_p.setContentsMargins(8, 8, 8, 8)
        lay_p.setSpacing(6)

        lbl_pad = QLabel("Padrão rápido")
        lbl_pad.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700;")
        lay_p.addWidget(lbl_pad)

        self.cmb_padrao = QComboBox()
        for cod, nome in PADROES_DISPONIVEIS:
            self.cmb_padrao.addItem(nome.split("—")[0].strip(), cod)
            self.cmb_padrao.setItemData(self.cmb_padrao.count() - 1, nome, Qt.ItemDataRole.ToolTipRole)
        lay_p.addWidget(self.cmb_padrao)

        btn_aplicar = QPushButton("Aplicar padrão")
        btn_aplicar.clicked.connect(lambda: self.padrao_solicitado.emit(self.cmb_padrao.currentData()))
        lay_p.addWidget(btn_aplicar)
        root.addWidget(box_padrao)

    def carregar_paleta(self, escala: Escala, turnos_globais: list[Turno]) -> None:
        while self._lay_pecas.count():
            item = self._lay_pecas.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        turnos_unicos: list[Turno] = []
        vistos: set[str] = set()
        for t in list(escala.turnos) + list(turnos_globais):
            if t.id not in vistos:
                turnos_unicos.append(t)
                vistos.add(t.id)

        # Cabeçalho Turnos
        w_hdr = QWidget()
        hdr_t = QHBoxLayout(w_hdr)
        hdr_t.setContentsMargins(0, 0, 0, 0)
        lbl_t = QLabel("Turnos")
        lbl_t.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700;")
        hdr_t.addWidget(lbl_t)
        hdr_t.addStretch(1)
        btn_add_t = QPushButton("+ Novo")
        btn_add_t.setFixedHeight(22)
        btn_add_t.setStyleSheet("padding: 1px 8px; font-size: 11px;")
        btn_add_t.clicked.connect(self.novo_turno_solicitado.emit)
        hdr_t.addWidget(btn_add_t)
        self._lay_pecas.addWidget(w_hdr)

        # Grid 2 colunas para Turnos
        w_grid_t = QWidget()
        gt = QGridLayout(w_grid_t)
        gt.setContentsMargins(0, 0, 0, 0)
        gt.setSpacing(6)
        for idx, t in enumerate(turnos_unicos):
            sub = f"{formatar_duracao(t.jornada_efetiva_min)} • iv {t.intervalo_min}m"
            peca = PecaArrastavel(
                titulo=t.codigo,
                subtitulo=sub,
                cor_hex=t.cor_hex,
                eh_turno=True,
                payload={"tipo_bloco": TipoBloco.TURNO.value, "turno": t.to_dict()},
            )
            peca.clicada.connect(self.peca_clicada.emit)
            gt.addWidget(peca, idx // 2, idx % 2)
        self._lay_pecas.addWidget(w_grid_t)

        # Descansos em 2 colunas
        lbl_d = QLabel("Descansos")
        lbl_d.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700; margin-top: 4px;")
        self._lay_pecas.addWidget(lbl_d)

        w_grid_d = QWidget()
        gd = QGridLayout(w_grid_d)
        gd.setContentsMargins(0, 0, 0, 0)
        gd.setSpacing(6)
        descansos = [
            ("Folga", "24h", "#64748B", TipoBloco.FOLGA),
            ("Comp.", "Folga", "#475569", TipoBloco.FOLGA_COMPENSATORIA),
            ("Feriado", "FER", "#DC2626", TipoBloco.FERIADO),
            ("Férias", "FÉR", "#0D9488", TipoBloco.FERIAS),
            ("Afast.", "AFA", "#D97706", TipoBloco.AFASTAMENTO),
        ]
        for idx, (tit, sub, cor, tb) in enumerate(descansos):
            peca = PecaArrastavel(tit, sub, cor, False, {"tipo_bloco": tb.value})
            peca.clicada.connect(self.peca_clicada.emit)
            gd.addWidget(peca, idx // 2, idx % 2)
        self._lay_pecas.addWidget(w_grid_d)

        btn_iv = QPushButton("Ajustar intervalo da célula")
        btn_iv.setStyleSheet(
            "background-color: #FFFBEB; color: #92400E; border: 1px solid #FDE68A; padding: 6px 8px; font-size: 11.5px;"
        )
        btn_iv.clicked.connect(self.editar_intervalo_solicitado.emit)
        self._lay_pecas.addWidget(btn_iv)
        self._lay_pecas.addStretch(1)
