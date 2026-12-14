"""Painel direito limpo: resumo de qualidade, célula selecionada e alertas agrupados sem poluição."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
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
    """Painel lateral direito leve e escaneável com nota 0–100, composição e alertas objetivos."""

    alerta_clicado = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(265)
        self.setMaximumWidth(310)

        self._alertas_atuais: list[AlertaValidacao] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Nota e selo
        topo_n = QHBoxLayout()
        self.lbl_nota_num = QLabel("—")
        self.lbl_nota_num.setStyleSheet(f"font-size: 30px; font-weight: 800; color: {PALETA['text_primary']};")
        topo_n.addWidget(self.lbl_nota_num)

        box_selo = QVBoxLayout()
        box_selo.setSpacing(2)
        self.lbl_selo = QLabel("Não avaliado")
        self.lbl_selo.setStyleSheet("font-weight: 700; font-size: 11.5px; padding: 3px 8px; border-radius: 6px;")
        self.lbl_resumo_alertas = QLabel("0 erros • 0 pendências")
        self.lbl_resumo_alertas.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px;")
        box_selo.addWidget(self.lbl_selo)
        box_selo.addWidget(self.lbl_resumo_alertas)
        topo_n.addLayout(box_selo, 1)
        root.addLayout(topo_n)

        self.bar_nota = QProgressBar()
        self.bar_nota.setRange(0, 100)
        self.bar_nota.setTextVisible(False)
        self.bar_nota.setFixedHeight(6)
        root.addWidget(self.bar_nota)

        # Banner de feedback (só ganha destaque quando há ação/erro)
        self.box_feedback = QFrame()
        self.box_feedback.setObjectName("CardInner")
        lay_fb = QVBoxLayout(self.box_feedback)
        lay_fb.setContentsMargins(9, 7, 9, 7)
        lay_fb.setSpacing(2)
        self.lbl_fb_titulo = QLabel("Arraste blocos para montar")
        self.lbl_fb_titulo.setWordWrap(True)
        self.lbl_fb_titulo.setStyleSheet(f"color: {PALETA['text_secondary']}; font-weight: 600; font-size: 11.5px;")
        self.lbl_fb_alt = QLabel("")
        self.lbl_fb_alt.setWordWrap(True)
        self.lbl_fb_alt.setVisible(False)
        self.lbl_fb_alt.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px;")
        lay_fb.addWidget(self.lbl_fb_titulo)
        lay_fb.addWidget(self.lbl_fb_alt)
        root.addWidget(self.box_feedback)

        # Dimensões da pontuação (compactas)
        lbl_dim = QLabel("Indicadores")
        lbl_dim.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700;")
        root.addWidget(lbl_dim)

        scroll_dim = QScrollArea()
        scroll_dim.setWidgetResizable(True)
        scroll_dim.setMaximumHeight(165)
        w_dim = QWidget()
        self._lay_dims = QVBoxLayout(w_dim)
        self._lay_dims.setContentsMargins(0, 0, 4, 0)
        self._lay_dims.setSpacing(5)
        scroll_dim.setWidget(w_dim)
        root.addWidget(scroll_dim)

        # Detalhe da célula selecionada
        self.box_celula = QFrame()
        self.box_celula.setObjectName("CardInner")
        lay_c = QVBoxLayout(self.box_celula)
        lay_c.setContentsMargins(9, 7, 9, 7)
        lay_c.setSpacing(2)
        lbl_ch = QLabel("Célula selecionada")
        lbl_ch.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 10.5px; font-weight: 700;")
        self.lbl_celula_info = QLabel("Clique em uma célula para ver detalhes.")
        self.lbl_celula_info.setWordWrap(True)
        self.lbl_celula_info.setStyleSheet("font-size: 11.5px;")
        lay_c.addWidget(lbl_ch)
        lay_c.addWidget(self.lbl_celula_info)
        root.addWidget(self.box_celula)

        # Alertas (por padrão foca no que importa: erros e pendências; feriados agrupados!)
        hdr_al = QHBoxLayout()
        lbl_al = QLabel("Alertas")
        lbl_al.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700;")
        hdr_al.addWidget(lbl_al)
        hdr_al.addStretch(1)
        self.cmb_filtro_alerta = QComboBox()
        self.cmb_filtro_alerta.addItems(["Relevantes", "Críticos", "Condicionais", "Todos (incl. feriados)"])
        self.cmb_filtro_alerta.setFixedHeight(24)
        self.cmb_filtro_alerta.currentIndexChanged.connect(self._renderizar_lista_alertas)
        hdr_al.addWidget(self.cmb_filtro_alerta)
        root.addLayout(hdr_al)

        self.lista_alertas = QListWidget()
        self.lista_alertas.setWordWrap(True)
        self.lista_alertas.itemClicked.connect(self._on_alerta_clicado)
        root.addWidget(self.lista_alertas, 1)

        self.lbl_aviso_jur = QLabel()
        self.lbl_aviso_jur.setWordWrap(True)
        self.lbl_aviso_jur.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 10px;")
        root.addWidget(self.lbl_aviso_jur)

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
        self.lbl_selo.setText(f"{glyph} {pontuacao.selo_conformidade.title()}")
        self.lbl_selo.setStyleSheet(
            f"background-color: {bg}; color: {cor}; font-weight: 700; font-size: 11.5px; padding: 3px 9px; border-radius: 6px;"
        )
        self.lbl_resumo_alertas.setText(
            f"{validacao.total_vermelhos} crítico(s) • {validacao.total_amarelos} condicional(is)"
        )
        self.bar_nota.setValue(int(round(pontuacao.nota_final)))
        self.bar_nota.setStyleSheet(f"QProgressBar::chunk {{ background-color: {cor}; border-radius: 4px; }}")
        self.lbl_aviso_jur.setText("Indicador operacional; não substitui validação jurídica ou sindical.")

        while self._lay_dims.count():
            it = self._lay_dims.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        for dim in pontuacao.dimensoes:
            row = QWidget()
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 1, 0, 1)
            rl.setSpacing(2)

            top = QHBoxLayout()
            lbl_n = QLabel(dim.nome)
            lbl_n.setStyleSheet("font-size: 11px;")
            val_txt = f"{dim.nota:.0f}" if (dim.avaliada and dim.nota is not None) else "—"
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
            pb.setFixedHeight(4)
            pb.setTextVisible(False)
            pb.setValue(int(round(dim.nota)) if (dim.avaliada and dim.nota is not None) else 0)
            if not dim.avaliada:
                pb.setStyleSheet("QProgressBar::chunk { background-color: #CBD5E1; }")
            elif (dim.nota or 0) >= 85:
                pb.setStyleSheet("QProgressBar::chunk { background-color: #22C55E; }")
            elif (dim.nota or 0) >= 65:
                pb.setStyleSheet("QProgressBar::chunk { background-color: #F59E0B; }")
            else:
                pb.setStyleSheet("QProgressBar::chunk { background-color: #EF4444; }")
            row.setToolTip(dim.detalhe)
            rl.addWidget(pb)
            self._lay_dims.addWidget(row)

        self._renderizar_lista_alertas()

    def _renderizar_lista_alertas(self) -> None:
        self.lista_alertas.clear()
        filtro = self.cmb_filtro_alerta.currentIndex()

        criticos = [a for a in self._alertas_atuais if a.nivel == Semaforo.VERMELHO]
        condicionais = [a for a in self._alertas_atuais if a.nivel == Semaforo.AMARELO]
        informativos = [a for a in self._alertas_atuais if a.eh_informativo]

        if filtro == 0:  # Relevantes (agrupa feriados numa única linha limpa!)
            exibir = criticos + condicionais
            if not exibir and not informativos:
                it = QListWidgetItem("✓ Nenhuma irregularidade encontrada.")
                it.setForeground(QColor(PALETA["verde"]))
                self.lista_alertas.addItem(it)
                return
            for al in exibir[:60]:
                self._add_alerta_item(al)
            if not exibir:
                it_ok = QListWidgetItem("✓ Sem irregularidades nas regras ativas.")
                it_ok.setForeground(QColor(PALETA["verde"]))
                self.lista_alertas.addItem(it_ok)
            if informativos:
                it_fer = QListWidgetItem(
                    f"ℹ {len(informativos)} plantão(ões) em feriados no ciclo (filtre 'Todos' para detalhar)."
                )
                it_fer.setForeground(QColor(PALETA["text_secondary"]))
                self.lista_alertas.addItem(it_fer)
            return

        if filtro == 1:
            lista = criticos
        elif filtro == 2:
            lista = condicionais
        else:
            lista = self._alertas_atuais

        if not lista:
            it = QListWidgetItem("Nenhum alerta neste filtro.")
            it.setForeground(QColor(PALETA["text_secondary"]))
            self.lista_alertas.addItem(it)
            return

        for al in lista[:100]:
            self._add_alerta_item(al)

    def _add_alerta_item(self, al: AlertaValidacao) -> None:
        cor, _, glyph, _ = SEMAFORO_VISUAL[al.nivel]
        prefixo = f"{glyph} {al.profissional_codigo or 'Geral'}"
        if al.data:
            prefixo += f" ({al.data.strftime('%d/%m')})"
        it = QListWidgetItem(f"{prefixo} — {al.titulo}\n{al.mensagem}")
        it.setData(Qt.ItemDataRole.UserRole, (al.profissional_id, al.data))
        it.setForeground(QColor(cor if not al.eh_informativo else PALETA["text_secondary"]))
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

        linhas = [f"<b>{prof.codigo} — {prof.nome}</b> ({dia.strftime('%d/%m')})"]
        if at is None:
            linhas.append("Célula vazia")
        elif at.tipo_bloco == TipoBloco.TURNO and at.hora_inicio_min is not None:
            fim = (at.hora_inicio_min + at.duracao_presenca_min) % 1440
            linhas.append(
                f"{min_relogio_para_hm(at.hora_inicio_min)}–{min_relogio_para_hm(fim)} "
                f"({formatar_duracao(at.jornada_efetiva_min)} efet.)"
            )
        else:
            linhas.append(f"Bloco: {at.rotulo or at.tipo_bloco.value}")

        if j:
            linhas.append(
                f"Média: {formatar_duracao(int(round(j.media_semanal_efetiva_min)))}/sem • Dom: {j.domingos_trabalhados}/{j.total_domingos_ciclo}"
            )
        if desc_dia:
            cor_d = PALETA["verde"] if desc_dia.conforme else PALETA["vermelho"]
            linhas.append(f"<span style='color:{cor_d};'>Descanso: {desc_dia.horas_descanso:.1f}h (mín {desc_dia.minimo_exigido_horas:.0f}h)</span>")
        self.lbl_celula_info.setText("<br>".join(linhas))

    def _on_alerta_clicado(self, item: QListWidgetItem) -> None:
        dados = item.data(Qt.ItemDataRole.UserRole)
        if dados and dados[0] and dados[1]:
            self.alerta_clicado.emit(dados[0], dados[1])
