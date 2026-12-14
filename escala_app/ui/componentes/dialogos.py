"""Diálogos modais do EscalaBlocos: bloco/intervalo, ciclo, demanda, profissional, turno, regra e versões."""

from __future__ import annotations

from datetime import date
from typing import Any

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.modelos import (
    Atribuicao,
    Escala,
    FaixaDemanda,
    IntervaloBloco,
    OrigemAtribuicao,
    Profissional,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.regras import RegraConfig
from escala_app.dominio.tempo import formatar_faixa_curta, min_relogio_para_hm
from escala_app.servicos.versionamento import comparar_versoes_salvas
from escala_app.ui.temas.escuro import PALETA


def _min_para_lista_15() -> list[tuple[str, int]]:
    return [(min_relogio_para_hm(m), m) for m in range(0, 24 * 60, 15)]


class DialogoEditarBloco(QDialog):
    """Edita uma célula (tipo, horário em passos de 15 min, intervalo intrajornada, cor e bloqueio)."""

    def __init__(
        self,
        prof: Profissional,
        dia: date,
        atribuicao: Atribuicao | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Editar Célula — {prof.codigo} ({dia.strftime('%d/%m/%Y')})")
        self.setMinimumWidth(420)
        self.prof = prof
        self.dia = dia
        self._cor_hex = atribuicao.cor_hex if atribuicao else "#2D7FF9"

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.cmb_tipo = QComboBox()
        for tb, nome in [
            (TipoBloco.TURNO, "Turno de Trabalho"),
            (TipoBloco.FOLGA, "Folga (F)"),
            (TipoBloco.FOLGA_COMPENSATORIA, "Folga Compensatória (FC)"),
            (TipoBloco.FERIADO, "Feriado (FER)"),
            (TipoBloco.FERIAS, "Férias (FÉR)"),
            (TipoBloco.AFASTAMENTO, "Afastamento (AFA)"),
        ]:
            self.cmb_tipo.addItem(nome, tb)
        if atribuicao:
            idx = self.cmb_tipo.findData(atribuicao.tipo_bloco)
            if idx >= 0:
                self.cmb_tipo.setCurrentIndex(idx)
        self.cmb_tipo.currentIndexChanged.connect(self._atualizar_campos_visiveis)
        form.addRow("Tipo de bloco:", self.cmb_tipo)

        self.cmb_inicio = QComboBox()
        for txt, m in _min_para_lista_15():
            self.cmb_inicio.addItem(txt, m)
        ini_val = atribuicao.hora_inicio_min if (atribuicao and atribuicao.hora_inicio_min is not None) else 5 * 60
        # Se horário não for múltiplo de 15 (ex.: Modelo A 11:26), adiciona explicitamente
        if self.cmb_inicio.findData(ini_val) < 0:
            self.cmb_inicio.addItem(min_relogio_para_hm(ini_val), ini_val)
        self.cmb_inicio.setCurrentIndex(self.cmb_inicio.findData(ini_val))
        form.addRow("Hora de entrada:", self.cmb_inicio)

        self.spn_duracao = QSpinBox()
        self.spn_duracao.setRange(60, 16 * 60)
        self.spn_duracao.setSingleStep(15)
        self.spn_duracao.setSuffix(" min (presença)")
        self.spn_duracao.setValue(atribuicao.duracao_presenca_min if (atribuicao and atribuicao.duracao_presenca_min > 0) else 540)
        form.addRow("Duração total presença:", self.spn_duracao)

        iv0 = atribuicao.intervalos[0] if (atribuicao and atribuicao.intervalos) else None
        self.spn_iv_dur = QSpinBox()
        self.spn_iv_dur.setRange(0, 180)
        self.spn_iv_dur.setSingleStep(15)
        self.spn_iv_dur.setSuffix(" min")
        self.spn_iv_dur.setValue(iv0.duracao_min if iv0 else 60)
        form.addRow("Intervalo intrajornada:", self.spn_iv_dur)

        self.spn_iv_off = QSpinBox()
        self.spn_iv_off.setRange(0, 12 * 60)
        self.spn_iv_off.setSingleStep(15)
        self.spn_iv_off.setSuffix(" min após entrada")
        self.spn_iv_off.setValue(iv0.inicio_offset_min if iv0 else 240)
        form.addRow("Início do intervalo:", self.spn_iv_off)

        self.chk_iv_gozado = QCheckBox("Intervalo gozado (desconta da jornada efetiva)")
        self.chk_iv_gozado.setChecked(iv0.gozado if iv0 else True)
        form.addRow("", self.chk_iv_gozado)

        self.txt_rotulo = QLineEdit(atribuicao.rotulo if atribuicao else "")
        self.txt_rotulo.setPlaceholderText("Deixe vazio para gerar automaticamente (ex.: 05-14)")
        form.addRow("Rótulo do bloco:", self.txt_rotulo)

        cor_box = QHBoxLayout()
        self.btn_cor = QPushButton("Escolher cor")
        self.btn_cor.clicked.connect(self._escolher_cor)
        self.lbl_cor_prev = QLabel("   ")
        self.lbl_cor_prev.setFixedSize(26, 22)
        self._atualizar_preview_cor()
        cor_box.addWidget(self.btn_cor)
        cor_box.addWidget(self.lbl_cor_prev)
        cor_box.addStretch(1)
        form.addRow("Cor do bloco:", cor_box)

        self.chk_bloq = QCheckBox("Bloquear célula contra alterações acidentais")
        self.chk_bloq.setChecked(atribuicao.bloqueada if atribuicao else False)
        form.addRow("", self.chk_bloq)

        lay.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self._atualizar_campos_visiveis()

    def _atualizar_campos_visiveis(self) -> None:
        eh_turno = self.cmb_tipo.currentData() == TipoBloco.TURNO
        for w in (self.cmb_inicio, self.spn_duracao, self.spn_iv_dur, self.spn_iv_off, self.chk_iv_gozado):
            w.setEnabled(eh_turno)

    def _escolher_cor(self) -> None:
        c = QColorDialog.getColor(QColor(self._cor_hex), self, "Selecionar Cor do Bloco")
        if c.isValid():
            self._cor_hex = c.name()
            self._atualizar_preview_cor()

    def _atualizar_preview_cor(self) -> None:
        self.lbl_cor_prev.setStyleSheet(f"background-color: {self._cor_hex}; border: 1px solid #FFF; border-radius: 4px;")

    def construir_atribuicao(self) -> Atribuicao:
        tipo: TipoBloco = self.cmb_tipo.currentData()
        if tipo == TipoBloco.TURNO:
            ini = int(self.cmb_inicio.currentData())
            dur = int(self.spn_duracao.value())
            iv_dur = int(self.spn_iv_dur.value())
            iv_off = int(self.spn_iv_off.value())
            gozado = self.chk_iv_gozado.isChecked()
            ivs = [IntervaloBloco(iv_off, iv_dur, gozado, gozado)] if iv_dur > 0 else []
            rotulo = self.txt_rotulo.text().strip() or formatar_faixa_curta(ini, dur)
            return Atribuicao(
                id=novo_id("atr_"),
                profissional_id=self.prof.id,
                data=self.dia,
                tipo_bloco=TipoBloco.TURNO,
                rotulo=rotulo,
                hora_inicio_min=ini,
                duracao_presenca_min=dur,
                intervalos=ivs,
                cor_hex=self._cor_hex,
                bloqueada=self.chk_bloq.isChecked(),
                origem=OrigemAtribuicao.MANUAL,
            )
        padroes = {
            TipoBloco.FOLGA: ("F", "#3D4250"),
            TipoBloco.FOLGA_COMPENSATORIA: ("FC", "#4A5568"),
            TipoBloco.FERIADO: ("FER", "#A63A4B"),
            TipoBloco.FERIAS: ("FÉR", "#2E7D6B"),
            TipoBloco.AFASTAMENTO: ("AFA", "#7A4B2E"),
        }
        rot_def, cor_def = padroes.get(tipo, ("F", "#3D4250"))
        return Atribuicao(
            id=novo_id("atr_"),
            profissional_id=self.prof.id,
            data=self.dia,
            tipo_bloco=tipo,
            rotulo=self.txt_rotulo.text().strip() or rot_def,
            hora_inicio_min=None,
            duracao_presenca_min=0,
            intervalos=[],
            cor_hex=cor_def,
            bloqueada=self.chk_bloq.isChecked(),
            origem=OrigemAtribuicao.MANUAL,
        )


class DialogoConfigurarCiclo(QDialog):
    """Configura parâmetros do ciclo da escala (nome, início, semanas, repetição, regime)."""

    def __init__(self, escala: Escala, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configurar Ciclo e Período da Escala")
        self.setMinimumWidth(420)

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_nome = QLineEdit(escala.nome)
        form.addRow("Nome da escala:", self.txt_nome)

        self.dt_inicio = QDateEdit()
        self.dt_inicio.setCalendarPopup(True)
        self.dt_inicio.setDisplayFormat("dd/MM/yyyy")
        self.dt_inicio.setDate(QDate(escala.data_inicio.year, escala.data_inicio.month, escala.data_inicio.day))
        form.addRow("Data de início:", self.dt_inicio)

        self.spn_sem_ini = QSpinBox()
        self.spn_sem_ini.setRange(1, 52)
        self.spn_sem_ini.setValue(escala.semana_inicial)
        form.addRow("Semana inicial:", self.spn_sem_ini)

        self.spn_semanas = QSpinBox()
        self.spn_semanas.setRange(1, 28)
        self.spn_semanas.setValue(escala.num_semanas)
        form.addRow("Quantidade de semanas:", self.spn_semanas)

        self.spn_ciclo = QSpinBox()
        self.spn_ciclo.setRange(1, 28)
        self.spn_ciclo.setValue(escala.ciclo_repeticao_semanas)
        form.addRow("Ciclo de repetição (semanas):", self.spn_ciclo)

        self.cmb_regime = QComboBox()
        self.cmb_regime.addItems(["5x2", "5x2_transicao_42h", "12x36", "nao_informado"])
        idx = self.cmb_regime.findText(escala.regime_padrao)
        if idx >= 0:
            self.cmb_regime.setCurrentIndex(idx)
        form.addRow("Regime padrão:", self.cmb_regime)

        self.txt_desc = QTextEdit(escala.descricao)
        self.txt_desc.setMaximumHeight(75)
        form.addRow("Observações:", self.txt_desc)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def aplicar_em(self, escala: Escala) -> None:
        escala.nome = self.txt_nome.text().strip() or escala.nome
        qd = self.dt_inicio.date()
        escala.data_inicio = date(qd.year(), qd.month(), qd.day())
        escala.semana_inicial = self.spn_sem_ini.value()
        escala.num_semanas = self.spn_semanas.value()
        escala.ciclo_repeticao_semanas = self.spn_ciclo.value()
        escala.regime_padrao = self.cmb_regime.currentText()
        escala.descricao = self.txt_desc.toPlainText().strip()


class DialogoDemanda(QDialog):
    """Configura demanda mínima assistencial por faixa horária (inicia vazia sem inventar valores)."""

    FAIXAS_SUGERIDAS = [
        (5 * 60, 7 * 60, "05h–07h (Abertura)"),
        (7 * 60, 12 * 60, "07h–12h (Manhã)"),
        (12 * 60, 17 * 60, "12h–17h (Tarde)"),
        (17 * 60, 21 * 60, "17h–21h (Fechamento)"),
    ]

    def __init__(self, demanda_atual: list[FaixaDemanda], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configurar Demanda Assistencial por Faixa Horária")
        self.setMinimumSize(520, 340)

        lay = QVBoxLayout(self)
        lbl = QLabel(
            "Defina o número mínimo de profissionais trabalhando simultaneamente (fora intervalo) em cada faixa.\n"
            "Deixe em 0 ou limpe para manter a faixa como 'Não definida' (o sistema nunca inventa demanda)."
        )
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11.5px;")
        lay.addWidget(lbl)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Início (h)", "Fim (h)", "Mínimo (0 = não def.)", "Ideal (opcional)"])
        self.tabela.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.tabela, 1)

        if demanda_atual:
            for fd in demanda_atual:
                self._add_linha(
                    fd.hora_inicio_min // 60,
                    fd.hora_fim_min // 60,
                    fd.minimo_profissionais or 0,
                    fd.ideal_profissionais or 0,
                )
        else:
            for ini_m, fim_m, _ in self.FAIXAS_SUGERIDAS:
                self._add_linha(ini_m // 60, fim_m // 60, 0, 0)

        bar = QHBoxLayout()
        btn_add = QPushButton("+ Adicionar faixa")
        btn_add.clicked.connect(lambda: self._add_linha(5, 21, 0, 0))
        btn_clear = QPushButton("Limpar tudo (Não definida)")
        btn_clear.setObjectName("DangerButton")
        btn_clear.clicked.connect(self._limpar_valores)
        bar.addWidget(btn_add)
        bar.addWidget(btn_clear)
        bar.addStretch(1)
        lay.addLayout(bar)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _add_linha(self, h_ini: int, h_fim: int, minimo: int, ideal: int) -> None:
        r = self.tabela.rowCount()
        self.tabela.insertRow(r)
        for c, val in enumerate([h_ini, h_fim, minimo, ideal]):
            spn = QSpinBox()
            spn.setRange(0, 24 if c < 2 else 100)
            spn.setValue(val)
            self.tabela.setCellWidget(r, c, spn)

    def _limpar_valores(self) -> None:
        for r in range(self.tabela.rowCount()):
            self.tabela.cellWidget(r, 2).setValue(0)
            self.tabela.cellWidget(r, 3).setValue(0)

    def obter_demanda(self) -> list[FaixaDemanda]:
        lista: list[FaixaDemanda] = []
        for r in range(self.tabela.rowCount()):
            hi = self.tabela.cellWidget(r, 0).value()
            hf = self.tabela.cellWidget(r, 1).value()
            mn = self.tabela.cellWidget(r, 2).value()
            id_v = self.tabela.cellWidget(r, 3).value()
            if hf > hi and mn > 0:
                lista.append(
                    FaixaDemanda(
                        hora_inicio_min=hi * 60,
                        hora_fim_min=hf * 60,
                        minimo_profissionais=mn,
                        ideal_profissionais=id_v if id_v > 0 else None,
                    )
                )
        return lista


class DialogoProfissional(QDialog):
    """Cadastro e edição de técnica ou outro profissional."""

    def __init__(self, prof: Profissional | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar Profissional" if prof else "Novo Profissional")
        self.setMinimumWidth(430)
        self._prof_id = prof.id if prof else novo_id("prof_")

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_cod = QLineEdit(prof.codigo if prof else "")
        self.txt_cod.setPlaceholderText("Ex.: T21")
        form.addRow("Código:", self.txt_cod)

        self.txt_nome = QLineEdit(prof.nome if prof else "")
        self.txt_nome.setPlaceholderText("Ex.: Técnica 21")
        form.addRow("Nome:", self.txt_nome)

        self.txt_cat = QLineEdit(prof.categoria if prof else "Tecnica de Enfermagem")
        form.addRow("Categoria profissional:", self.txt_cat)

        self.cmb_contrato = QComboBox()
        self.cmb_contrato.setEditable(True)
        self.cmb_contrato.addItems(["CLT", "Estatutário", "Temporário", "PJ"])
        if prof:
            self.cmb_contrato.setCurrentText(prof.tipo_contrato)
        form.addRow("Tipo de contrato:", self.cmb_contrato)

        self.cmb_regime = QComboBox()
        self.cmb_regime.addItems(["5x2", "5x2_transicao_42h", "12x36", "nao_informado"])
        if prof:
            idx = self.cmb_regime.findText(prof.regime_jornada)
            if idx >= 0:
                self.cmb_regime.setCurrentIndex(idx)
        form.addRow("Regime de jornada:", self.cmb_regime)

        self.spn_carga = QDoubleSpinBox()
        self.spn_carga.setRange(10.0, 60.0)
        self.spn_carga.setSingleStep(1.0)
        self.spn_carga.setSuffix(" h/sem")
        self.spn_carga.setValue(prof.carga_contratual_sem if prof else 40.0)
        form.addRow("Carga contratual:", self.spn_carga)

        self.txt_cct = QLineEdit(prof.convencao_coletiva if prof else "")
        self.txt_cct.setPlaceholderText("Ex.: CCT SINDSAÚDE 2026/2027 (opcional)")
        form.addRow("Convenção coletiva:", self.txt_cct)

        self.txt_loc = QLineEdit(prof.localidade if prof else "")
        form.addRow("Localidade:", self.txt_loc)

        self.spn_onda = QSpinBox()
        self.spn_onda.setRange(0, 2)
        self.spn_onda.setValue(prof.onda_intervalo if prof else 0)
        form.addRow("Onda de intervalo (0=4h, 1=5h, 2=6h):", self.spn_onda)

        self.chk_ativo = QCheckBox("Profissional ativa")
        self.chk_ativo.setChecked(prof.ativo if prof else True)
        form.addRow("", self.chk_ativo)

        self.txt_obs = QLineEdit(prof.observacoes if prof else "")
        form.addRow("Observações:", self.txt_obs)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._validar_ok)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _validar_ok(self) -> None:
        if not self.txt_cod.text().strip() or not self.txt_nome.text().strip():
            QMessageBox.warning(self, "Campos obrigatórios", "Informe o código e o nome do profissional.")
            return
        self.accept()

    def obter_profissional(self) -> Profissional:
        return Profissional(
            id=self._prof_id,
            codigo=self.txt_cod.text().strip(),
            nome=self.txt_nome.text().strip(),
            categoria=self.txt_cat.text().strip() or "Tecnica de Enfermagem",
            tipo_contrato=self.cmb_contrato.currentText().strip() or "CLT",
            regime_jornada=self.cmb_regime.currentText(),
            carga_contratual_sem=float(self.spn_carga.value()),
            convencao_coletiva=self.txt_cct.text().strip(),
            localidade=self.txt_loc.text().strip(),
            onda_intervalo=self.spn_onda.value(),
            ativo=self.chk_ativo.isChecked(),
            observacoes=self.txt_obs.text().strip(),
        )


class DialogoTurno(QDialog):
    """Cadastro e edição de turno configurável (não fixo no código)."""

    def __init__(self, turno: Turno | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar Turno" if turno else "Novo Turno Configurável")
        self.setMinimumWidth(410)
        self._turno_id = turno.id if turno else novo_id("tur_")
        self._cor_hex = turno.cor_hex if turno else "#2D7FF9"

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.txt_cod = QLineEdit(turno.codigo if turno else "")
        self.txt_cod.setPlaceholderText("Ex.: 06-15")
        form.addRow("Código curto:", self.txt_cod)

        self.txt_nome = QLineEdit(turno.nome if turno else "")
        self.txt_nome.setPlaceholderText("Ex.: Manhã 06h–15h")
        form.addRow("Nome:", self.txt_nome)

        self.cmb_inicio = QComboBox()
        for txt, m in _min_para_lista_15():
            self.cmb_inicio.addItem(txt, m)
        ini_v = turno.hora_inicio_min if turno else 5 * 60
        if self.cmb_inicio.findData(ini_v) < 0:
            self.cmb_inicio.addItem(min_relogio_para_hm(ini_v), ini_v)
        self.cmb_inicio.setCurrentIndex(self.cmb_inicio.findData(ini_v))
        form.addRow("Hora de entrada:", self.cmb_inicio)

        self.spn_pres = QSpinBox()
        self.spn_pres.setRange(60, 16 * 60)
        self.spn_pres.setSingleStep(15)
        self.spn_pres.setSuffix(" min (presença)")
        self.spn_pres.setValue(turno.duracao_presenca_min if turno else 540)
        form.addRow("Duração presença:", self.spn_pres)

        self.spn_iv = QSpinBox()
        self.spn_iv.setRange(0, 180)
        self.spn_iv.setSingleStep(15)
        self.spn_iv.setSuffix(" min")
        self.spn_iv.setValue(turno.intervalo_min if turno else 60)
        form.addRow("Intervalo:", self.spn_iv)

        self.spn_off = QSpinBox()
        self.spn_off.setRange(0, 10 * 60)
        self.spn_off.setSingleStep(15)
        self.spn_off.setSuffix(" min após entrada")
        self.spn_off.setValue(turno.intervalo_offset_min if turno else 240)
        form.addRow("Início intervalo:", self.spn_off)

        self.chk_goz = QCheckBox("Intervalo gozado (desconta da jornada efetiva)")
        self.chk_goz.setChecked(turno.intervalo_gozado if turno else True)
        form.addRow("", self.chk_goz)

        self.cmb_reg = QComboBox()
        self.cmb_reg.addItems(["5x2", "5x2_transicao_42h", "12x36"])
        if turno:
            idx = self.cmb_reg.findText(turno.regime_vinculado)
            if idx >= 0:
                self.cmb_reg.setCurrentIndex(idx)
        form.addRow("Regime vinculado:", self.cmb_reg)

        cor_box = QHBoxLayout()
        btn_cor = QPushButton("Cor do bloco")
        btn_cor.clicked.connect(self._escolher_cor)
        self.lbl_cor = QLabel("   ")
        self.lbl_cor.setFixedSize(26, 22)
        self._atualizar_cor()
        cor_box.addWidget(btn_cor)
        cor_box.addWidget(self.lbl_cor)
        cor_box.addStretch(1)
        form.addRow("Cor:", cor_box)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._validar)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _escolher_cor(self) -> None:
        c = QColorDialog.getColor(QColor(self._cor_hex), self, "Selecionar Cor do Turno")
        if c.isValid():
            self._cor_hex = c.name()
            self._atualizar_cor()

    def _atualizar_cor(self) -> None:
        self.lbl_cor.setStyleSheet(f"background-color: {self._cor_hex}; border: 1px solid #FFF; border-radius: 4px;")

    def _validar(self) -> None:
        if not self.txt_nome.text().strip():
            QMessageBox.warning(self, "Campo obrigatório", "Informe o nome do turno.")
            return
        self.accept()

    def obter_turno(self) -> Turno:
        ini = int(self.cmb_inicio.currentData())
        dur = int(self.spn_pres.value())
        cod = self.txt_cod.text().strip() or formatar_faixa_curta(ini, dur)
        return Turno(
            id=self._turno_id,
            codigo=cod,
            nome=self.txt_nome.text().strip(),
            hora_inicio_min=ini,
            duracao_presenca_min=dur,
            intervalo_min=int(self.spn_iv.value()),
            intervalo_gozado=self.chk_goz.isChecked(),
            intervalo_offset_min=int(self.spn_off.value()),
            cor_hex=self._cor_hex,
            tipo=TipoBloco.TURNO,
            regime_vinculado=self.cmb_reg.currentText(),
        )


class DialogoEditarRegra(QDialog):
    """Edita uma regra JSON criando nova vigência e preservando a versão histórica."""

    def __init__(self, regra: RegraConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Atualizar Regra — {regra.id}")
        self.setMinimumWidth(460)
        self.regra = regra

        lay = QVBoxLayout(self)
        lbl_info = QLabel(
            f"<b>{regra.nome}</b><br>"
            f"<span style='color:{PALETA['text_secondary']};'>A versão anterior (v{regra.versao_regra}, valor {regra.valor} {regra.unidade}) "
            f"será preservada no histórico para auditoria de escalas passadas.</span>"
        )
        lbl_info.setWordWrap(True)
        lay.addWidget(lbl_info)

        form = QFormLayout()
        self.txt_valor = QLineEdit(str(regra.valor))
        form.addRow(f"Novo valor ({regra.unidade}):", self.txt_valor)

        self.dt_vig = QDateEdit()
        self.dt_vig.setCalendarPopup(True)
        self.dt_vig.setDisplayFormat("dd/MM/yyyy")
        hoje = date.today()
        self.dt_vig.setDate(QDate(hoje.year, hoje.month, hoje.day))
        form.addRow("Início da nova vigência:", self.dt_vig)

        self.cmb_status = QComboBox()
        self.cmb_status.addItems(["ativa", "pendente_validacao", "inativa"])
        idx = self.cmb_status.findText(regra.status)
        if idx >= 0:
            self.cmb_status.setCurrentIndex(idx)
        form.addRow("Status:", self.cmb_status)

        self.txt_ref = QLineEdit(regra.referencia_normativa)
        form.addRow("Referência normativa:", self.txt_ref)

        self.txt_obs = QTextEdit(regra.observacoes)
        self.txt_obs.setMaximumHeight(70)
        form.addRow("Observações:", self.txt_obs)

        lay.addLayout(form)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def obter_dados(self) -> tuple[Any, date, str, str, str]:
        raw = self.txt_valor.text().strip()
        if isinstance(self.regra.valor, bool):
            val: Any = raw.lower() in ("true", "1", "sim", "yes", "verdadeiro")
        elif isinstance(self.regra.valor, int):
            val = int(float(raw.replace(",", ".")))
        elif isinstance(self.regra.valor, float):
            val = float(raw.replace(",", "."))
        else:
            val = raw
        qd = self.dt_vig.date()
        return (
            val,
            date(qd.year(), qd.month(), qd.day()),
            self.txt_ref.text().strip(),
            self.cmb_status.currentText(),
            self.txt_obs.toPlainText().strip(),
        )


class DialogoHistoricoVersoes(QDialog):
    """Visualiza histórico de versões da escala, compara vA vs vB e permite restaurar versão anterior."""

    def __init__(self, repo: RepositorioSQLite, escala: Escala, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Histórico de Versões — {escala.nome}")
        self.setMinimumSize(740, 480)
        self.repo = repo
        self.escala = escala
        self.versao_restaurada: int | None = None

        lay = QVBoxLayout(self)
        self.versoes = repo.listar_versoes_escala(escala.id)

        self.tbl = QTableWidget(len(self.versoes), 5)
        self.tbl.setHorizontalHeaderLabels(["Versão", "Data/Hora", "Tipo", "Regras Aplicadas", "Descrição"])
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        for r, v in enumerate(self.versoes):
            self.tbl.setItem(r, 0, QTableWidgetItem(f"v{v['numero_versao']}"))
            self.tbl.setItem(r, 1, QTableWidgetItem(str(v["criada_em"])))
            self.tbl.setItem(r, 2, QTableWidgetItem(str(v["tipo_alteracao"])))
            self.tbl.setItem(r, 3, QTableWidgetItem(str(v["versao_regras"])))
            self.tbl.setItem(r, 4, QTableWidgetItem(str(v["descricao"])))
        lay.addWidget(self.tbl, 1)

        # Barra de comparação e restauração
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Comparar:"))
        self.cmb_va = QComboBox()
        self.cmb_vb = QComboBox()
        for v in self.versoes:
            self.cmb_va.addItem(f"v{v['numero_versao']}", v["numero_versao"])
            self.cmb_vb.addItem(f"v{v['numero_versao']}", v["numero_versao"])
        if len(self.versoes) >= 2:
            self.cmb_va.setCurrentIndex(1)
            self.cmb_vb.setCurrentIndex(0)
        bar.addWidget(self.cmb_va)
        bar.addWidget(QLabel("vs"))
        bar.addWidget(self.cmb_vb)

        btn_comp = QPushButton("Comparar Versões")
        btn_comp.clicked.connect(self._comparar)
        bar.addWidget(btn_comp)
        bar.addStretch(1)

        btn_rest = QPushButton("Restaurar Versão Selecionada")
        btn_rest.setObjectName("PrimaryButton")
        btn_rest.clicked.connect(self._restaurar)
        bar.addWidget(btn_rest)
        lay.addLayout(bar)

        self.txt_diff = QTextEdit()
        self.txt_diff.setReadOnly(True)
        self.txt_diff.setMaximumHeight(150)
        self.txt_diff.setPlaceholderText("Selecione duas versões e clique em 'Comparar Versões' para ver as diferenças célula a célula.")
        lay.addWidget(self.txt_diff)

        btn_fechar = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_fechar.rejected.connect(self.reject)
        lay.addWidget(btn_fechar)

    def _comparar(self) -> None:
        va = self.cmb_va.currentData()
        vb = self.cmb_vb.currentData()
        if va is None or vb is None:
            return
        comp = comparar_versoes_salvas(self.repo, self.escala.id, int(va), int(vb))
        linhas = [
            f"Comparação v{comp.versao_a} (regras {comp.versao_regras_a}) → v{comp.versao_b} (regras {comp.versao_regras_b})",
            f"Total de células alteradas: {comp.total_alteracoes}",
            "",
        ]
        for d in comp.diferencas[:80]:
            linhas.append(f"• {d.profissional_codigo} em {d.data_iso}: {d.antes} → {d.depois}")
        if comp.total_alteracoes > 80:
            linhas.append(f"... e mais {comp.total_alteracoes - 80} diferença(s).")
        self.txt_diff.setPlainText("\n".join(linhas))

    def _restaurar(self) -> None:
        row = self.tbl.currentRow()
        if row < 0 or row >= len(self.versoes):
            QMessageBox.information(self, "Seleção", "Selecione uma versão na tabela acima.")
            return
        num = int(self.versoes[row]["numero_versao"])
        resp = QMessageBox.question(
            self,
            "Confirmar restauração",
            f"Restaurar a escala para o conteúdo da versão v{num}? (Uma nova versão será criada sem apagar o histórico.)",
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.versao_restaurada = num
            self.accept()
