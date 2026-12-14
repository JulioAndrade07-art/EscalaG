"""Grade visual interativa da escala em QGraphicsScene/QGraphicsView com encaixe magnético, drag-drop e Undo/Redo."""

from __future__ import annotations

from datetime import date, timedelta
import json
from typing import Any

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QMenu,
)

from escala_app.config import DIAS_SEMANA, SNAP_MINUTES
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    IntervaloBloco,
    OrigemAtribuicao,
    Semaforo,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.otimizacao import criar_atribuicao_de_turno, criar_atribuicao_folga
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import formatar_duracao, formatar_faixa_curta, min_relogio_para_hm
from escala_app.dominio.validacao import ResultadoValidacao, validar_atribuicao_candidata
from escala_app.ui.blocos.bloco_item import BlocoItem
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL

MIME_BLOCO_PALETA = "application/x-escalablocos-peca"


class CenaGradeEscala(QGraphicsScene):
    """Cena interativa com células, cabeçalhos, peças arrastáveis, preview magnético e validação em tempo real."""

    escala_alterada = Signal(str)                         # descrição da alteração (para undo/histórico)
    celula_selecionada = Signal(str, object)              # profissional_id, date
    feedback_emitido = Signal(str, str, str)              # mensagem, semaforo.value, alternativa
    editar_celula_solicitado = Signal(str, object)        # profissional_id, date

    ROW_H = 46.0
    COL_W = 108.0
    HEADER_H = 50.0
    LEFT_W = 166.0

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.escala: Escala | None = None
        self.regras: ConjuntoRegras | None = None
        self.validacao: ResultadoValidacao | None = None
        self.semana_visivel: int = 0          # 0 = semana 1; -1 = todas as semanas
        self.datas_visiveis: list[date] = []
        self.profissionais_visiveis: list = []

        self.celulas_selecionadas: set[tuple[int, int]] = set()
        self._ultima_celula_clicada: tuple[int, int] | None = None
        self._clipboard_atribuicoes: list[tuple[int, int, dict[str, Any]]] = []
        self._blocos_itens: dict[tuple[int, int], BlocoItem] = {}
        self._preview_rect: QGraphicsRectItem | None = None
        self._highlight_celula_erro: tuple[int, int] | None = None
        self.permitir_forcar_irregular: bool = False

        self.setBackgroundBrush(QBrush(QColor(PALETA["bg_root"])))

    def configurar(
        self,
        escala: Escala,
        regras: ConjuntoRegras,
        validacao: ResultadoValidacao,
        semana_visivel: int = 0,
        filtro_texto: str = "",
    ) -> None:
        self.escala = escala
        self.regras = regras
        self.validacao = validacao
        self.semana_visivel = semana_visivel

        if semana_visivel < 0:
            self.datas_visiveis = [escala.data_inicio + timedelta(days=i) for i in range(escala.total_dias)]
        else:
            s_idx = max(0, min(semana_visivel, escala.num_semanas - 1))
            d0 = escala.data_inicio + timedelta(days=s_idx * 7)
            self.datas_visiveis = [d0 + timedelta(days=i) for i in range(7)]

        filtro = filtro_texto.strip().lower()
        if filtro:
            self.profissionais_visiveis = [
                p for p in escala.profissionais
                if filtro in p.codigo.lower() or filtro in p.nome.lower() or filtro in p.regime_jornada.lower()
            ]
        else:
            self.profissionais_visiveis = list(escala.profissionais)

        self.reconstruir()

    def celula_rect(self, row_idx: int, col_idx: int) -> QRectF:
        x = self.LEFT_W + col_idx * self.COL_W
        y = self.HEADER_H + row_idx * self.ROW_H
        return QRectF(x, y, self.COL_W, self.ROW_H)

    def pos_para_celula(self, scene_pos: QPointF) -> tuple[int, int] | None:
        x = scene_pos.x() - self.LEFT_W
        y = scene_pos.y() - self.HEADER_H
        if x < 0 or y < 0:
            return None
        col = int(x // self.COL_W)
        row = int(y // self.ROW_H)
        if 0 <= row < len(self.profissionais_visiveis) and 0 <= col < len(self.datas_visiveis):
            return (row, col)
        return None

    def reconstruir(self) -> None:
        self.clear()
        self._blocos_itens.clear()
        self._preview_rect = None
        if self.escala is None or self.validacao is None:
            return

        n_rows = len(self.profissionais_visiveis)
        n_cols = len(self.datas_visiveis)
        largura = self.LEFT_W + max(1, n_cols) * self.COL_W + 24
        altura = self.HEADER_H + max(1, n_rows) * self.ROW_H + 24
        self.setSceneRect(0, 0, largura, altura)

        mapa = self.escala.mapa_atribuicoes()

        # Cria blocos de atribuições
        for r_idx, prof in enumerate(self.profissionais_visiveis):
            for c_idx, dia in enumerate(self.datas_visiveis):
                a = mapa.get((prof.id, dia))
                if a is None:
                    continue
                sem = self.validacao.semaforo_celulas.get((prof.id, dia), Semaforo.CINZA)
                alertas_c = self.validacao.alertas_celulas.get((prof.id, dia), [])
                tip_extra = ""
                if alertas_c:
                    msgs = "<br>".join(f"• {al.mensagem}" for al in alertas_c[:3])
                    tip_extra = f"<br><br><b>Alertas:</b><br>{msgs}"

                rect = self.celula_rect(r_idx, c_idx)
                item = BlocoItem(
                    atribuicao=a,
                    row_idx=r_idx,
                    col_idx=c_idx,
                    rect=QRectF(0, 0, rect.width(), rect.height()),
                    semaforo=sem,
                    selecionado=(r_idx, c_idx) in self.celulas_selecionadas,
                )
                item.setPos(rect.topLeft())
                if tip_extra:
                    item.setToolTip(item.toolTip() + tip_extra)
                self.addItem(item)
                self._blocos_itens[(r_idx, c_idx)] = item

        # Retângulo de preview magnético durante drag
        self._preview_rect = QGraphicsRectItem()
        self._preview_rect.setZValue(30)
        self._preview_rect.setVisible(False)
        self.addItem(self._preview_rect)
        self.update()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        super().drawBackground(painter, rect)
        if self.escala is None or self.validacao is None:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        n_rows = len(self.profissionais_visiveis)
        n_cols = len(self.datas_visiveis)

        # Fundo do cabeçalho
        header_bg = QRectF(0, 0, self.LEFT_W + n_cols * self.COL_W, self.HEADER_H)
        painter.fillRect(header_bg, QColor(PALETA["bg_surface"]))

        # Canto superior esquerdo
        painter.setPen(QColor(PALETA["text_secondary"]))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.drawText(
            QRectF(10, 6, self.LEFT_W - 14, self.HEADER_H - 12),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"PROFISSIONAIS ({n_rows})",
        )

        # Cabeçalhos dos dias
        for c_idx, dia in enumerate(self.datas_visiveis):
            x = self.LEFT_W + c_idx * self.COL_W
            col_hdr = QRectF(x, 0, self.COL_W, self.HEADER_H)
            eh_fds = dia.weekday() in (5, 6)
            fer = self.regras.eh_feriado(dia) if self.regras else None

            if fer is not None:
                painter.fillRect(col_hdr, QColor("#FEF2F2"))
            elif eh_fds:
                painter.fillRect(col_hdr, QColor("#F5F3FF"))
            else:
                painter.fillRect(col_hdr, QColor(PALETA["bg_card"]))

            # Divisória de semana quando exibindo várias semanas
            if dia.weekday() == 0 and c_idx > 0:
                painter.setPen(QPen(QColor(PALETA["accent"]), 1.6))
                painter.drawLine(int(x), 0, int(x), int(self.HEADER_H + n_rows * self.ROW_H))

            # Título do dia
            sem_num = ((dia - self.escala.data_inicio).days // 7) + self.escala.semana_inicial
            dia_lbl = f"{DIAS_SEMANA[dia.weekday()]}" if self.semana_visivel >= 0 else f"{DIAS_SEMANA[dia.weekday()]} S{sem_num}"
            painter.setPen(QColor("#B91C1C") if fer else (QColor("#6D5CE7") if eh_fds else QColor(PALETA["text_primary"])))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(QRectF(x + 4, 6, self.COL_W - 8, 18), Qt.AlignmentFlag.AlignCenter, dia_lbl)

            sub_lbl = dia.strftime("%d/%m") + (" • Feriado" if fer else "")
            painter.setPen(QColor("#DC2626") if fer else QColor(PALETA["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 7.8))
            painter.drawText(QRectF(x + 4, 24, self.COL_W - 8, 18), Qt.AlignmentFlag.AlignCenter, sub_lbl)

            painter.setPen(QPen(QColor(PALETA["border"]), 1))
            painter.drawLine(int(x), int(self.HEADER_H), int(x + self.COL_W), int(self.HEADER_H))

        # Linhas de profissionais + células da grade
        for r_idx, prof in enumerate(self.profissionais_visiveis):
            y = self.HEADER_H + r_idx * self.ROW_H
            row_bg = QColor("#FFFFFF") if r_idx % 2 == 0 else QColor("#FAFBFD")
            painter.fillRect(QRectF(0, y, self.LEFT_W, self.ROW_H), row_bg)

            # Ponto discreto de status do profissional
            sem_p = self.validacao.semaforo_profissionais.get(prof.id, Semaforo.CINZA)
            sem_hex, _, _, _ = SEMAFORO_VISUAL[sem_p]
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(sem_hex))
            painter.drawEllipse(QRectF(10, y + 19, 8, 8))

            # Código e nome
            painter.setPen(QColor(PALETA["text_primary"]))
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.drawText(QRectF(25, y + 6, 134, 17), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{prof.codigo}  {prof.nome[:12]}")

            # Horas na semana visível (ou média)
            j = self.validacao.jornadas.get(prof.id)
            if j:
                if self.semana_visivel >= 0 and self.semana_visivel < len(j.semanas):
                    h_txt = formatar_duracao(j.semanas[self.semana_visivel].horas_efetivas_min)
                else:
                    h_txt = f"{formatar_duracao(int(round(j.media_semanal_efetiva_min)))}/s"
            else:
                h_txt = "0h00"
            painter.setPen(QColor(PALETA["text_secondary"]))
            painter.setFont(QFont("Segoe UI", 7.8))
            painter.drawText(QRectF(25, y + 24, 134, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{h_txt} • {prof.regime_jornada}")

            # Células da linha
            for c_idx, dia in enumerate(self.datas_visiveis):
                cr = self.celula_rect(r_idx, c_idx)
                eh_fds = dia.weekday() in (5, 6)
                if (r_idx, c_idx) in self.celulas_selecionadas:
                    painter.fillRect(cr, QColor("#EFEBFD"))
                elif (r_idx, c_idx) == self._highlight_celula_erro:
                    painter.fillRect(cr, QColor("#FEE2E2"))
                elif eh_fds:
                    painter.fillRect(cr, QColor("#FAF9FF"))
                else:
                    painter.fillRect(cr, row_bg)

                painter.setPen(QPen(QColor("#EDF2F7"), 1.0))
                painter.drawRect(cr)

            painter.setPen(QPen(QColor(PALETA["border"]), 0.9))
            painter.drawLine(0, int(y + self.ROW_H), int(self.LEFT_W + n_cols * self.COL_W), int(y + self.ROW_H))

    # --- Seleção ---
    def selecionar_celula(self, row: int, col: int, multi: bool = False, range_sel: bool = False) -> None:
        if range_sel and self._ultima_celula_clicada is not None:
            r0, c0 = self._ultima_celula_clicada
            r_min, r_max = min(r0, row), max(r0, row)
            c_min, c_max = min(c0, col), max(c0, col)
            for rr in range(r_min, r_max + 1):
                for cc in range(c_min, c_max + 1):
                    self.celulas_selecionadas.add((rr, cc))
        elif multi:
            if (row, col) in self.celulas_selecionadas:
                self.celulas_selecionadas.remove((row, col))
            else:
                self.celulas_selecionadas.add((row, col))
        else:
            self.celulas_selecionadas = {(row, col)}

        self._ultima_celula_clicada = (row, col)
        for chave, item in self._blocos_itens.items():
            item.selecionado = chave in self.celulas_selecionadas
            item.update()
        self.update()

        if 0 <= row < len(self.profissionais_visiveis) and 0 <= col < len(self.datas_visiveis):
            self.celula_selecionada.emit(self.profissionais_visiveis[row].id, self.datas_visiveis[col])

    def destacar_celula(self, profissional_id: str, dia: date) -> None:
        r_idx = next((i for i, p in enumerate(self.profissionais_visiveis) if p.id == profissional_id), None)
        c_idx = next((i for i, d in enumerate(self.datas_visiveis) if d == dia), None)
        if r_idx is not None and c_idx is not None:
            self.selecionar_celula(r_idx, c_idx)
            bloco = self._blocos_itens.get((r_idx, c_idx))
            if bloco:
                bloco.animar_rejeicao()

    def mousePressEvent(self, event) -> None:
        # Clique em célula vazia seleciona ou abre menu de contexto
        item = self.itemAt(event.scenePos(), self.views()[0].transform() if self.views() else None)
        if item is None or item is self._preview_rect:
            cel = self.pos_para_celula(event.scenePos())
            if cel is not None:
                if event.button() == Qt.MouseButton.RightButton:
                    self.selecionar_celula(cel[0], cel[1])
                    self.abrir_menu_contexto_celula(cel[0], cel[1], event.screenPos())
                    event.accept()
                    return
                elif event.button() == Qt.MouseButton.LeftButton:
                    multi = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                    range_sel = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                    self.selecionar_celula(cel[0], cel[1], multi=multi, range_sel=range_sel)
                    event.accept()
                    return
        super().mousePressEvent(event)

    # --- Preview e validação durante arraste / redimensionamento ---
    def _mostrar_preview_celula(self, row: int, col: int, candidata: Atribuicao) -> None:
        if self._preview_rect is None or self.escala is None or self.regras is None:
            return
        res = validar_atribuicao_candidata(self.escala, candidata, self.regras)
        cor_hex, _, _, _ = SEMAFORO_VISUAL[res.semaforo]
        cor = QColor(cor_hex)
        cr = self.celula_rect(row, col)
        self._preview_rect.setRect(cr.adjusted(2, 2, -2, -2))
        self._preview_rect.setPen(QPen(cor, 2.5, Qt.PenStyle.DashLine))
        self._preview_rect.setBrush(QBrush(QColor(cor.red(), cor.green(), cor.blue(), 55)))
        self._preview_rect.setVisible(True)
        self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)

    def limpar_preview(self) -> None:
        if self._preview_rect is not None:
            self._preview_rect.setVisible(False)

    def atualizar_preview_movimento(self, bloco: BlocoItem, scene_pos: QPointF) -> None:
        cel = self.pos_para_celula(scene_pos)
        if cel is None or self.escala is None:
            self.limpar_preview()
            return
        row, col = cel
        prof = self.profissionais_visiveis[row]
        dia = self.datas_visiveis[col]
        cand = Atribuicao.from_dict(bloco.atribuicao.to_dict())
        cand.id = novo_id("atr_")
        cand.profissional_id = prof.id
        cand.data = dia
        self._mostrar_preview_celula(row, col, cand)

    def finalizar_movimento_bloco(self, bloco: BlocoItem, scene_pos: QPointF) -> None:
        self.limpar_preview()
        cel = self.pos_para_celula(scene_pos)
        if cel is None or self.escala is None or self.regras is None:
            bloco.setPos(self.celula_rect(bloco.row_idx, bloco.col_idx).topLeft())
            return

        row, col = cel
        if (row, col) == (bloco.row_idx, bloco.col_idx):
            bloco.setPos(self.celula_rect(bloco.row_idx, bloco.col_idx).topLeft())
            return

        prof = self.profissionais_visiveis[row]
        dia = self.datas_visiveis[col]
        cand = Atribuicao.from_dict(bloco.atribuicao.to_dict())
        cand.id = novo_id("atr_")
        cand.profissional_id = prof.id
        cand.data = dia
        cand.origem = OrigemAtribuicao.MANUAL

        res = validar_atribuicao_candidata(self.escala, cand, self.regras)
        if not res.permitido and not self.permitir_forcar_irregular:
            bloco.setPos(self.celula_rect(bloco.row_idx, bloco.col_idx).topLeft())
            bloco.animar_rejeicao()
            self._highlight_celula_erro = (row, col)
            self.update()
            self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
            return

        self._highlight_celula_erro = None
        # Move removendo da célula anterior (se for o mesmo profissional, coloca folga ou limpa)
        self.escala.remover_atribuicao(bloco.atribuicao.profissional_id, bloco.atribuicao.data)
        self.escala.definir_atribuicao(cand)
        self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
        self.escala_alterada.emit(f"Mover bloco {cand.rotulo} para {prof.codigo} em {dia.strftime('%d/%m')}")

    def _construir_candidata_resize(self, bloco: BlocoItem, modo: str, delta_min: int) -> Atribuicao:
        cand = Atribuicao.from_dict(bloco.atribuicao.to_dict())
        ini = bloco._orig_inicio_min
        dur = bloco._orig_duracao_min
        if modo == "resize_left":
            novo_ini = max(0, min(1440 - 60, ini + delta_min))
            dif = novo_ini - ini
            nova_dur = max(60, dur - dif)
            cand.hora_inicio_min = novo_ini
            cand.duracao_presenca_min = nova_dur
        else:
            nova_dur = max(60, min(16 * 60, dur + delta_min))
            cand.duracao_presenca_min = nova_dur
        cand.rotulo = formatar_faixa_curta(cand.hora_inicio_min or 0, cand.duracao_presenca_min)
        cand.origem = OrigemAtribuicao.MANUAL
        return cand

    def atualizar_preview_resize(self, bloco: BlocoItem, modo: str, delta_min: int) -> None:
        if self.escala is None or self.regras is None:
            return
        cand = self._construir_candidata_resize(bloco, modo, delta_min)
        res = validar_atribuicao_candidata(self.escala, cand, self.regras)
        fim = ((cand.hora_inicio_min or 0) + cand.duracao_presenca_min) % 1440
        msg = (
            f"Ajuste ±15min: {min_relogio_para_hm(cand.hora_inicio_min or 0)}–{min_relogio_para_hm(fim)} "
            f"(efetiva {formatar_duracao(cand.jornada_efetiva_min)}) — {res.motivo}"
        )
        self.feedback_emitido.emit(msg, res.semaforo.value, res.alternativa)

    def finalizar_resize_bloco(self, bloco: BlocoItem, modo: str, delta_min: int) -> None:
        if self.escala is None or self.regras is None:
            return
        cand = self._construir_candidata_resize(bloco, modo, delta_min)
        res = validar_atribuicao_candidata(self.escala, cand, self.regras)
        if not res.permitido and not self.permitir_forcar_irregular:
            bloco.animar_rejeicao()
            self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
            return
        self.escala.definir_atribuicao(cand)
        self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
        self.escala_alterada.emit(f"Redimensionar bloco para {cand.rotulo} ({cand.data.strftime('%d/%m')})")

    def aplicar_peca_paleta(self, payload: dict[str, Any], row: int, col: int) -> bool:
        """Encaixa uma peça arrastada da paleta (ou clicada para aplicar em lote) na célula alvo."""
        if self.escala is None or self.regras is None:
            return False
        if not (0 <= row < len(self.profissionais_visiveis) and 0 <= col < len(self.datas_visiveis)):
            return False

        prof = self.profissionais_visiveis[row]
        dia = self.datas_visiveis[col]
        cand = self._payload_para_atribuicao(payload, prof.id, dia, prof.onda_intervalo)
        res = validar_atribuicao_candidata(self.escala, cand, self.regras)
        if not res.permitido and not self.permitir_forcar_irregular:
            self._highlight_celula_erro = (row, col)
            bloco_ex = self._blocos_itens.get((row, col))
            if bloco_ex:
                bloco_ex.animar_rejeicao()
            self.update()
            self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
            return False

        self._highlight_celula_erro = None
        self.escala.definir_atribuicao(cand)
        self.feedback_emitido.emit(res.motivo, res.semaforo.value, res.alternativa)
        self.escala_alterada.emit(f"Encaixar {cand.rotulo} em {prof.codigo} ({dia.strftime('%d/%m')})")
        return True

    def _payload_para_atribuicao(self, payload: dict[str, Any], prof_id: str, dia: date, onda: int) -> Atribuicao:
        tipo = TipoBloco(payload["tipo_bloco"])
        if tipo == TipoBloco.TURNO:
            turno = Turno.from_dict(payload["turno"])
            ondas = (240, 300, 360)
            return criar_atribuicao_de_turno(
                prof_id,
                dia,
                turno,
                onda_offset_min=ondas[onda % 3],
                origem=OrigemAtribuicao.MANUAL,
            )
        return criar_atribuicao_folga(prof_id, dia, tipo=tipo, origem=OrigemAtribuicao.MANUAL)

    # --- Ações de edição (Copiar/Colar, Multi-seleção, Bloquear, Limpar, Contexto) ---
    def copiar_selecao(self) -> int:
        if self.escala is None or not self.celulas_selecionadas:
            return 0
        ordered = sorted(self.celulas_selecionadas)
        r0, c0 = ordered[0]
        self._clipboard_atribuicoes = []
        for r, c in ordered:
            if r < len(self.profissionais_visiveis) and c < len(self.datas_visiveis):
                a = self.escala.obter_atribuicao(self.profissionais_visiveis[r].id, self.datas_visiveis[c])
                if a is not None:
                    self._clipboard_atribuicoes.append((r - r0, c - c0, a.to_dict()))
        if self._clipboard_atribuicoes:
            self.feedback_emitido.emit(
                f"{len(self._clipboard_atribuicoes)} bloco(s) copiado(s) para a área de transferência.",
                Semaforo.VERDE.value,
                "",
            )
        return len(self._clipboard_atribuicoes)

    def colar_na_selecao(self) -> int:
        if self.escala is None or self.regras is None or not self._clipboard_atribuicoes or not self.celulas_selecionadas:
            return 0
        r0, c0 = sorted(self.celulas_selecionadas)[0]
        colados = 0
        rejeitados = 0
        ultimo_erro = ""
        for dr, dc, dados in self._clipboard_atribuicoes:
            rr, cc = r0 + dr, c0 + dc
            if 0 <= rr < len(self.profissionais_visiveis) and 0 <= cc < len(self.datas_visiveis):
                prof = self.profissionais_visiveis[rr]
                dia = self.datas_visiveis[cc]
                cand = Atribuicao.from_dict(dados)
                cand.id = novo_id("atr_")
                cand.profissional_id = prof.id
                cand.data = dia
                cand.bloqueada = False
                cand.origem = OrigemAtribuicao.MANUAL
                res = validar_atribuicao_candidata(self.escala, cand, self.regras)
                if res.permitido or self.permitir_forcar_irregular:
                    self.escala.definir_atribuicao(cand)
                    colados += 1
                else:
                    rejeitados += 1
                    ultimo_erro = res.motivo
        if colados > 0:
            self.escala_alterada.emit(f"Colar {colados} bloco(s) na grade")
        if rejeitados > 0:
            self.feedback_emitido.emit(
                f"{colados} colado(s), {rejeitados} rejeitado(s): {ultimo_erro}",
                Semaforo.VERMELHO.value,
                "Ajuste o turno ou verifique o descanso mínimo.",
            )
        return colados

    def aplicar_peca_em_selecionadas(self, payload: dict[str, Any]) -> int:
        """Edita vários dias/células selecionadas em conjunto com validação individual."""
        if self.escala is None or self.regras is None or not self.celulas_selecionadas:
            return 0
        aplicados = 0
        rejeitados = 0
        ultimo_erro = ""
        for row, col in sorted(self.celulas_selecionadas):
            if row < len(self.profissionais_visiveis) and col < len(self.datas_visiveis):
                prof = self.profissionais_visiveis[row]
                dia = self.datas_visiveis[col]
                cand = self._payload_para_atribuicao(payload, prof.id, dia, prof.onda_intervalo)
                res = validar_atribuicao_candidata(self.escala, cand, self.regras)
                if res.permitido or self.permitir_forcar_irregular:
                    self.escala.definir_atribuicao(cand)
                    aplicados += 1
                else:
                    rejeitados += 1
                    ultimo_erro = res.motivo
        if aplicados > 0:
            self.escala_alterada.emit(f"Edição em lote: {aplicados} célula(s) atualizada(s)")
        if rejeitados > 0:
            self.feedback_emitido.emit(f"{aplicados} aplicado(s), {rejeitados} rejeitado(s): {ultimo_erro}", Semaforo.VERMELHO.value, "")
        return aplicados

    def limpar_selecao(self) -> None:
        if self.escala is None or not self.celulas_selecionadas:
            return
        removidos = 0
        for row, col in self.celulas_selecionadas:
            if row < len(self.profissionais_visiveis) and col < len(self.datas_visiveis):
                prof = self.profissionais_visiveis[row]
                dia = self.datas_visiveis[col]
                ex = self.escala.obter_atribuicao(prof.id, dia)
                if ex is not None and not ex.bloqueada:
                    self.escala.remover_atribuicao(prof.id, dia)
                    removidos += 1
        if removidos > 0:
            self.escala_alterada.emit(f"Limpar {removidos} célula(s)")

    def alternar_bloqueio_selecao(self) -> None:
        if self.escala is None or not self.celulas_selecionadas:
            return
        alterados = 0
        for row, col in self.celulas_selecionadas:
            if row < len(self.profissionais_visiveis) and col < len(self.datas_visiveis):
                ex = self.escala.obter_atribuicao(self.profissionais_visiveis[row].id, self.datas_visiveis[col])
                if ex is not None:
                    ex.bloqueada = not ex.bloqueada
                    alterados += 1
        if alterados > 0:
            self.escala_alterada.emit(f"Alternar bloqueio de {alterados} célula(s)")

    def solicitar_edicao_celula(self, row: int, col: int) -> None:
        if 0 <= row < len(self.profissionais_visiveis) and 0 <= col < len(self.datas_visiveis):
            self.editar_celula_solicitado.emit(self.profissionais_visiveis[row].id, self.datas_visiveis[col])

    def notificar_feedback(self, msg: str, semaforo: Semaforo, alternativa: str = "") -> None:
        self.feedback_emitido.emit(msg, semaforo.value, alternativa)

    def abrir_menu_contexto_celula(self, row: int, col: int, screen_pos: QPoint) -> None:
        if self.escala is None or not (0 <= row < len(self.profissionais_visiveis) and 0 <= col < len(self.datas_visiveis)):
            return
        if (row, col) not in self.celulas_selecionadas:
            self.selecionar_celula(row, col)

        prof = self.profissionais_visiveis[row]
        dia = self.datas_visiveis[col]
        atual = self.escala.obter_atribuicao(prof.id, dia)

        menu = QMenu()
        act_edit = QAction("✏ Editar turno / intervalo...", menu)
        act_edit.triggered.connect(lambda: self.solicitar_edicao_celula(row, col))
        menu.addAction(act_edit)

        if atual and atual.tipo_bloco == TipoBloco.TURNO and not atual.bloqueada:
            sub_aj = menu.addMenu("⏱ Ajustar horário (±15 min)")
            for label, modo, delta in [
                ("Antecipar entrada (-15 min)", "resize_left", -15),
                ("Atrasar entrada (+15 min)", "resize_left", 15),
                ("Encurtar saída (-15 min)", "resize_right", -15),
                ("Estender saída (+15 min)", "resize_right", 15),
            ]:
                a_m = QAction(label, sub_aj)
                bloco = self._blocos_itens.get((row, col))
                if bloco:
                    a_m.triggered.connect(lambda _=False, b=bloco, m=modo, d=delta: self.finalizar_resize_bloco(b, m, d))
                sub_aj.addAction(a_m)

        sub_ins = menu.addMenu("🧩 Encaixar bloco rápido")
        for t in self.escala.turnos:
            a_t = QAction(f"Turno {t.codigo} ({t.nome})", sub_ins)
            a_t.triggered.connect(
                lambda _=False, tur=t: self.aplicar_peca_em_selecionadas({"tipo_bloco": TipoBloco.TURNO.value, "turno": tur.to_dict()})
            )
            sub_ins.addAction(a_t)
        sub_ins.addSeparator()
        for tb, nome_tb in [
            (TipoBloco.FOLGA, "Folga (F)"),
            (TipoBloco.FOLGA_COMPENSATORIA, "Folga Compensatória (FC)"),
            (TipoBloco.FERIADO, "Feriado (FER)"),
            (TipoBloco.FERIAS, "Férias (FÉR)"),
            (TipoBloco.AFASTAMENTO, "Afastamento (AFA)"),
        ]:
            a_f = QAction(nome_tb, sub_ins)
            a_f.triggered.connect(lambda _=False, t_b=tb: self.aplicar_peca_em_selecionadas({"tipo_bloco": t_b.value}))
            sub_ins.addAction(a_f)

        menu.addSeparator()
        act_copy = QAction("📋 Copiar (Ctrl+C)", menu)
        act_copy.triggered.connect(self.copiar_selecao)
        menu.addAction(act_copy)

        act_paste = QAction("📌 Colar (Ctrl+V)", menu)
        act_paste.setEnabled(bool(self._clipboard_atribuicoes))
        act_paste.triggered.connect(self.colar_na_selecao)
        menu.addAction(act_paste)

        act_lock = QAction("🔓 Desbloquear célula" if (atual and atual.bloqueada) else "🔒 Bloquear célula", menu)
        act_lock.setEnabled(atual is not None)
        act_lock.triggered.connect(self.alternar_bloqueio_selecao)
        menu.addAction(act_lock)

        act_clear = QAction("🗑 Limpar célula(s) (Del)", menu)
        act_clear.triggered.connect(self.limpar_selecao)
        menu.addAction(act_clear)

        menu.exec(screen_pos)


class VisualizadorGradeEscala(QGraphicsView):
    """QGraphicsView com suporte nativo a Drag-and-Drop vindo da paleta esquerda, zoom e atalhos."""

    def __init__(self, cena: CenaGradeEscala, parent=None) -> None:
        super().__init__(cena, parent)
        self.cena = cena
        self.setAcceptDrops(True)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setStyleSheet(f"border: 1px solid {PALETA['border']}; border-radius: 8px; background: {PALETA['bg_root']};")

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(MIME_BLOCO_PALETA):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasFormat(MIME_BLOCO_PALETA):
            scene_pos = self.mapToScene(event.position().toPoint())
            cel = self.cena.pos_para_celula(scene_pos)
            if cel is not None and self.cena.escala is not None:
                payload = json.loads(bytes(event.mimeData().data(MIME_BLOCO_PALETA)).decode("utf-8"))
                prof = self.cena.profissionais_visiveis[cel[0]]
                dia = self.cena.datas_visiveis[cel[1]]
                cand = self.cena._payload_para_atribuicao(payload, prof.id, dia, prof.onda_intervalo)
                self.cena._mostrar_preview_celula(cel[0], cel[1], cand)
            else:
                self.cena.limpar_preview()
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event) -> None:
        self.cena.limpar_preview()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        self.cena.limpar_preview()
        if event.mimeData().hasFormat(MIME_BLOCO_PALETA):
            scene_pos = self.mapToScene(event.position().toPoint())
            cel = self.cena.pos_para_celula(scene_pos)
            if cel is not None:
                payload = json.loads(bytes(event.mimeData().data(MIME_BLOCO_PALETA)).decode("utf-8"))
                self.cena.aplicar_peca_paleta(payload, cel[0], cel[1])
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            fator = 1.12 if event.angleDelta().y() > 0 else 0.89
            self.scale(fator, fator)
            event.accept()
            return
        super().wheelEvent(event)
