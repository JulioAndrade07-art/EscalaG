"""Painel esquerdo do Editor: filtro de profissionais, paleta de blocos arrastáveis e padrões predefinidos."""

from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import QByteArray, QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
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
from escala_app.ui.temas.escuro import PALETA


class PecaArrastavel(QFrame):
    """Peça visual de bloco que pode ser arrastada para a grade ou clicada para aplicar na seleção."""

    clicada = Signal(dict)

    def __init__(
        self,
        titulo: str,
        subtitulo: str,
        cor_hex: str,
        icone: str,
        payload: dict[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.titulo = titulo
        self.subtitulo = subtitulo
        self.cor_hex = cor_hex
        self.icone = icone
        self.payload = payload
        self._press_pos: QPoint | None = None

        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip(
            f"<b>{titulo}</b><br>{subtitulo}<br><i>Arraste até uma célula da grade ou clique para aplicar nas células selecionadas.</i>"
        )
        self.setStyleSheet(
            f"""
            PecaArrastavel {{
                background-color: {PALETA['bg_card']};
                border: 1px solid {PALETA['border']};
                border-left: 5px solid {cor_hex};
                border-radius: 7px;
            }}
            PecaArrastavel:hover {{
                background-color: {PALETA['bg_card_hover']};
                border-color: {PALETA['accent']};
                border-left: 5px solid {cor_hex};
            }}
            """
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)

        lbl_ico = QLabel(icone)
        lbl_ico.setFixedWidth(20)
        lbl_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_ico.setStyleSheet(f"color: {cor_hex}; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(lbl_ico)

        txt_box = QVBoxLayout()
        txt_box.setSpacing(1)
        txt_box.setContentsMargins(0, 0, 0, 0)
        lbl_t = QLabel(titulo)
        lbl_t.setStyleSheet("font-weight: 700; font-size: 12px; border: none; background: transparent;")
        lbl_s = QLabel(subtitulo)
        lbl_s.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; border: none; background: transparent;")
        txt_box.addWidget(lbl_t)
        txt_box.addWidget(lbl_s)
        lay.addLayout(txt_box, 1)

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

        # Miniatura limpa do bloco durante o arraste
        pix = QPixmap(116, 40)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cor = QColor(self.cor_hex)
        p.setBrush(cor)
        p.setPen(QColor("#FFFFFF"))
        p.drawRoundedRect(1, 1, 114, 38, 7, 7)
        p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, f"{self.icone} {self.titulo[:12]}")
        p.end()
        drag.setPixmap(pix)
        drag.setHotSpot(QPoint(58, 20))
        drag.exec(Qt.DropAction.CopyAction)


class PainelPaleta(QFrame):
    """Painel lateral esquerdo com peças arrastáveis (turnos, descansos, intervalo), busca e padrões."""

    peca_clicada = Signal(dict)
    filtro_alterado = Signal(str)
    padrao_solicitado = Signal(str)
    novo_turno_solicitado = Signal()
    editar_intervalo_solicitado = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(235)
        self.setMaximumWidth(275)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)

        # Busca de profissionais
        lbl_busca = QLabel("PROFISSIONAIS")
        lbl_busca.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700; letter-spacing: 0.6px;")
        root.addWidget(lbl_busca)

        self.txt_filtro = QLineEdit()
        self.txt_filtro.setPlaceholderText("Filtrar código, nome ou regime...")
        self.txt_filtro.textChanged.connect(self.filtro_alterado.emit)
        root.addWidget(self.txt_filtro)

        # Área rolável com as peças
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._container = QWidget()
        self._lay_pecas = QVBoxLayout(self._container)
        self._lay_pecas.setContentsMargins(0, 0, 4, 0)
        self._lay_pecas.setSpacing(6)
        scroll.setWidget(self._container)
        root.addWidget(scroll, 1)

        # Rodapé: Padrões predefinidos
        box_padrao = QFrame()
        box_padrao.setObjectName("CardInner")
        lay_p = QVBoxLayout(box_padrao)
        lay_p.setContentsMargins(8, 8, 8, 8)
        lay_p.setSpacing(6)

        lbl_pad = QLabel("PADRÕES DE MONTAGEM")
        lbl_pad.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700;")
        lay_p.addWidget(lbl_pad)

        self.cmb_padrao = QComboBox()
        for cod, nome in PADROES_DISPONIVEIS:
            self.cmb_padrao.addItem(nome, cod)
        lay_p.addWidget(self.cmb_padrao)

        btn_aplicar = QPushButton("Aplicar Padrão")
        btn_aplicar.setObjectName("PrimaryButton")
        btn_aplicar.setToolTip("Aplica o modelo de montagem à grade (a validação jurídica continua executando sobre o resultado).")
        btn_aplicar.clicked.connect(lambda: self.padrao_solicitado.emit(self.cmb_padrao.currentData()))
        lay_p.addWidget(btn_aplicar)

        lbl_nota = QLabel("Modelos operacionais; a conformidade é avaliada pelas regras.")
        lbl_nota.setWordWrap(True)
        lbl_nota.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 10px;")
        lay_p.addWidget(lbl_nota)

        root.addWidget(box_padrao)

    def carregar_paleta(self, escala: Escala, turnos_globais: list[Turno]) -> None:
        """Reconstrói a paleta de blocos a partir dos turnos da escala e dos turnos configurados no banco."""
        while self._lay_pecas.count():
            item = self._lay_pecas.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        # Combina turnos da escala + turnos globais sem duplicar por id
        turnos_unicos: list[Turno] = []
        vistos: set[str] = set()
        for t in list(escala.turnos) + list(turnos_globais):
            if t.id not in vistos:
                turnos_unicos.append(t)
                vistos.add(t.id)

        # Seção Turnos
        hdr_t = QHBoxLayout()
        lbl_t = QLabel("TURNOS (ARRASTE OU CLIQUE)")
        lbl_t.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700;")
        hdr_t.addWidget(lbl_t)
        btn_add_t = QPushButton("+ Novo")
        btn_add_t.setFixedHeight(22)
        btn_add_t.setStyleSheet("padding: 1px 7px; font-size: 10.5px;")
        btn_add_t.clicked.connect(self.novo_turno_solicitado.emit)
        hdr_t.addWidget(btn_add_t)
        w_hdr = QWidget()
        w_hdr.setLayout(hdr_t)
        self._lay_pecas.addWidget(w_hdr)

        for t in turnos_unicos:
            ini = min_relogio_para_hm(t.hora_inicio_min)
            fim = min_relogio_para_hm(t.hora_fim_min)
            sub = f"{ini}–{fim} • {formatar_duracao(t.jornada_efetiva_min)} efet. (iv {t.intervalo_min}m)"
            ico = "☀" if t.hora_inicio_min < 11 * 60 else "◐"
            peca = PecaArrastavel(
                titulo=f"{t.codigo} — {t.nome[:15]}",
                subtitulo=sub,
                cor_hex=t.cor_hex,
                icone=ico,
                payload={"tipo_bloco": TipoBloco.TURNO.value, "turno": t.to_dict()},
            )
            peca.clicada.connect(self.peca_clicada.emit)
            self._lay_pecas.addWidget(peca)

        # Seção Descansos
        lbl_d = QLabel("DESCANSOS E AUSÊNCIAS")
        lbl_d.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700; margin-top: 6px;")
        self._lay_pecas.addWidget(lbl_d)

        descansos = [
            ("Folga (F)", "Repouso semanal 24h", "#4B5563", "◇", TipoBloco.FOLGA),
            ("Folga Comp. (FC)", "Folga compensatória", "#64748B", "◈", TipoBloco.FOLGA_COMPENSATORIA),
            ("Feriado (FER)", "Feriado / compensação", "#B91C1C", "★", TipoBloco.FERIADO),
            ("Férias (FÉR)", "Período de férias", "#0F766E", "✈", TipoBloco.FERIAS),
            ("Afastamento (AFA)", "Falta / atestado / licença", "#B45309", "✚", TipoBloco.AFASTAMENTO),
        ]
        for tit, sub, cor, ico, tb in descansos:
            peca = PecaArrastavel(tit, sub, cor, ico, {"tipo_bloco": tb.value})
            peca.clicada.connect(self.peca_clicada.emit)
            self._lay_pecas.addWidget(peca)

        # Seção Intervalos
        lbl_i = QLabel("INTERVALOS")
        lbl_i.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700; margin-top: 6px;")
        self._lay_pecas.addWidget(lbl_i)

        btn_iv = QPushButton("⏱ Ajustar Intervalo da Célula")
        btn_iv.setStyleSheet(
            f"background-color: #2B2613; color: #FDE047; border: 1px solid #CA8A04; padding: 7px 10px; text-align: left;"
        )
        btn_iv.setToolTip("Abre o editor de intervalo intrajornada da célula selecionada na grade.")
        btn_iv.clicked.connect(self.editar_intervalo_solicitado.emit)
        self._lay_pecas.addWidget(btn_iv)

        self._lay_pecas.addStretch(1)
