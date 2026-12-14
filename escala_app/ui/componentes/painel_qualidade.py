"""Painel direito do Editor: nota de qualidade 0–100, semáforo, feedback imediato e alertas clicáveis."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from escala_app.dominio.modelos import Escala, Semaforo, TipoBloco
from escala_app.dominio.pontuacao import PontuacaoEscala
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.dominio.validacao import AlertaValidacao, ResultadoValidacao
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL


class PainelQualidade(QFrame):
    """Painel lateral direito com composição da nota (0–100), detalhes da célula e lista de alertas."""

    alerta_clicado = Signal(str, object)   # profissional_id, date

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(295)
        self.setMaximumWidth(355)

        self._alertas_atuais: list[AlertaValidacao] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Banner de feedback imediato (arraste / rejeição / encaixe)
        self.box_feedback = QFrame()
        self.box_feedback.setObjectName("CardInner")
        lay_fb = QVBoxLayout(self.box_feedback)
        lay_fb.setContentsMargins(9, 7, 9, 7)
        lay_fb.setSpacing(2)
        self.lbl_fb_titulo = QLabel("Pronto para montagem")
        self.lbl_fb_titulo.setWordWrap(True)
        self.lbl_fb_titulo.setStyleSheet("font-weight: 700; font-size: 12px;")
        self.lbl_fb_alt = QLabel("Arraste blocos da esquerda ou redimensione as bordas (±15 min).")
        self.lbl_fb_alt.setWordWrap(True)
        self.lbl_fb_alt.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px;")
        lay_fb.addWidget(self.lbl_fb_titulo)
        lay_fb.addWidget(self.lbl_fb_alt)
        root.addWidget(self.box_feedback)

        # Card de Nota de Qualidade + Semáforo Geral
        card_nota = QFrame()
        card_nota.setObjectName("CardInner")
        lay_n = QVBoxLayout(card_nota)
        lay_n.setContentsMargins(10, 10, 10, 10)
        lay_n.setSpacing(6)

        topo_n = QHBoxLayout()
        self.lbl_nota_num = QLabel("—")
        self.lbl_nota_num.setStyleSheet("font-size: 28px; font-weight: 800; color: #FFFFFF;")
        topo_n.addWidget(self.lbl_nota_num)

        box_selo = QVBoxLayout()
        box_selo.setSpacing(2)
        self.lbl_selo = QLabel("○ NÃO AVALIADO")
        self.lbl_selo.setStyleSheet("font-weight: 800; font-size: 12px; padding: 3px 8px; border-radius: 5px;")
        self.lbl_resumo_alertas = QLabel("0 críticos • 0 condicionais")
        self.lbl_resumo_alertas.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px;")
        box_selo.addWidget(self.lbl_selo)
        box_selo.addWidget(self.lbl_resumo_alertas)
        topo_n.addLayout(box_selo, 1)
        lay_n.addLayout(topo_n)

        self.bar_nota = QProgressBar()
        self.bar_nota.setRange(0, 100)
        self.bar_nota.setTextVisible(False)
        self.bar_nota.setFixedHeight(8)
        lay_n.addWidget(self.bar_nota)

        self.lbl_aviso_jur = QLabel()
        self.lbl_aviso_jur.setWordWrap(True)
        self.lbl_aviso_jur.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 10px;")
        lay_n.addWidget(self.lbl_aviso_jur)
        root.addWidget(card_nota)

        # Dimensões da pontuação (rolável)
        lbl_dim = QLabel("COMPOSIÇÃO DA QUALIDADE")
        lbl_dim.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700;")
        root.addWidget(lbl_dim)

        scroll_dim = QScrollArea()
        scroll_dim.setWidgetResizable(True)
        scroll_dim.setMaximumHeight(175)
        w_dim = QWidget()
        self._lay_dims = QVBoxLayout(w_dim)
        self._lay_dims.setContentsMargins(0, 0, 4, 0)
        self._lay_dims.setSpacing(5)
        scroll_dim.setWidget(w_dim)
        root.addWidget(scroll_dim)

        # Inspetor da célula selecionada
        self.box_celula = QFrame()
        self.box_celula.setObjectName("CardInner")
        lay_c = QVBoxLayout(self.box_celula)
        lay_c.setContentsMargins(9, 7, 9, 7)
        lay_c.setSpacing(2)
        lbl_ch = QLabel("CÉLULA SELECIONADA")
        lbl_ch.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10px; font-weight: 700;")
        self.lbl_celula_info = QLabel("Clique em uma célula para inspecionar jornada e descanso.")
        self.lbl_celula_info.setWordWrap(True)
        self.lbl_celula_info.setStyleSheet("font-size: 11.5px;")
        lay_c.addWidget(lbl_ch)
        lay_c.addWidget(self.lbl_celula_info)
        root.addWidget(self.box_celula)

        # Lista de Alertas em tempo real
        hdr_al = QHBoxLayout()
        lbl_al = QLabel("ALERTAS E VALIDAÇÕES")
        lbl_al.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700;")
        hdr_al.addWidget(lbl_al)
        self.cmb_filtro_alerta = QComboBox()
        self.cmb_filtro_alerta.addItems(["Todos", "Críticos (Vermelho)", "Condicionais (Amarelo)"])
        self.cmb_filtro_alerta.setFixedHeight(24)
        self.cmb_filtro_alerta.currentIndexChanged.connect(self._renderizar_lista_alertas)
        hdr_al.addWidget(self.cmb_filtro_alerta)
        root.addLayout(hdr_al)

        self.lista_alertas = QListWidget()
        self.lista_alertas.setWordWrap(True)
        self.lista_alertas.itemClicked.connect(self._on_alerta_clicado)
        root.addWidget(self.lista_alertas, 1)

    def mostrar_feedback(self, mensagem: str, semaforo_str: str, alternativa: str = "") -> None:
        try:
            sem = Semaforo(semaforo_str)
        except ValueError:
            sem = Semaforo.CINZA
        cor, bg, glyph, _ = SEMAFORO_VISUAL[sem]
        self.box_feedback.setStyleSheet(
            f"QFrame#CardInner {{ background-color: {bg}; border: 1px solid {cor}; border-radius: 8px; }}"
        )
        self.lbl_fb_titulo.setText(f"{glyph} {mensagem}")
        self.lbl_fb_titulo.setStyleSheet(f"color: {cor}; font-weight: 700; font-size: 11.5px; background: transparent;")
        self.lbl_fb_alt.setText(f"Sugestão: {alternativa}" if alternativa else "")
        self.lbl_fb_alt.setVisible(bool(alternativa))

    def atualizar(self, pontuacao: PontuacaoEscala, validacao: ResultadoValidacao) -> None:
        self._alertas_atuais = list(validacao.alertas)
        cor, bg, glyph, _ = SEMAFORO_VISUAL[pontuacao.semaforo]

        self.lbl_nota_num.setText(f"{pontuacao.nota_final:.1f}")
        self.lbl_selo.setText(f"{glyph} {pontuacao.selo_conformidade}")
        self.lbl_selo.setStyleSheet(
            f"background-color: {bg}; color: {cor}; border: 1px solid {cor}; "
            f"font-weight: 800; font-size: 11.5px; padding: 3px 8px; border-radius: 5px;"
        )
        self.lbl_resumo_alertas.setText(
            f"{validacao.total_vermelhos} crítico(s) • {validacao.total_amarelos} condicional(is) • Regras {validacao.versao_regras}"
        )
        self.bar_nota.setValue(int(round(pontuacao.nota_final)))
        self.bar_nota.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {cor}; border-radius: 4px; }}"
        )
        self.lbl_aviso_jur.setText(pontuacao.aviso_juridico)

        # Reconstrói barras das dimensões
        while self._lay_dims.count():
            it = self._lay_dims.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        for dim in pontuacao.dimensoes:
            row = QFrame()
            row.setStyleSheet("background: transparent;")
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 1, 0, 1)
            rl.setSpacing(2)

            top = QHBoxLayout()
            lbl_n = QLabel(dim.nome)
            lbl_n.setStyleSheet("font-size: 11px; font-weight: 600;")
            val_txt = f"{dim.nota:.0f}/100" if (dim.avaliada and dim.nota is not None) else "Não avaliada"
            lbl_v = QLabel(val_txt)
            lbl_v.setStyleSheet(
                f"font-size: 11px; font-weight: 700; color: {PALETA['text_primary'] if dim.avaliada else PALETA['text_muted']};"
            )
            top.addWidget(lbl_n)
            top.addStretch(1)
            top.addWidget(lbl_v)
            rl.addLayout(top)

            pb = QProgressBar()
            pb.setRange(0, 100)
            pb.setFixedHeight(5)
            pb.setTextVisible(False)
            pb.setValue(int(round(dim.nota)) if (dim.avaliada and dim.nota is not None) else 0)
            if not dim.avaliada:
                pb.setStyleSheet(f"QProgressBar::chunk {{ background-color: {PALETA['cinza']}; }}")
            elif (dim.nota or 0) >= 85:
                pb.setStyleSheet(f"QProgressBar::chunk {{ background-color: {PALETA['verde']}; }}")
            elif (dim.nota or 0) >= 65:
                pb.setStyleSheet(f"QProgressBar::chunk {{ background-color: {PALETA['amarelo']}; }}")
            else:
                pb.setStyleSheet(f"QProgressBar::chunk {{ background-color: {PALETA['vermelho']}; }}")
            pb.setToolTip(dim.detalhe)
            row.setToolTip(dim.detalhe)
            rl.addWidget(pb)
            self._lay_dims.addWidget(row)

        self._renderizar_lista_alertas()

    def _renderizar_lista_alertas(self) -> None:
        self.lista_alertas.clear()
        filtro = self.cmb_filtro_alerta.currentIndex()
        filtrados = []
        for al in self._alertas_atuais:
            if filtro == 1 and al.nivel != Semaforo.VERMELHO:
                continue
            if filtro == 2 and al.nivel != Semaforo.AMARELO:
                continue
            filtrados.append(al)

        if not filtrados:
            it = QListWidgetItem("✓ Nenhum alerta neste filtro.")
            it.setForeground(Qt.GlobalColor.gray)
            self.lista_alertas.addItem(it)
            return

        # Limita renderização visual a 120 itens para manter fluidez em escalas grandes
        for al in filtrados[:120]:
            cor, _, glyph, _ = SEMAFORO_VISUAL[al.nivel]
            prefixo = f"{glyph} [{al.profissional_codigo or 'Geral'}]"
            if al.data:
                prefixo += f" {al.data.strftime('%d/%m')}"
            texto = f"{prefixo} {al.titulo}\n{al.mensagem}"
            it = QListWidgetItem(texto)
            it.setData(Qt.ItemDataRole.UserRole, (al.profissional_id, al.data))
            from PySide6.QtGui import QColor
            it.setForeground(QColor(cor if al.nivel != Semaforo.VERDE else PALETA["text_secondary"]))
            self.lista_alertas.addItem(it)

    def atualizar_detalhe_celula(
        self,
        escala: Escala,
        validacao: ResultadoValidacao,
        prof_id: str,
        dia: date,
    ) -> None:
        prof = next((p for p in escala.profissionais if p.id == prof_id), None)
        if prof is None:
            return
        at = escala.obter_atribuicao(prof_id, dia)
        j = validacao.jornadas.get(prof_id)
        desc_list = validacao.descansos.get(prof_id, [])
        desc_dia = next((d for d in desc_list if d.data_turno_seguinte == dia), None)

        linhas = [f"<b>{prof.codigo} — {prof.nome}</b> ({dia.strftime('%d/%m/%Y')})"]
        if at is None:
            linhas.append("Bloco: <i>Célula vazia (não avaliada)</i>")
        elif at.tipo_bloco == TipoBloco.TURNO and at.hora_inicio_min is not None:
            fim = (at.hora_inicio_min + at.duracao_presenca_min) % 1440
            linhas.append(
                f"Turno: <b>{at.rotulo}</b> ({min_relogio_para_hm(at.hora_inicio_min)}–{min_relogio_para_hm(fim)}) • "
                f"Efetiva: <b>{formatar_duracao(at.jornada_efetiva_min)}</b>"
            )
            if at.intervalos:
                iv = at.intervalos[0]
                iv_i = (at.hora_inicio_min + iv.inicio_offset_min) % 1440
                linhas.append(f"Intervalo: {min_relogio_para_hm(iv_i)} ({iv.duracao_min}m, {'gozado' if iv.gozado else 'indenizado'})")
        else:
            linhas.append(f"Bloco: <b>{at.rotulo or at.tipo_bloco.value}</b>")

        if j:
            linhas.append(
                f"Ciclo: média <b>{formatar_duracao(int(round(j.media_semanal_efetiva_min)))}/sem</b> • "
                f"Máx. consec.: {j.max_dias_consecutivos}d • Dom.: {j.domingos_trabalhados}/{j.total_domingos_ciclo}"
            )
        if desc_dia:
            cor_d = PALETA["verde"] if desc_dia.conforme else PALETA["vermelho"]
            linhas.append(
                f"<span style='color:{cor_d};'>Descanso anterior: {desc_dia.horas_descanso:.1f}h "
                f"(mín. {desc_dia.minimo_exigido_horas:.0f}h)</span>"
            )
        self.lbl_celula_info.setText("<br>".join(linhas))

    def _on_alerta_clicado(self, item: QListWidgetItem) -> None:
        dados = item.data(Qt.ItemDataRole.UserRole)
        if dados and dados[0] and dados[1]:
            self.alerta_clicado.emit(dados[0], dados[1])
