"""Peça visual de bloco (turno/folga/intervalo) com encaixe magnético, redimensionamento 15-min e animação de rejeição."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsObject, QStyleOptionGraphicsItem, QWidget

from escala_app.config import SNAP_MINUTES
from escala_app.dominio.modelos import Atribuicao, Semaforo, TipoBloco
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL


class BlocoItem(QGraphicsObject):
    """Peça de encaixe na grade da escala, com suporte a drag-drop, resize 15-min e feedback visual."""

    EDGE_MARGIN = 9.0

    def __init__(
        self,
        atribuicao: Atribuicao,
        row_idx: int,
        col_idx: int,
        rect: QRectF,
        semaforo: Semaforo,
        tooltip_texto: str = "",
        selecionado: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.atribuicao = atribuicao
        self.row_idx = row_idx
        self.col_idx = col_idx
        self._rect = QRectF(rect)
        self.semaforo = semaforo
        self.selecionado = selecionado
        self._hovered = False
        self._drag_mode: str | None = None  # "move", "resize_left", "resize_right"
        self._press_scene_pos = QPointF()
        self._orig_pos = QPointF()
        self._orig_inicio_min = atribuicao.hora_inicio_min or 0
        self._orig_duracao_min = atribuicao.duracao_presenca_min
        self._preview_delta_min = 0
        self._shake_anim: QPropertyAnimation | None = None

        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)
        self.setFlag(QGraphicsObject.GraphicsItemFlag.ItemIsSelectable, False)
        self.setZValue(5)
        self.setToolTip(tooltip_texto or self._gerar_tooltip())

    def _gerar_tooltip(self) -> str:
        a = self.atribuicao
        cor_sem, _, simbolo, desc_sem = SEMAFORO_VISUAL[self.semaforo]
        linhas = [f"<b>{a.rotulo or a.tipo_bloco.value.upper()}</b> — {a.data.strftime('%d/%m/%Y')}"]
        if a.tipo_bloco == TipoBloco.TURNO and a.hora_inicio_min is not None:
            fim = (a.hora_inicio_min + a.duracao_presenca_min) % 1440
            linhas.append(f"Horário: {min_relogio_para_hm(a.hora_inicio_min)}–{min_relogio_para_hm(fim)}")
            linhas.append(
                f"Presença: {formatar_duracao(a.duracao_presenca_min)} | "
                f"Efetiva: {formatar_duracao(a.jornada_efetiva_min)}"
            )
            if a.intervalos:
                iv = a.intervalos[0]
                iv_ini = (a.hora_inicio_min + iv.inicio_offset_min) % 1440
                iv_fim = (iv_ini + iv.duracao_min) % 1440
                linhas.append(
                    f"Intervalo: {min_relogio_para_hm(iv_ini)}–{min_relogio_para_hm(iv_fim)} "
                    f"({iv.duracao_min} min, {'gozado' if iv.gozado else 'indenizado'})"
                )
            linhas.append("<i>Arraste para mover ou puxe as bordas laterais para ajustar ±15 min.</i>")
        if a.bloqueada:
            linhas.append("🔒 Célula bloqueada")
        linhas.append(f"<span style='color:{cor_sem};'>{simbolo} {desc_sem}</span>")
        return "<br>".join(linhas)

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-3, -3, 3, 3)

    def animar_rejeicao(self) -> None:
        """Executa animação curta de tremor horizontal ao rejeitar uma peça."""
        if self._shake_anim is not None:
            self._shake_anim.stop()
        base = self.pos()
        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(280)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        anim.setKeyValueAt(0.0, base)
        anim.setKeyValueAt(0.2, QPointF(base.x() - 7, base.y()))
        anim.setKeyValueAt(0.4, QPointF(base.x() + 7, base.y()))
        anim.setKeyValueAt(0.6, QPointF(base.x() - 5, base.y()))
        anim.setKeyValueAt(0.8, QPointF(base.x() + 4, base.y()))
        anim.setKeyValueAt(1.0, base)
        anim.start()
        self._shake_anim = anim

    def _cor_base(self) -> QColor:
        c = QColor(self.atribuicao.cor_hex)
        if not c.isValid():
            return QColor("#2D7FF9") if self.atribuicao.tipo_bloco == TipoBloco.TURNO else QColor("#3D4250")
        return c

    def _icone_tipo(self) -> str:
        t = self.atribuicao.tipo_bloco
        if t == TipoBloco.TURNO:
            h = (self.atribuicao.hora_inicio_min or 0) // 60
            return "☀" if h < 11 else "◐"
        if t == TipoBloco.FOLGA:
            return "◇"
        if t == TipoBloco.FOLGA_COMPENSATORIA:
            return "◈"
        if t == TipoBloco.FERIADO:
            return "★"
        if t == TipoBloco.FERIAS:
            return "✈"
        if t == TipoBloco.AFASTAMENTO:
            return "✚"
        return "•"

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect.adjusted(2.5, 2.5, -2.5, -2.5)
        base = self._cor_base()
        sem_hex, _, sem_glyph, _ = SEMAFORO_VISUAL[self.semaforo]
        sem_cor = QColor(sem_hex)

        # Caminho com leve encaixe de peça (recorte sutil moderno na lateral esquerda)
        path = QPainterPath()
        path.addRoundedRect(r, 7, 7)

        # Fundo com gradiente sutil
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        if self.atribuicao.tipo_bloco == TipoBloco.TURNO:
            grad.setColorAt(0.0, base.lighter(112))
            grad.setColorAt(1.0, base.darker(118))
        else:
            grad.setColorAt(0.0, base.lighter(106))
            grad.setColorAt(1.0, base.darker(125))
        painter.fillPath(path, QBrush(grad))

        # Barra lateral esquerda indicando o semáforo (acessível + imediato)
        bar_rect = QRectF(r.left(), r.top() + 3, 4.0, r.height() - 6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sem_cor)
        painter.drawRoundedRect(bar_rect, 2, 2)

        # Borda externa (seleção, hover ou erro)
        if self.selecionado:
            pen = QPen(QColor("#E9D5FF"), 2.2)
        elif self.semaforo == Semaforo.VERMELHO:
            pen = QPen(QColor("#FF5C5C"), 1.8)
        elif self._hovered:
            pen = QPen(QColor("#C4B5FD"), 1.6)
        else:
            pen = QPen(base.lighter(130), 1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # Texto principal (rótulo + ícone para não depender só de cor)
        painter.setPen(QColor("#FFFFFF"))
        f_main = QFont("Segoe UI", 8.5, QFont.Weight.Bold)
        painter.setFont(f_main)
        rotulo = self.atribuicao.rotulo or self.atribuicao.tipo_bloco.value.upper()
        texto_top = f"{self._icone_tipo()} {rotulo}"
        if self.atribuicao.bloqueada:
            texto_top = f"🔒 {rotulo}"

        top_rect = QRectF(r.left() + 7, r.top() + 3, r.width() - 22, 16)
        painter.drawText(top_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, texto_top)

        # Badge do semáforo no canto superior direito
        badge_r = QRectF(r.right() - 16, r.top() + 3, 13, 13)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sem_cor)
        painter.drawEllipse(badge_r)
        painter.setPen(QColor("#0B0D14"))
        painter.setFont(QFont("Segoe UI", 7.5, QFont.Weight.Bold))
        painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, sem_glyph)

        # Sub-peça visual do intervalo intrajornada (amarelo destaque) em turnos
        if self.atribuicao.tipo_bloco == TipoBloco.TURNO and self.atribuicao.hora_inicio_min is not None:
            if self.atribuicao.intervalos:
                iv = self.atribuicao.intervalos[0]
                iv_ini = (self.atribuicao.hora_inicio_min + iv.inicio_offset_min) % 1440
                iv_txt = f"iv {min_relogio_para_hm(iv_ini)} ({iv.duracao_min}m)"
                iv_rect = QRectF(r.left() + 7, r.bottom() - 14, r.width() - 12, 11)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(250, 204, 21, 55))
                painter.drawRoundedRect(iv_rect, 3, 3)
                painter.setPen(QColor("#FEF08A"))
                painter.setFont(QFont("Segoe UI", 6.8, QFont.Weight.DemiBold))
                painter.drawText(iv_rect, Qt.AlignmentFlag.AlignCenter, iv_txt)
            else:
                efet_txt = formatar_duracao(self.atribuicao.jornada_efetiva_min)
                sub_rect = QRectF(r.left() + 7, r.bottom() - 14, r.width() - 12, 11)
                painter.setPen(QColor("#CBD5E1"))
                painter.setFont(QFont("Segoe UI", 6.8))
                painter.drawText(sub_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, efet_txt)

        # Alças discretas de redimensionamento ao passar o mouse em turnos
        if self._hovered and self.atribuicao.tipo_bloco == TipoBloco.TURNO and not self.atribuicao.bloqueada:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 140))
            painter.drawRoundedRect(QRectF(r.left() + 1, r.center().y() - 7, 2.5, 14), 1, 1)
            painter.drawRoundedRect(QRectF(r.right() - 3.5, r.center().y() - 7, 2.5, 14), 1, 1)

    def _detectar_borda(self, local_pos: QPointF) -> str | None:
        if self.atribuicao.tipo_bloco != TipoBloco.TURNO or self.atribuicao.bloqueada:
            return None
        if abs(local_pos.x() - self._rect.left()) <= self.EDGE_MARGIN:
            return "resize_left"
        if abs(local_pos.x() - self._rect.right()) <= self.EDGE_MARGIN:
            return "resize_right"
        return None

    def hoverEnterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverMoveEvent(self, event) -> None:
        borda = self._detectar_borda(event.pos())
        if borda:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().hoverMoveEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hovered = False
        self.unsetCursor()
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event) -> None:
        scene = self.scene()
        if event.button() == Qt.MouseButton.RightButton:
            if scene and hasattr(scene, "abrir_menu_contexto_celula"):
                scene.abrir_menu_contexto_celula(self.row_idx, self.col_idx, event.screenPos())
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            if scene and hasattr(scene, "selecionar_celula"):
                multi = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                range_sel = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                scene.selecionar_celula(self.row_idx, self.col_idx, multi=multi, range_sel=range_sel)

            if self.atribuicao.bloqueada:
                self.animar_rejeicao()
                if scene and hasattr(scene, "notificar_feedback"):
                    scene.notificar_feedback("Célula bloqueada — desbloqueie pelo menu contextual antes de mover.", Semaforo.VERMELHO)
                event.accept()
                return

            borda = self._detectar_borda(event.pos())
            self._drag_mode = borda or "move"
            self._press_scene_pos = event.scenePos()
            self._orig_pos = self.pos()
            self._orig_inicio_min = self.atribuicao.hora_inicio_min or 0
            self._orig_duracao_min = self.atribuicao.duracao_presenca_min
            self._preview_delta_min = 0
            if self._drag_mode == "move":
                self.setZValue(40)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        scene = self.scene()
        if not self._drag_mode or scene is None:
            return
        delta = event.scenePos() - self._press_scene_pos

        if self._drag_mode == "move":
            self.setPos(self._orig_pos + delta)
            if hasattr(scene, "atualizar_preview_movimento"):
                scene.atualizar_preview_movimento(self, event.scenePos())
        elif self._drag_mode in ("resize_left", "resize_right"):
            # Cada 10 px horizontais = 15 minutos
            passos = int(round(delta.x() / 10.0))
            delta_min = passos * SNAP_MINUTES
            if delta_min != self._preview_delta_min:
                self._preview_delta_min = delta_min
                if hasattr(scene, "atualizar_preview_resize"):
                    scene.atualizar_preview_resize(self, self._drag_mode, delta_min)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        scene = self.scene()
        if event.button() == Qt.MouseButton.LeftButton and self._drag_mode and scene is not None:
            modo = self._drag_mode
            self._drag_mode = None
            self.setZValue(5)
            self.setCursor(Qt.CursorShape.OpenHandCursor)

            if modo == "move":
                if (event.scenePos() - self._press_scene_pos).manhattanLength() > 8:
                    if hasattr(scene, "finalizar_movimento_bloco"):
                        scene.finalizar_movimento_bloco(self, event.scenePos())
                else:
                    self.setPos(self._orig_pos)
            elif modo in ("resize_left", "resize_right"):
                if self._preview_delta_min != 0 and hasattr(scene, "finalizar_resize_bloco"):
                    scene.finalizar_resize_bloco(self, modo, self._preview_delta_min)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        scene = self.scene()
        if scene and hasattr(scene, "solicitar_edicao_celula"):
            scene.solicitar_edicao_celula(self.row_idx, self.col_idx)
        event.accept()
