"""Peça visual minimalista em tom pastel com encaixe magnético, redimensionamento ±15 min e feedback limpo."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsObject, QStyleOptionGraphicsItem, QWidget

from escala_app.config import SNAP_MINUTES
from escala_app.dominio.modelos import Atribuicao, Semaforo, TipoBloco
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL, cor_pastel_bloco


class BlocoItem(QGraphicsObject):
    """Peça de bloco leve e legível: silenciosa quando regular, destacada apenas em alertas/erros."""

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
        self._drag_mode: str | None = None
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
            linhas.append("<i>Arraste para mover ou puxe as bordas para ajustar ±15 min.</i>")
        if a.bloqueada:
            linhas.append("Célula bloqueada")
        linhas.append(f"Situação: {simbolo} {desc_sem}")
        return "<br>".join(linhas)

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-3, -3, 3, 3)

    def animar_rejeicao(self) -> None:
        if self._shake_anim is not None:
            self._shake_anim.stop()
        base = self.pos()
        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(260)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        anim.setKeyValueAt(0.0, base)
        anim.setKeyValueAt(0.2, QPointF(base.x() - 6, base.y()))
        anim.setKeyValueAt(0.4, QPointF(base.x() + 6, base.y()))
        anim.setKeyValueAt(0.6, QPointF(base.x() - 4, base.y()))
        anim.setKeyValueAt(0.8, QPointF(base.x() + 3, base.y()))
        anim.setKeyValueAt(1.0, base)
        anim.start()
        self._shake_anim = anim

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect.adjusted(4.0, 4.0, -4.0, -4.0)
        eh_turno = self.atribuicao.tipo_bloco == TipoBloco.TURNO
        bg, borda, fg = cor_pastel_bloco(self.atribuicao.cor_hex, eh_turno=eh_turno)

        # Sobrescreve fundo/borda suavemente se houver irregularidade (vermelho) ou pendência (amarelo)
        if self.semaforo == Semaforo.VERMELHO:
            bg = QColor("#FEE2E2")
            borda = QColor("#EF4444")
            fg = QColor("#991B1B")
        elif self.semaforo == Semaforo.AMARELO:
            borda = QColor("#F59E0B")

        path = QPainterPath()
        path.addRoundedRect(r, 8, 8)
        painter.fillPath(path, QBrush(bg))

        # Borda limpa e sutil
        if self.selecionado:
            pen = QPen(QColor(PALETA["accent"]), 2.0)
        elif self.semaforo == Semaforo.VERMELHO:
            pen = QPen(borda, 1.6)
        elif self._hovered:
            pen = QPen(QColor(PALETA["accent"]), 1.3)
        else:
            pen = QPen(borda, 1.0)
        painter.setPen(pen)
        painter.drawPath(path)

        # Pequena barra lateral apenas para turnos ou alertas (sem poluir folgas normais)
        if self.semaforo in (Semaforo.VERMELHO, Semaforo.AMARELO):
            cor_bar = QColor("#EF4444") if self.semaforo == Semaforo.VERMELHO else QColor("#F59E0B")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(cor_bar)
            painter.drawRoundedRect(QRectF(r.left() + 2, r.top() + 5, 3.0, r.height() - 10), 1.5, 1.5)
        elif eh_turno:
            c_orig = QColor(self.atribuicao.cor_hex)
            if not c_orig.isValid():
                c_orig = QColor("#3B82F6")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(c_orig)
            painter.drawRoundedRect(QRectF(r.left() + 2, r.top() + 6, 3.0, r.height() - 12), 1.5, 1.5)

        # Texto principal limpo
        rotulo = self.atribuicao.rotulo or self.atribuicao.tipo_bloco.value.upper()
        if self.atribuicao.bloqueada:
            rotulo = f"🔒 {rotulo}"

        painter.setPen(fg)
        if eh_turno:
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            top_rect = QRectF(r.left() + 9, r.top() + 4, r.width() - 22, 16)
            painter.drawText(top_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, rotulo)

            # Subtítulo discreto do intervalo
            if self.atribuicao.hora_inicio_min is not None and self.atribuicao.intervalos:
                iv = self.atribuicao.intervalos[0]
                iv_ini = (self.atribuicao.hora_inicio_min + iv.inicio_offset_min) % 1440
                iv_txt = f"iv {min_relogio_para_hm(iv_ini)}"
                sub_rect = QRectF(r.left() + 9, r.bottom() - 15, r.width() - 14, 12)
                painter.setPen(QColor("#64748B"))
                painter.setFont(QFont("Segoe UI", 7.5))
                painter.drawText(sub_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, iv_txt)
        else:
            # Folgas e ausências: centralizado, ultra-limpo e discreto
            painter.setFont(QFont("Segoe UI", 8.5, QFont.Weight.DemiBold))
            painter.drawText(r, Qt.AlignmentFlag.AlignCenter, rotulo)

        # Badge de semáforo SOMENTE quando houver alerta (Amarelo/Vermelho) — mantém a tela limpa!
        if self.semaforo in (Semaforo.VERMELHO, Semaforo.AMARELO):
            sem_hex, _, sem_glyph, _ = SEMAFORO_VISUAL[self.semaforo]
            badge_r = QRectF(r.right() - 15, r.top() + 4, 11, 11)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(sem_hex))
            painter.drawEllipse(badge_r)
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
            painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, sem_glyph)

        # Alças discretas de resize no hover
        if self._hovered and eh_turno and not self.atribuicao.bloqueada:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(PALETA["accent"]))
            painter.drawRoundedRect(QRectF(r.right() - 3.5, r.center().y() - 6, 2.2, 12), 1, 1)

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
        self.setCursor(Qt.CursorShape.SizeHorCursor if borda else Qt.CursorShape.OpenHandCursor)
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
                    scene.notificar_feedback("Célula bloqueada — desbloqueie pelo menu contextual.", Semaforo.VERMELHO)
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
