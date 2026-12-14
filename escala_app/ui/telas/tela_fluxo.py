"""Módulo FLUXO E RELATÓRIOS: Fluxo do Dia, Rodízio Animado, Justiça, Simulador 'E Se?', Gerador Automático e Exportação."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from escala_app.config import DIAS_SEMANA
from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.cobertura import calcular_fluxo_dia
from escala_app.dominio.modelos import Escala, Semaforo, TipoBloco
from escala_app.dominio.otimizacao import ParametrosGeracao, ResultadoGeracao
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import datas_da_escala, formatar_duracao
from escala_app.dominio.validacao import validar_escala
from escala_app.servicos.exportar_excel import exportar_escala_excel
from escala_app.servicos.exportar_pdf import exportar_escala_pdf
from escala_app.servicos.gerar_rodizio import gerar_rodizio
from escala_app.servicos.simulador import (
    ResultadoSimulacao,
    simular_aumento_demanda,
    simular_deslocamento_entrada,
    simular_falta,
    simular_ferias,
    simular_transferencia_folga,
    simular_troca_turno,
)
from escala_app.servicos.versionamento import restaurar_versao
from escala_app.ui.componentes.dialogos import DialogoHistoricoVersoes
from escala_app.ui.graficos.graficos_mpl import GraficoFluxoDiaCanvas, GraficoJusticaCanvas
from escala_app.ui.temas.escuro import PALETA, SEMAFORO_VISUAL


class TelaFluxoRelatorios(QWidget):
    """Tela unificada de análises, animação do rodízio, simulação 'E Se?', geração automática e exportação."""

    aplicar_escala_no_editor = Signal(Escala)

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

        # Estado da animação do rodízio
        self._timer_rodizio = QTimer(self)
        self._timer_rodizio.timeout.connect(self._avancar_semana_rodizio)
        self._semana_anim = 0

        # Estado da simulação atual e geração automática
        self._ultima_simulacao: ResultadoSimulacao | None = None
        self._ultima_geracao: ResultadoGeracao | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        tit = QLabel("FLUXO, SIMULAÇÃO, RODÍZIO AUTOMÁTICO E RELATÓRIOS")
        tit.setStyleSheet("font-size: 16px; font-weight: 800; color: #FFFFFF;")
        hdr.addWidget(tit)
        hdr.addStretch(1)
        self.lbl_escala_ativa = QLabel("")
        self.lbl_escala_ativa.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 12px;")
        hdr.addWidget(self.lbl_escala_ativa)
        root.addLayout(hdr)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._montar_aba_fluxo_dia()
        self._montar_aba_rodizio_animado()
        self._montar_aba_justica()
        self._montar_aba_simulador()
        self._montar_aba_gerador_auto()
        self._montar_aba_exportacao()

    # =========================================================================
    # ABA 1: FLUXO DO DIA (05h–21h)
    # =========================================================================
    def _montar_aba_fluxo_dia(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Selecionar dia da escala:"))
        self.cmb_dia_fluxo = QComboBox()
        self.cmb_dia_fluxo.setMinimumWidth(220)
        self.cmb_dia_fluxo.currentIndexChanged.connect(self._atualizar_fluxo_dia)
        bar.addWidget(self.cmb_dia_fluxo)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.canvas_fluxo = GraficoFluxoDiaCanvas(w)
        self.canvas_fluxo.setMinimumHeight(250)
        lay.addWidget(self.canvas_fluxo)

        self.tbl_fluxo = QTableWidget(0, 8)
        self.tbl_fluxo.setHorizontalHeaderLabels([
            "Horário", "Trabalhando", "Intervalo", "Demanda", "Situação",
            "Entrando", "Saindo", "Em Intervalo (Nomes)",
        ])
        self.tbl_fluxo.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_fluxo, 1)

        self.tabs.addTab(w, "⏱ Fluxo do Dia (05h–21h)")

    def _atualizar_fluxo_dia(self) -> None:
        if self.escala is None:
            return
        dia = self.cmb_dia_fluxo.currentData()
        if not isinstance(dia, date):
            return
        fluxo = calcular_fluxo_dia(self.escala, dia)
        self.canvas_fluxo.plotar(fluxo)

        horas = list(range(fluxo.hora_inicio, fluxo.hora_fim))
        self.tbl_fluxo.setRowCount(len(horas))
        for r, h in enumerate(horas):
            dem = fluxo.demanda_por_hora[h]
            sit = fluxo.situacao_por_hora[h].value.replace("_", " ").title()
            vals = [
                f"{h:02d}h–{h+1:02d}h",
                f"{fluxo.trabalhando_por_hora[h]:.1f}",
                f"{fluxo.em_intervalo_por_hora[h]:.1f}",
                str(dem) if dem is not None else "Não def.",
                sit,
                ", ".join(fluxo.quem_entra_por_hora[h]) or "—",
                ", ".join(fluxo.quem_sai_por_hora[h]) or "—",
                ", ".join(fluxo.quem_intervalo_por_hora[h]) or "—",
            ]
            for c, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if c == 4 and fluxo.situacao_por_hora[h].value == "abaixo":
                    it.setForeground(QColor("#EF4444"))
                self.tbl_fluxo.setItem(r, c, it)
        self.tbl_fluxo.resizeColumnsToContents()

    # =========================================================================
    # ABA 2: FLUXO DO RODÍZIO (ANIMADO)
    # =========================================================================
    def _montar_aba_rodizio_animado(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        ctrl = QHBoxLayout()
        self.btn_rod_prev = QPushButton("⏮ Retroceder")
        self.btn_rod_prev.clicked.connect(self._retroceder_semana_rodizio)
        ctrl.addWidget(self.btn_rod_prev)

        self.btn_rod_play = QPushButton("▶ Reproduzir Ciclo")
        self.btn_rod_play.setObjectName("PrimaryButton")
        self.btn_rod_play.clicked.connect(self._alternar_play_rodizio)
        ctrl.addWidget(self.btn_rod_play)

        self.btn_rod_next = QPushButton("Avançar ⏭")
        self.btn_rod_next.clicked.connect(self._avancar_semana_rodizio)
        ctrl.addWidget(self.btn_rod_next)

        ctrl.addSpacing(12)
        ctrl.addWidget(QLabel("Velocidade:"))
        self.cmb_vel_rod = QComboBox()
        self.cmb_vel_rod.addItem("0.5x (Lento)", 1800)
        self.cmb_vel_rod.addItem("1x (Normal)", 1000)
        self.cmb_vel_rod.addItem("2x (Rápido)", 500)
        self.cmb_vel_rod.setCurrentIndex(1)
        self.cmb_vel_rod.currentIndexChanged.connect(self._atualizar_vel_rodizio)
        ctrl.addWidget(self.cmb_vel_rod)

        ctrl.addSpacing(12)
        ctrl.addWidget(QLabel("Destacar técnica:"))
        self.cmb_tec_rod = QComboBox()
        self.cmb_tec_rod.setMinimumWidth(160)
        self.cmb_tec_rod.currentIndexChanged.connect(self._renderizar_semana_rodizio)
        ctrl.addWidget(self.cmb_tec_rod)

        ctrl.addStretch(1)
        self.lbl_sem_rod = QLabel("Semana 1/1")
        self.lbl_sem_rod.setStyleSheet("font-size: 13px; font-weight: 800; color: #C4B5FD;")
        ctrl.addWidget(self.lbl_sem_rod)
        lay.addLayout(ctrl)

        self.tbl_rodizio = QTableWidget(0, 10)
        self.tbl_rodizio.setHorizontalHeaderLabels(["Téc", "Nome", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom", "Domingos acum."])
        self.tbl_rodizio.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_rodizio, 1)

        self.tabs.addTab(w, "🔄 Fluxo do Rodízio (Animado)")

    def _alternar_play_rodizio(self) -> None:
        if self._timer_rodizio.isActive():
            self._timer_rodizio.stop()
            self.btn_rod_play.setText("▶ Reproduzir Ciclo")
        else:
            ms = int(self.cmb_vel_rod.currentData() or 1000)
            self._timer_rodizio.start(ms)
            self.btn_rod_play.setText("⏸ Pausar")

    def _atualizar_vel_rodizio(self) -> None:
        if self._timer_rodizio.isActive():
            self._timer_rodizio.setInterval(int(self.cmb_vel_rod.currentData() or 1000))

    def _avancar_semana_rodizio(self) -> None:
        if self.escala is None or self.escala.num_semanas <= 0:
            return
        self._semana_anim = (self._semana_anim + 1) % self.escala.num_semanas
        self._renderizar_semana_rodizio()

    def _retroceder_semana_rodizio(self) -> None:
        if self.escala is None or self.escala.num_semanas <= 0:
            return
        self._semana_anim = (self._semana_anim - 1) % self.escala.num_semanas
        self._renderizar_semana_rodizio()

    def _renderizar_semana_rodizio(self) -> None:
        if self.escala is None:
            return
        s = max(0, min(self._semana_anim, self.escala.num_semanas - 1))
        d0 = self.escala.data_inicio + timedelta(days=s * 7)
        d6 = d0 + timedelta(days=6)
        self.lbl_sem_rod.setText(f"Semana {s + 1}/{self.escala.num_semanas} ({d0.strftime('%d/%m')}–{d6.strftime('%d/%m')})")

        mapa = self.escala.mapa_atribuicoes()
        destaque_id = self.cmb_tec_rod.currentData()
        self.tbl_rodizio.setRowCount(len(self.escala.profissionais))

        for r, p in enumerate(self.escala.profissionais):
            eh_dest = destaque_id == p.id
            self.tbl_rodizio.setItem(r, 0, QTableWidgetItem(f"★ {p.codigo}" if eh_dest else p.codigo))
            self.tbl_rodizio.setItem(r, 1, QTableWidgetItem(p.nome))
            for wd in range(7):
                dia = d0 + timedelta(days=wd)
                at = mapa.get((p.id, dia))
                it = QTableWidgetItem(at.rotulo if at else "—")
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if at:
                    if at.tipo_bloco == TipoBloco.TURNO:
                        cor = QColor(at.cor_hex)
                        cor.setAlpha(185 if eh_dest else 110)
                    else:
                        cor = QColor("#F59E0B" if eh_dest else "#2E3342")
                        cor.setAlpha(120 if eh_dest else 180)
                    it.setBackground(cor)
                self.tbl_rodizio.setItem(r, wd + 2, it)

            # Domingos acumulados até a semana `s`
            dom_acum = sum(
                1 for ss in range(s + 1)
                if (p.id, self.escala.data_inicio + timedelta(days=ss * 7 + 6)) in mapa
                and mapa[(p.id, self.escala.data_inicio + timedelta(days=ss * 7 + 6))].tipo_bloco == TipoBloco.TURNO
            )
            it_d = QTableWidgetItem(f"{dom_acum}/{s + 1}")
            it_d.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_rodizio.setItem(r, 9, it_d)

    # =========================================================================
    # ABA 3: JUSTIÇA NA DISTRIBUIÇÃO
    # =========================================================================
    def _montar_aba_justica(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Critério do gráfico:"))
        self.cmb_just_metrica = QComboBox()
        self.cmb_just_metrica.addItem("Domingos trabalhados", "domingos")
        self.cmb_just_metrica.addItem("Folgas recebidas", "folgas")
        self.cmb_just_metrica.addItem("Total de horas efetivas", "horas")
        self.cmb_just_metrica.addItem("Finais de semana (Sáb+Dom)", "fds")
        self.cmb_just_metrica.addItem("Feriados trabalhados", "feriados")
        self.cmb_just_metrica.currentIndexChanged.connect(self._atualizar_justica)
        bar.addWidget(self.cmb_just_metrica)

        self.chk_just_ignorar_aus = QCheckBox("Sinalizar técnicas com férias/afastamentos")
        self.chk_just_ignorar_aus.setChecked(True)
        self.chk_just_ignorar_aus.toggled.connect(self._atualizar_justica)
        bar.addWidget(self.chk_just_ignorar_aus)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.canvas_justica = GraficoJusticaCanvas(w)
        self.canvas_justica.setMinimumHeight(250)
        lay.addWidget(self.canvas_justica)

        self.tbl_justica = QTableWidget(0, 9)
        self.tbl_justica.setHorizontalHeaderLabels([
            "Cód", "Profissional", "Horas Ciclo", "Dif. Média (%)",
            "Folgas", "Domingos", "FDS (S+D)", "Feriados", "Observação / Restrições",
        ])
        self.tbl_justica.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_justica, 1)

        self.tabs.addTab(w, "⚖ Justiça na Distribuição")

    def _atualizar_justica(self) -> None:
        if self.escala is None:
            return
        val = validar_escala(self.escala, self.regras)
        jornadas = [val.jornadas[p.id] for p in self.escala.profissionais if p.id in val.jornadas]
        self.canvas_justica.plotar(jornadas, metrica=str(self.cmb_just_metrica.currentData()))

        if not jornadas:
            return
        media_h = sum(j.total_horas_efetivas_min for j in jornadas) / len(jornadas)
        self.tbl_justica.setRowCount(len(jornadas))
        for r, j in enumerate(jornadas):
            dif_min = j.total_horas_efetivas_min - media_h
            pct = (dif_min / media_h * 100.0) if media_h > 0 else 0.0
            aus = sum(s.dias_ausencia for s in j.semanas)
            obs = f"{aus} dia(s) de férias/afastamento no período" if (aus > 0 and self.chk_just_ignorar_aus.isChecked()) else "Sem ausências registradas"
            vals = [
                j.codigo,
                j.nome,
                formatar_duracao(j.total_horas_efetivas_min),
                f"{dif_min / 60.0:+.1f}h ({pct:+.1f}%)",
                str(j.total_dias_folga),
                f"{j.domingos_trabalhados}/{j.total_domingos_ciclo}",
                str(j.sabados_trabalhados + j.domingos_trabalhados),
                str(j.feriados_trabalhados),
                obs,
            ]
            for c, t in enumerate(vals):
                self.tbl_justica.setItem(r, c, QTableWidgetItem(t))
        self.tbl_justica.resizeColumnsToContents()

    # =========================================================================
    # ABA 4: SIMULADOR "E SE?"
    # =========================================================================
    def _montar_aba_simulador(self) -> None:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)

        # Painel esquerdo: configuração da simulação
        esq = QFrame()
        esq.setObjectName("Card")
        esq.setMaximumWidth(350)
        le = QVBoxLayout(esq)
        le.setContentsMargins(12, 12, 12, 12)
        le.setSpacing(8)

        lbl_t = QLabel("TESTAR CENÁRIO 'E SE?'")
        lbl_t.setStyleSheet("font-size: 13px; font-weight: 800; color: #FFFFFF;")
        le.addWidget(lbl_t)

        form = QFormLayout()
        self.cmb_tipo_sim = QComboBox()
        self.cmb_tipo_sim.addItem("Falta imprevista de uma técnica", "falta")
        self.cmb_tipo_sim.addItem("Férias de 1 ou 2 técnicas (período)", "ferias")
        self.cmb_tipo_sim.addItem("Troca de turno de uma técnica", "troca_turno")
        self.cmb_tipo_sim.addItem("Mudança no horário de entrada (±min)", "entrada")
        self.cmb_tipo_sim.addItem("Aumento da demanda mínima", "demanda")
        self.cmb_tipo_sim.addItem("Transferência de folga", "folga")
        self.cmb_tipo_sim.currentIndexChanged.connect(self._ajustar_campos_simulador)
        form.addRow("Cenário:", self.cmb_tipo_sim)

        self.cmb_sim_prof1 = QComboBox()
        form.addRow("Profissional 1:", self.cmb_sim_prof1)

        self.cmb_sim_prof2 = QComboBox()
        form.addRow("Profissional 2 (férias):", self.cmb_sim_prof2)

        self.cmb_sim_data1 = QComboBox()
        form.addRow("Data / Início:", self.cmb_sim_data1)

        self.cmb_sim_data2 = QComboBox()
        form.addRow("Data Fim / Destino:", self.cmb_sim_data2)

        self.cmb_sim_turno = QComboBox()
        form.addRow("Novo turno:", self.cmb_sim_turno)

        self.spn_sim_num = QSpinBox()
        self.spn_sim_num.setRange(-120, 120)
        self.spn_sim_num.setSingleStep(15)
        self.spn_sim_num.setValue(30)
        form.addRow("Delta (min ou +prof):", self.spn_sim_num)

        le.addLayout(form)

        btn_exec = QPushButton("⚡ Executar Simulação")
        btn_exec.setObjectName("PrimaryButton")
        btn_exec.clicked.connect(self._executar_simulacao)
        le.addWidget(btn_exec)

        # Ações sobre o cenário simulado
        bar_ac = QHBoxLayout()
        self.btn_sim_desc = QPushButton("Descartar")
        self.btn_sim_desc.clicked.connect(self._descartar_simulacao)
        self.btn_sim_salv = QPushButton("Salvar Cenário")
        self.btn_sim_salv.clicked.connect(self._salvar_simulacao)
        self.btn_sim_apli = QPushButton("Aplicar à Escala")
        self.btn_sim_apli.setObjectName("PrimaryButton")
        self.btn_sim_apli.clicked.connect(self._aplicar_simulacao)
        for b in (self.btn_sim_desc, self.btn_sim_salv, self.btn_sim_apli):
            b.setEnabled(False)
            bar_ac.addWidget(b)
        le.addLayout(bar_ac)

        le.addWidget(QLabel("Cenários salvos no banco:"))
        self.lst_sims_salvas = QListWidget()
        le.addWidget(self.lst_sims_salvas, 1)

        lay.addWidget(esq)

        # Painel direito: Comparação ORIGINAL vs SIMULADO + Sugestões Conformes
        dir_box = QVBoxLayout()
        self.lbl_sim_resumo = QLabel("Configure um cenário à esquerda e clique em 'Executar Simulação'.")
        self.lbl_sim_resumo.setWordWrap(True)
        self.lbl_sim_resumo.setStyleSheet("font-size: 12.5px; font-weight: 700;")
        dir_box.addWidget(self.lbl_sim_resumo)

        self.tbl_sim_comp = QTableWidget(0, 4)
        self.tbl_sim_comp.setHorizontalHeaderLabels(["Indicador", "Escala Original", "Cenário Simulado", "Impacto"])
        self.tbl_sim_comp.horizontalHeader().setStretchLastSection(True)
        self.tbl_sim_comp.setMaximumHeight(220)
        dir_box.addWidget(self.tbl_sim_comp)

        dir_box.addWidget(QLabel("Horários descobertos / queda crítica:"))
        self.txt_sim_descobertos = QTextEdit()
        self.txt_sim_descobertos.setReadOnly(True)
        self.txt_sim_descobertos.setMaximumHeight(105)
        dir_box.addWidget(self.txt_sim_descobertos)

        dir_box.addWidget(QLabel("Sugestões de substituição (estritamente conformes com as regras):"))
        self.tbl_sim_sugs = QTableWidget(0, 4)
        self.tbl_sim_sugs.setHorizontalHeaderLabels(["Técnica", "Ação Sugerida", "Semáforo", "Impacto / Cobertura"])
        self.tbl_sim_sugs.horizontalHeader().setStretchLastSection(True)
        dir_box.addWidget(self.tbl_sim_sugs, 1)

        lay.addLayout(dir_box, 1)
        self._ajustar_campos_simulador()
        self.tabs.addTab(w, "🧪 Simulador 'E Se?'")

    def _ajustar_campos_simulador(self) -> None:
        tipo = self.cmb_tipo_sim.currentData()
        self.cmb_sim_prof1.setEnabled(tipo in ("falta", "ferias", "troca_turno", "folga"))
        self.cmb_sim_prof2.setEnabled(tipo == "ferias")
        self.cmb_sim_data1.setEnabled(tipo in ("falta", "ferias", "folga"))
        self.cmb_sim_data2.setEnabled(tipo in ("ferias", "folga"))
        self.cmb_sim_turno.setEnabled(tipo == "troca_turno")
        self.spn_sim_num.setEnabled(tipo in ("entrada", "demanda"))
        if tipo == "demanda":
            self.spn_sim_num.setRange(1, 15)
            self.spn_sim_num.setSingleStep(1)
            self.spn_sim_num.setValue(2)
        else:
            self.spn_sim_num.setRange(-120, 120)
            self.spn_sim_num.setSingleStep(15)
            self.spn_sim_num.setValue(30)

    def _executar_simulacao(self) -> None:
        if self.escala is None:
            return
        tipo = self.cmb_tipo_sim.currentData()
        p1 = self.cmb_sim_prof1.currentData()
        p2 = self.cmb_sim_prof2.currentData()
        d1 = self.cmb_sim_data1.currentData()
        d2 = self.cmb_sim_data2.currentData()

        if tipo == "falta" and p1 and d1:
            res = simular_falta(self.escala, p1, d1, self.regras)
        elif tipo == "ferias" and p1 and d1 and d2:
            pids = [p1] + ([p2] if p2 and p2 != p1 else [])
            res = simular_ferias(self.escala, pids, min(d1, d2), max(d1, d2), self.regras)
        elif tipo == "troca_turno" and p1:
            tid = self.cmb_sim_turno.currentData()
            turno = next((t for t in self.escala.turnos if t.id == tid), None)
            if turno is None:
                return
            res = simular_troca_turno(self.escala, p1, turno, self.regras)
        elif tipo == "entrada":
            res = simular_deslocamento_entrada(self.escala, self.spn_sim_num.value(), self.regras)
        elif tipo == "demanda":
            res = simular_aumento_demanda(self.escala, self.spn_sim_num.value(), self.regras)
        elif tipo == "folga" and p1 and d1 and d2:
            res = simular_transferencia_folga(self.escala, p1, d1, d2, self.regras)
        else:
            return

        self._ultima_simulacao = res
        for b in (self.btn_sim_desc, self.btn_sim_salv, self.btn_sim_apli):
            b.setEnabled(True)

        self.lbl_sim_resumo.setText(f"Cenário: {res.titulo} — {res.descricao}")
        linhas = [
            ("Semáforo", res.validacao_original.semaforo_geral.value.upper(), res.validacao_simulada.semaforo_geral.value.upper(), "—"),
            ("Nota de Qualidade", f"{res.pontuacao_original.nota_final:.1f}", f"{res.pontuacao_simulada.nota_final:.1f}", f"{res.pontuacao_simulada.nota_final - res.pontuacao_original.nota_final:+.1f}"),
            ("Alertas Críticos", str(res.validacao_original.total_vermelhos), str(res.validacao_simulada.total_vermelhos), f"{res.validacao_simulada.total_vermelhos - res.validacao_original.total_vermelhos:+d}"),
            ("Piso Cobertura 2h (pior dia)", f"{res.cobertura_original.pior_dia_faixa_2h:.1f}", f"{res.cobertura_simulada.pior_dia_faixa_2h:.1f}", f"{res.cobertura_simulada.pior_dia_faixa_2h - res.cobertura_original.pior_dia_faixa_2h:+.1f}"),
            ("Faixas Abaixo da Demanda", str(res.cobertura_original.faixas_abaixo_demanda), str(res.cobertura_simulada.faixas_abaixo_demanda), f"{res.cobertura_simulada.faixas_abaixo_demanda - res.cobertura_original.faixas_abaixo_demanda:+d}"),
        ]
        self.tbl_sim_comp.setRowCount(len(linhas))
        for r, vals in enumerate(linhas):
            for c, txt in enumerate(vals):
                self.tbl_sim_comp.setItem(r, c, QTableWidgetItem(txt))

        self.txt_sim_descobertos.setPlainText(
            "\n".join(res.horarios_descobertos) if res.horarios_descobertos else "Nenhum horário descoberto ou em queda crítica identificado."
        )

        self.tbl_sim_sugs.setRowCount(len(res.sugestoes))
        for r, s in enumerate(res.sugestoes):
            self.tbl_sim_sugs.setItem(r, 0, QTableWidgetItem(f"{s.profissional_codigo} ({s.profissional_nome})"))
            self.tbl_sim_sugs.setItem(r, 1, QTableWidgetItem(s.acao))
            it_s = QTableWidgetItem(s.semaforo_pos_troca.value.upper())
            cor, _, _, _ = SEMAFORO_VISUAL[s.semaforo_pos_troca]
            it_s.setForeground(QColor(cor))
            self.tbl_sim_sugs.setItem(r, 2, it_s)
            self.tbl_sim_sugs.setItem(r, 3, QTableWidgetItem(f"{s.impacto_alteracoes} alt. • {s.melhoria_cobertura}"))
        self.tbl_sim_sugs.resizeColumnsToContents()

    def _descartar_simulacao(self) -> None:
        self._ultima_simulacao = None
        for b in (self.btn_sim_desc, self.btn_sim_salv, self.btn_sim_apli):
            b.setEnabled(False)
        self.lbl_sim_resumo.setText("Simulação descartada. A escala original permanece intacta.")
        self.tbl_sim_comp.setRowCount(0)
        self.tbl_sim_sugs.setRowCount(0)
        self.txt_sim_descobertos.clear()

    def _salvar_simulacao(self) -> None:
        if self._ultima_simulacao is None or self.escala is None:
            return
        self.repo.salvar_simulacao(
            self.escala.id,
            self._ultima_simulacao.titulo,
            self._ultima_simulacao.descricao,
            self._ultima_simulacao.escala_simulada,
            self._ultima_simulacao.resumo_comparacao(),
        )
        self._carregar_simulacoes_salvas()
        QMessageBox.information(self, "Cenário salvo", "Cenário simulado salvo no banco local para comparação futura.")

    def _aplicar_simulacao(self) -> None:
        if self._ultima_simulacao is None or self.escala is None:
            return
        resp = QMessageBox.question(
            self,
            "Aplicar cenário simulado",
            f"Deseja aplicar o cenário '{self._ultima_simulacao.titulo}' sobre a escala atual?\n"
            f"(Uma nova versão será salva preservando a versão anterior.)",
        )
        if resp == QMessageBox.StandardButton.Yes:
            aplicada = self._ultima_simulacao.escala_simulada.clonar(novo_nome=self.escala.nome, manter_id=True)
            aplicada.id = self.escala.id
            aplicada.versao_atual = self.escala.versao_atual
            self.repo.salvar_escala(aplicada, tipo_alteracao="simulacao_aplicada", descricao_versao=self._ultima_simulacao.titulo)
            self.aplicar_escala_no_editor.emit(aplicada)

    def _carregar_simulacoes_salvas(self) -> None:
        self.lst_sims_salvas.clear()
        if self.escala is None:
            return
        for s in self.repo.listar_simulacoes(self.escala.id):
            res = s["resumo_comparacao"]
            it = QListWidgetItem(
                f"{s['nome']} | Nota {res.get('nota_simulada', '—')} | {s['criada_em']}"
            )
            self.lst_sims_salvas.addItem(it)

    # =========================================================================
    # ABA 5: GERADOR AUTOMÁTICO DE RODÍZIOS
    # =========================================================================
    def _montar_aba_gerador_auto(self) -> None:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(12)

        esq = QFrame()
        esq.setObjectName("Card")
        esq.setMaximumWidth(390)
        le = QVBoxLayout(esq)
        le.setContentsMargins(12, 12, 12, 12)
        le.setSpacing(8)

        lbl_g = QLabel("GERAÇÃO AUTOMÁTICA DE RODÍZIO")
        lbl_g.setStyleSheet("font-size: 13px; font-weight: 800; color: #FFFFFF;")
        le.addWidget(lbl_g)

        form = QFormLayout()
        self.txt_gen_nome = QLineEdit("Escala Automática Otimizada")
        form.addRow("Nome da nova escala:", self.txt_gen_nome)

        self.dt_gen_ini = QDateEdit()
        self.dt_gen_ini.setCalendarPopup(True)
        self.dt_gen_ini.setDisplayFormat("dd/MM/yyyy")
        self.dt_gen_ini.setDate(QDate(2026, 12, 21))
        form.addRow("Data de início:", self.dt_gen_ini)

        self.spn_gen_qtd = QSpinBox()
        self.spn_gen_qtd.setRange(2, 100)
        self.spn_gen_qtd.setValue(20)
        form.addRow("Quantidade de profissionais:", self.spn_gen_qtd)

        self.spn_gen_sem = QSpinBox()
        self.spn_gen_sem.setRange(1, 28)
        self.spn_gen_sem.setValue(7)
        form.addRow("Duração do ciclo (semanas):", self.spn_gen_sem)

        self.spn_gen_folgas = QSpinBox()
        self.spn_gen_folgas.setRange(1, 4)
        self.spn_gen_folgas.setValue(2)
        form.addRow("Folgas por semana:", self.spn_gen_folgas)

        self.cmb_gen_freq = QComboBox()
        self.cmb_gen_freq.addItem("Rodízio semanal (ciclo justo de 7 sem.)", 1)
        self.cmb_gen_freq.addItem("Rodízio mensal (a cada 4 semanas)", 4)
        self.cmb_gen_freq.addItem("Folgas fixas (sem rotação)", 0)
        form.addRow("Frequência do rodízio:", self.cmb_gen_freq)

        self.cmb_gen_reg = QComboBox()
        self.cmb_gen_reg.addItems(["5x2", "12x36"])
        form.addRow("Regime:", self.cmb_gen_reg)

        self.chk_gen_demanda = QCheckBox("Aplicar demanda mínima configurada na escala atual")
        self.chk_gen_demanda.setChecked(True)
        form.addRow("", self.chk_gen_demanda)

        le.addLayout(form)

        le.addWidget(QLabel("Turnos disponíveis para o algoritmo (marque os desejados):"))
        self.lst_gen_turnos = QListWidget()
        self.lst_gen_turnos.setMaximumHeight(150)
        le.addWidget(self.lst_gen_turnos)

        btn_gerar = QPushButton("🚀 Gerar Rodízio Otimizado")
        btn_gerar.setObjectName("PrimaryButton")
        btn_gerar.clicked.connect(self._executar_gerador)
        le.addWidget(btn_gerar)

        self.btn_abrir_gerada = QPushButton("Abrir Escala Gerada no Editor")
        self.btn_abrir_gerada.setEnabled(False)
        self.btn_abrir_gerada.clicked.connect(self._abrir_escala_gerada)
        le.addWidget(self.btn_abrir_gerada)

        lay.addWidget(esq)

        self.txt_gen_diag = QTextEdit()
        self.txt_gen_diag.setReadOnly(True)
        self.txt_gen_diag.setPlaceholderText(
            "O diagnóstico do otimizador (restrições obrigatórias, condicionais, preferências, "
            "cobertura e distribuição de domingos) aparecerá aqui."
        )
        lay.addWidget(self.txt_gen_diag, 1)

        self.tabs.addTab(w, "🤖 Gerador Automático")

    def _executar_gerador(self) -> None:
        turnos_sel = []
        todos_turnos = {t.id: t for t in self.repo.listar_turnos()}
        for i in range(self.lst_gen_turnos.count()):
            it = self.lst_gen_turnos.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                tid = it.data(Qt.ItemDataRole.UserRole)
                if tid in todos_turnos:
                    turnos_sel.append(todos_turnos[tid])

        profs_db = self.repo.listar_profissionais(somente_ativos=True)
        qtd = self.spn_gen_qtd.value()
        profs = profs_db[:qtd]
        if len(profs) < qtd:
            from escala_app.dominio.modelos import Profissional, novo_id
            for idx in range(len(profs) + 1, qtd + 1):
                profs.append(Profissional(novo_id("prof_"), f"T{idx:02d}", f"Técnica {idx:02d}"))

        qd = self.dt_gen_ini.date()
        params = ParametrosGeracao(
            nome_escala=self.txt_gen_nome.text().strip() or "Escala Automática",
            data_inicio=date(qd.year(), qd.month(), qd.day()),
            profissionais=profs,
            turnos=turnos_sel,
            num_semanas=self.spn_gen_sem.value(),
            folgas_por_semana=self.spn_gen_folgas.value(),
            frequencia_rodizio_semanas=int(self.cmb_gen_freq.currentData()),
            regime=self.cmb_gen_reg.currentText(),
            demanda=list(self.escala.demanda) if (self.escala and self.chk_gen_demanda.isChecked()) else [],
        )
        res = gerar_rodizio(params, self.regras)
        self._ultima_geracao = res
        self.btn_abrir_gerada.setEnabled(res.sucesso and res.escala is not None)

        linhas = [
            f"RESULTADO: {'VIÁVEL ✓' if res.sucesso else 'INVIÁVEL ✕'}",
            res.mensagem,
            "",
        ]
        if res.restricoes_obrigatorias_impeditivas:
            linhas.append("=== RESTRIÇÕES OBRIGATÓRIAS IMPEDITIVAS ===")
            for m in res.restricoes_obrigatorias_impeditivas:
                linhas.append(f"• {m}")
            linhas.append("")
        if res.restricoes_condicionais:
            linhas.append("=== RESTRIÇÕES CONDICIONAIS (PENDÊNCIAS DOCUMENTAIS) ===")
            for m in res.restricoes_condicionais:
                linhas.append(f"• {m}")
            linhas.append("")
        if res.preferencias_flexibilizadas:
            linhas.append("=== PREFERÊNCIAS / OBSERVAÇÕES DE COBERTURA ===")
            for m in res.preferencias_flexibilizadas:
                linhas.append(f"• {m}")
            linhas.append("")

        if res.sucesso and res.escala is not None:
            val = validar_escala(res.escala, self.regras)
            doms = [j.domingos_trabalhados for j in val.jornadas.values()]
            linhas.append(f"Domingos trabalhados no ciclo: mín {min(doms)} / máx {max(doms)}")
            linhas.append(f"Máximo de dias consecutivos na equipe: {max(j.max_dias_consecutivos for j in val.jornadas.values())}")
        self.txt_gen_diag.setPlainText("\n".join(linhas))

    def _abrir_escala_gerada(self) -> None:
        if self._ultima_geracao and self._ultima_geracao.escala is not None:
            esc = self._ultima_geracao.escala
            self.repo.salvar_escala(esc, tipo_alteracao="geracao_automatica", descricao_versao="Escala criada pelo gerador automático")
            self.aplicar_escala_no_editor.emit(esc)

    # =========================================================================
    # ABA 6: EXPORTAÇÃO PDF / EXCEL E VERSÕES
    # =========================================================================
    def _montar_aba_exportacao(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        card_exp = QFrame()
        card_exp.setObjectName("Card")
        ce = QVBoxLayout(card_exp)
        ce.setContentsMargins(16, 16, 16, 16)
        ce.setSpacing(10)

        lbl_e = QLabel("EXPORTAÇÃO PROFISSIONAL (OFFLINE)")
        lbl_e.setStyleSheet("font-size: 14px; font-weight: 800;")
        ce.addWidget(lbl_e)

        btns = QHBoxLayout()
        btn_pdf = QPushButton("📄 Exportar PDF (A4 Paisagem)")
        btn_pdf.setObjectName("PrimaryButton")
        btn_pdf.setMinimumHeight(42)
        btn_pdf.clicked.connect(self._exportar_pdf)
        btns.addWidget(btn_pdf)

        btn_xlsx = QPushButton("📊 Exportar Excel Editável (.xlsx — 10 Abas)")
        btn_xlsx.setObjectName("PrimaryButton")
        btn_xlsx.setMinimumHeight(42)
        btn_xlsx.clicked.connect(self._exportar_excel)
        btns.addWidget(btn_xlsx)

        btn_hist = QPushButton("🕘 Abrir Histórico e Comparador de Versões")
        btn_hist.setMinimumHeight(42)
        btn_hist.clicked.connect(self._abrir_versoes)
        btns.addWidget(btn_hist)
        ce.addLayout(btns)

        self.lbl_exp_status = QLabel("Selecione o formato desejado para gerar o relatório da escala ativa.")
        self.lbl_exp_status.setStyleSheet(f"color: {PALETA['text_secondary']};")
        ce.addWidget(self.lbl_exp_status)
        lay.addWidget(card_exp)
        lay.addStretch(1)

        self.tabs.addTab(w, "📤 Exportação e Versões")

    def _exportar_pdf(self) -> None:
        if self.escala is None:
            return
        sugestao = f"{self.escala.nome.replace(' ', '_')}_v{self.escala.versao_atual}.pdf"
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar PDF da Escala", sugestao, "PDF (*.pdf)")
        if not caminho:
            return
        out = exportar_escala_pdf(self.escala, self.regras, Path(caminho))
        self.lbl_exp_status.setText(f"✓ PDF gerado com sucesso em: {out}")
        QMessageBox.information(self, "PDF exportado", f"Arquivo gerado com sucesso:\n{out}")

    def _exportar_excel(self) -> None:
        if self.escala is None:
            return
        sugestao = f"{self.escala.nome.replace(' ', '_')}_v{self.escala.versao_atual}.xlsx"
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar Excel da Escala", sugestao, "Excel (*.xlsx)")
        if not caminho:
            return
        out = exportar_escala_excel(self.escala, self.regras, Path(caminho))
        self.lbl_exp_status.setText(f"✓ Excel editável (10 abas) gerado em: {out}")
        QMessageBox.information(self, "Excel exportado", f"Arquivo editável (10 abas) gerado:\n{out}")

    def _abrir_versoes(self) -> None:
        if self.escala is None:
            return
        dlg = DialogoHistoricoVersoes(self.repo, self.escala, self)
        if dlg.exec() == DialogoHistoricoVersoes.DialogCode.Accepted and dlg.versao_restaurada is not None:
            rest = restaurar_versao(self.repo, self.escala.id, dlg.versao_restaurada)
            self.aplicar_escala_no_editor.emit(rest)

    # =========================================================================
    # ATUALIZAÇÃO GLOBAL DA TELA QUANDO A ESCALA OU REGRAS MUDAM
    # =========================================================================
    def carregar_escala(self, escala: Escala) -> None:
        self.escala = escala
        self._semana_anim = 0
        self.lbl_escala_ativa.setText(
            f"Escala ativa: {escala.nome} (v{escala.versao_atual} • {escala.num_semanas} sem.)"
        )

        # Popula datas do fluxo do dia e simulador
        datas = datas_da_escala(escala.data_inicio, escala.num_semanas)
        for cmb in (self.cmb_dia_fluxo, self.cmb_sim_data1, self.cmb_sim_data2):
            cmb.blockSignals(True)
            cmb.clear()
            for d in datas:
                cmb.addItem(f"{DIAS_SEMANA[d.weekday()]} {d.strftime('%d/%m/%Y')}", d)
            cmb.blockSignals(False)
        if self.cmb_sim_data2.count() > 6:
            self.cmb_sim_data2.setCurrentIndex(6)

        # Popula profissionais
        self.cmb_tec_rod.blockSignals(True)
        self.cmb_tec_rod.clear()
        self.cmb_tec_rod.addItem("(Todas as profissionais)", None)
        for cmb_p in (self.cmb_sim_prof1, self.cmb_sim_prof2):
            cmb_p.clear()
        self.cmb_sim_prof2.addItem("(Apenas 1 técnica)", None)
        for p in escala.profissionais:
            rot = f"{p.codigo} — {p.nome}"
            self.cmb_tec_rod.addItem(rot, p.id)
            self.cmb_sim_prof1.addItem(rot, p.id)
            self.cmb_sim_prof2.addItem(rot, p.id)
        self.cmb_tec_rod.blockSignals(False)

        # Turnos no simulador e gerador automático
        self.cmb_sim_turno.clear()
        for t in escala.turnos:
            self.cmb_sim_turno.addItem(f"{t.codigo} — {t.nome}", t.id)

        self.lst_gen_turnos.clear()
        for t in self.repo.listar_turnos():
            it = QListWidgetItem(f"{t.codigo} — {t.nome} ({t.regime_vinculado})")
            it.setData(Qt.ItemDataRole.UserRole, t.id)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if t.codigo in ("05-14", "12-21") else Qt.CheckState.Unchecked)
            self.lst_gen_turnos.addItem(it)

        self._atualizar_fluxo_dia()
        self._renderizar_semana_rodizio()
        self._atualizar_justica()
        self._carregar_simulacoes_salvas()

    def atualizar_regras(self, regras: ConjuntoRegras) -> None:
        self.regras = regras
        if self.escala is not None:
            self._atualizar_justica()
