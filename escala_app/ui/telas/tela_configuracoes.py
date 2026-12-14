"""Módulo CONFIGURAÇÕES: cadastro de profissionais, turnos, regras JSON versionáveis, feriados e backups."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from escala_app.config import BACKUPS_DIR, REGRAS_DIR
from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.regras import ConjuntoRegras, Feriado, salvar_conjunto_regras
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.servicos.versionamento import escalas_afetadas_por_regra
from escala_app.ui.componentes.dialogos import DialogoEditarRegra, DialogoProfissional, DialogoTurno
from escala_app.ui.temas.escuro import PALETA


class TelaConfiguracoes(QWidget):
    """Área de configurações totalmente integrada ao SQLite e aos arquivos JSON de regras."""

    regras_atualizadas = Signal(ConjuntoRegras)
    cadastros_atualizados = Signal()

    def __init__(
        self,
        repo: RepositorioSQLite,
        regras: ConjuntoRegras,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.regras = regras

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        tit = QLabel("CONFIGURAÇÕES DO SISTEMA (CADASTROS, REGRAS JSON E BACKUPS)")
        tit.setStyleSheet("font-size: 16px; font-weight: 800; color: #FFFFFF;")
        root.addWidget(tit)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._montar_aba_profissionais()
        self._montar_aba_turnos()
        self._montar_aba_regras()
        self._montar_aba_feriados()
        self._montar_aba_backups()

        self.recarregar_tudo()

    # --- Aba 1: Profissionais ---
    def _montar_aba_profissionais(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        btn_novo = QPushButton("+ Novo Profissional")
        btn_novo.setObjectName("PrimaryButton")
        btn_novo.clicked.connect(self._novo_profissional)
        btn_edit = QPushButton("✏ Editar Selecionado")
        btn_edit.clicked.connect(self._editar_profissional)
        btn_del = QPushButton("🗑 Excluir Selecionado")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(self._excluir_profissional)
        bar.addWidget(btn_novo)
        bar.addWidget(btn_edit)
        bar.addWidget(btn_del)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.tbl_profs = QTableWidget(0, 8)
        self.tbl_profs.setHorizontalHeaderLabels([
            "Código", "Nome", "Categoria", "Contrato", "Regime", "Carga/Sem", "CCT / Acordo", "Ativa",
        ])
        self.tbl_profs.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_profs.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_profs, 1)
        self.tabs.addTab(w, "👩‍⚕ Profissionais")

    def _recarregar_profissionais(self) -> None:
        self._profs = self.repo.listar_profissionais()
        self.tbl_profs.setRowCount(len(self._profs))
        for r, p in enumerate(self._profs):
            vals = [
                p.codigo, p.nome, p.categoria, p.tipo_contrato, p.regime_jornada,
                f"{p.carga_contratual_sem:.1f}h", p.convencao_coletiva or "Não informada",
                "Sim" if p.ativo else "Não",
            ]
            for c, txt in enumerate(vals):
                self.tbl_profs.setItem(r, c, QTableWidgetItem(txt))
        self.tbl_profs.resizeColumnsToContents()

    def _novo_profissional(self) -> None:
        dlg = DialogoProfissional(None, self)
        if dlg.exec() == DialogoProfissional.DialogCode.Accepted:
            p = dlg.obter_profissional()
            self.repo.salvar_profissional(p)
            self.repo.registrar_historico("profissional", p.id, "criacao", f"{p.codigo} - {p.nome}")
            self._recarregar_profissionais()
            self.cadastros_atualizados.emit()

    def _editar_profissional(self) -> None:
        r = self.tbl_profs.currentRow()
        if r < 0 or r >= len(self._profs):
            return
        dlg = DialogoProfissional(self._profs[r], self)
        if dlg.exec() == DialogoProfissional.DialogCode.Accepted:
            p = dlg.obter_profissional()
            self.repo.salvar_profissional(p)
            self.repo.registrar_historico("profissional", p.id, "edicao", f"{p.codigo} - {p.nome}")
            self._recarregar_profissionais()
            self.cadastros_atualizados.emit()

    def _excluir_profissional(self) -> None:
        r = self.tbl_profs.currentRow()
        if r < 0 or r >= len(self._profs):
            return
        p = self._profs[r]
        if QMessageBox.question(self, "Excluir profissional", f"Remover '{p.codigo} — {p.nome}' do cadastro?") == QMessageBox.StandardButton.Yes:
            self.repo.excluir_profissional(p.id)
            self.repo.registrar_historico("profissional", p.id, "exclusao", p.codigo)
            self._recarregar_profissionais()
            self.cadastros_atualizados.emit()

    # --- Aba 2: Turnos ---
    def _montar_aba_turnos(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        btn_novo = QPushButton("+ Novo Turno")
        btn_novo.setObjectName("PrimaryButton")
        btn_novo.clicked.connect(self._novo_turno)
        btn_edit = QPushButton("✏ Editar Turno")
        btn_edit.clicked.connect(self._editar_turno)
        btn_del = QPushButton("🗑 Excluir Turno")
        btn_del.setObjectName("DangerButton")
        btn_del.clicked.connect(self._excluir_turno)
        bar.addWidget(btn_novo)
        bar.addWidget(btn_edit)
        bar.addWidget(btn_del)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.tbl_turnos = QTableWidget(0, 7)
        self.tbl_turnos.setHorizontalHeaderLabels([
            "Código", "Nome", "Horário", "Presença", "Efetiva", "Intervalo", "Regime",
        ])
        self.tbl_turnos.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_turnos.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_turnos, 1)
        self.tabs.addTab(w, "🕒 Turnos Configuráveis")

    def _recarregar_turnos(self) -> None:
        self._turnos = self.repo.listar_turnos()
        self.tbl_turnos.setRowCount(len(self._turnos))
        for r, t in enumerate(self._turnos):
            hor = f"{min_relogio_para_hm(t.hora_inicio_min)}–{min_relogio_para_hm(t.hora_fim_min)}"
            if t.atravessa_meia_noite:
                hor += " (+1d)"
            vals = [
                t.codigo,
                t.nome,
                hor,
                formatar_duracao(t.duracao_presenca_min),
                formatar_duracao(t.jornada_efetiva_min),
                f"{t.intervalo_min}m ({'gozado' if t.intervalo_gozado else 'indenizado'})",
                t.regime_vinculado,
            ]
            for c, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if c == 0:
                    cor = QColor(t.cor_hex)
                    cor.setAlpha(110)
                    it.setBackground(cor)
                self.tbl_turnos.setItem(r, c, it)
        self.tbl_turnos.resizeColumnsToContents()

    def _novo_turno(self) -> None:
        dlg = DialogoTurno(None, self)
        if dlg.exec() == DialogoTurno.DialogCode.Accepted:
            t = dlg.obter_turno()
            self.repo.salvar_turno(t)
            self._recarregar_turnos()
            self.cadastros_atualizados.emit()

    def _editar_turno(self) -> None:
        r = self.tbl_turnos.currentRow()
        if r < 0 or r >= len(self._turnos):
            return
        dlg = DialogoTurno(self._turnos[r], self)
        if dlg.exec() == DialogoTurno.DialogCode.Accepted:
            t = dlg.obter_turno()
            self.repo.salvar_turno(t)
            self._recarregar_turnos()
            self.cadastros_atualizados.emit()

    def _excluir_turno(self) -> None:
        r = self.tbl_turnos.currentRow()
        if r < 0 or r >= len(self._turnos):
            return
        t = self._turnos[r]
        if QMessageBox.question(self, "Excluir turno", f"Remover turno '{t.codigo} — {t.nome}'?") == QMessageBox.StandardButton.Yes:
            self.repo.excluir_turno(t.id)
            self._recarregar_turnos()
            self.cadastros_atualizados.emit()

    # --- Aba 3: Regras JSON Versionáveis ---
    def _montar_aba_regras(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        self.lbl_versao_reg = QLabel("")
        self.lbl_versao_reg.setStyleSheet("font-weight: 700; color: #C4B5FD;")
        bar.addWidget(self.lbl_versao_reg)
        bar.addStretch(1)

        btn_edit_r = QPushButton("✏ Editar Regra (Nova Vigência)")
        btn_edit_r.setObjectName("PrimaryButton")
        btn_edit_r.clicked.connect(self._editar_regra)
        bar.addWidget(btn_edit_r)
        lay.addLayout(bar)

        self.tbl_regras = QTableWidget(0, 9)
        self.tbl_regras.setHorizontalHeaderLabels([
            "ID", "Nome", "Valor", "Regime", "Vigência Início", "Vigência Fim", "Classificação", "Status", "Referência",
        ])
        self.tbl_regras.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_regras.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_regras, 1)

        lbl_pasta = QLabel(f"Arquivos JSON editáveis em: {REGRAS_DIR}")
        lbl_pasta.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 11px;")
        lay.addWidget(lbl_pasta)
        self.tabs.addTab(w, "⚖ Regras Trabalhistas (JSON)")

    def _recarregar_regras(self) -> None:
        self.lbl_versao_reg.setText(
            f"Conjunto de regras ativo: v{self.regras.versao} • "
            f"{len(self.regras.regras)} regra(s) • {len(self.regras.historico_regras)} alteração(ões) no histórico"
        )
        self.tbl_regras.setRowCount(len(self.regras.regras))
        for r, reg in enumerate(self.regras.regras):
            vals = [
                reg.id,
                reg.nome,
                f"{reg.valor} {reg.unidade}",
                reg.regime_aplicavel,
                reg.vigencia_inicio.strftime("%d/%m/%Y"),
                reg.vigencia_fim.strftime("%d/%m/%Y") if reg.vigencia_fim else "Vigente",
                reg.classificacao.value,
                reg.status,
                reg.referencia_normativa,
            ]
            for c, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if reg.status == "pendente_validacao" and c == 7:
                    it.setForeground(QColor("#F59E0B"))
                elif reg.status == "ativa" and c == 7:
                    it.setForeground(QColor("#22C55E"))
                self.tbl_regras.setItem(r, c, it)
        self.tbl_regras.resizeColumnsToContents()

    def _editar_regra(self) -> None:
        r = self.tbl_regras.currentRow()
        if r < 0 or r >= len(self.regras.regras):
            return
        reg = self.regras.regras[r]
        dlg = DialogoEditarRegra(reg, self)
        if dlg.exec() == DialogoEditarRegra.DialogCode.Accepted:
            novo_val, nova_vig, nova_ref, novo_st, novas_obs = dlg.obter_dados()
            self.regras.atualizar_regra_preservando_historico(
                regra_id=reg.id,
                novo_valor=novo_val,
                nova_vigencia_inicio=nova_vig,
                nova_referencia=nova_ref,
                novo_status=novo_st,
                novas_observacoes=novas_obs,
            )
            self.repo.registrar_versao_regras(
                self.regras.versao,
                {"regra_alterada": reg.id, "novo_valor": novo_val, "vigencia_inicio": nova_vig.isoformat()},
            )
            afetadas = escalas_afetadas_por_regra(self.repo, nova_vig)
            self._recarregar_regras()
            self.regras_atualizadas.emit(self.regras)

            msg = f"Regra '{reg.id}' atualizada para a versão v{self.regras.versao} (histórico preservado)."
            if afetadas:
                nomes = "\n".join(f"• {e['nome']} ({e['data_inicio']} a {e['data_fim']})" for e in afetadas)
                msg += f"\n\nEscalas futuras afetadas e recalculadas:\n{nomes}"
            QMessageBox.information(self, "Regra atualizada", msg)

    # --- Aba 4: Feriados ---
    def _montar_aba_feriados(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        self.dt_fer = QDateEdit()
        self.dt_fer.setCalendarPopup(True)
        self.dt_fer.setDisplayFormat("dd/MM/yyyy")
        self.dt_fer.setDate(QDate(2027, 1, 1))
        bar.addWidget(self.dt_fer)

        self.txt_fer_nome = QLineEdit()
        self.txt_fer_nome.setPlaceholderText("Nome do feriado (ex.: Aniversário da Cidade)")
        bar.addWidget(self.txt_fer_nome, 1)

        self.cmb_fer_amb = QComboBox()
        self.cmb_fer_amb.addItems(["municipal", "estadual", "nacional"])
        bar.addWidget(self.cmb_fer_amb)

        btn_add = QPushButton("+ Adicionar Feriado")
        btn_add.setObjectName("PrimaryButton")
        btn_add.clicked.connect(self._adicionar_feriado)
        bar.addWidget(btn_add)

        btn_rem = QPushButton("🗑 Remover Selecionado")
        btn_rem.setObjectName("DangerButton")
        btn_rem.clicked.connect(self._remover_feriado)
        bar.addWidget(btn_rem)
        lay.addLayout(bar)

        self.tbl_feriados = QTableWidget(0, 4)
        self.tbl_feriados.setHorizontalHeaderLabels(["Data", "Feriado", "Âmbito", "Regra"])
        self.tbl_feriados.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_feriados.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_feriados, 1)
        self.tabs.addTab(w, "📅 Feriados")

    def _recarregar_feriados(self) -> None:
        fer_ord = sorted(self.regras.feriados, key=lambda f: f.data)
        self.regras.feriados = fer_ord
        self.tbl_feriados.setRowCount(len(fer_ord))
        for r, f in enumerate(fer_ord):
            self.tbl_feriados.setItem(r, 0, QTableWidgetItem(f.data.strftime("%d/%m/%Y")))
            self.tbl_feriados.setItem(r, 1, QTableWidgetItem(f.nome))
            self.tbl_feriados.setItem(r, 2, QTableWidgetItem(f.ambito))
            self.tbl_feriados.setItem(r, 3, QTableWidgetItem(f.regra))
        self.tbl_feriados.resizeColumnsToContents()

    def _adicionar_feriado(self) -> None:
        nome = self.txt_fer_nome.text().strip()
        if not nome:
            QMessageBox.warning(self, "Campo obrigatório", "Informe o nome do feriado.")
            return
        qd = self.dt_fer.date()
        self.regras.feriados.append(Feriado(date(qd.year(), qd.month(), qd.day()), nome, self.cmb_fer_amb.currentText()))
        salvar_conjunto_regras(self.regras)
        self.txt_fer_nome.clear()
        self._recarregar_feriados()
        self.regras_atualizadas.emit(self.regras)

    def _remover_feriado(self) -> None:
        r = self.tbl_feriados.currentRow()
        if r < 0 or r >= len(self.regras.feriados):
            return
        self.regras.feriados.pop(r)
        salvar_conjunto_regras(self.regras)
        self._recarregar_feriados()
        self.regras_atualizadas.emit(self.regras)

    # --- Aba 5: Banco de Dados e Backups ---
    def _montar_aba_backups(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        info = QFrame()
        info.setObjectName("Card")
        il = QVBoxLayout(info)
        il.setContentsMargins(12, 12, 12, 12)
        il.addWidget(QLabel(f"<b>Banco SQLite local (100% offline):</b> {self.repo.db_path}"))
        il.addWidget(QLabel(f"<b>Pasta de backups:</b> {BACKUPS_DIR}"))

        bar = QHBoxLayout()
        btn_bkp = QPushButton("💾 Criar Backup Agora")
        btn_bkp.setObjectName("PrimaryButton")
        btn_bkp.clicked.connect(self._criar_backup)
        btn_rest = QPushButton("♻ Restaurar Backup...")
        btn_rest.clicked.connect(self._restaurar_backup)
        bar.addWidget(btn_bkp)
        bar.addWidget(btn_rest)
        bar.addStretch(1)
        il.addLayout(bar)
        lay.addWidget(info)

        lay.addWidget(QLabel("Histórico recente de alterações no sistema:"))
        self.tbl_hist = QTableWidget(0, 4)
        self.tbl_hist.setHorizontalHeaderLabels(["Data/Hora", "Entidade", "Ação", "Detalhes"])
        self.tbl_hist.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tbl_hist, 1)
        self.tabs.addTab(w, "🗄 Banco e Backups")

    def _recarregar_historico(self) -> None:
        itens = self.repo.listar_historico(80)
        self.tbl_hist.setRowCount(len(itens))
        for r, it in enumerate(itens):
            self.tbl_hist.setItem(r, 0, QTableWidgetItem(str(it["registrado_em"])))
            self.tbl_hist.setItem(r, 1, QTableWidgetItem(str(it["entidade"])))
            self.tbl_hist.setItem(r, 2, QTableWidgetItem(str(it["acao"])))
            self.tbl_hist.setItem(r, 3, QTableWidgetItem(str(it["detalhes"])))
        self.tbl_hist.resizeColumnsToContents()

    def _criar_backup(self) -> None:
        destino = self.repo.criar_backup()
        self.repo.registrar_historico("sistema", "sqlite", "backup", str(destino.name))
        self._recarregar_historico()
        QMessageBox.information(self, "Backup criado", f"Cópia de segurança salva em:\n{destino}")

    def _restaurar_backup(self) -> None:
        arq, _ = QFileDialog.getOpenFileName(self, "Selecionar arquivo de backup SQLite", str(BACKUPS_DIR), "SQLite (*.db)")
        if not arq:
            return
        if QMessageBox.question(self, "Restaurar backup", "Substituir o banco atual por este backup? (Um backup automático será feito antes.)") == QMessageBox.StandardButton.Yes:
            self.repo.restaurar_backup(Path(arq))
            self.recarregar_tudo()
            self.cadastros_atualizados.emit()
            QMessageBox.information(self, "Restaurado", "Banco restaurado com sucesso.")

    def recarregar_tudo(self) -> None:
        self._recarregar_profissionais()
        self._recarregar_turnos()
        self._recarregar_regras()
        self._recarregar_feriados()
        self._recarregar_historico()
