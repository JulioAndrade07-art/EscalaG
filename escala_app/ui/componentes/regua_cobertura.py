"""Régua visual inferior de demanda e cobertura assistencial com mapa de calor (Dia / Semana / Ciclo)."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from escala_app.dominio.cobertura import (
    FaixaCoberturaResultado,
    SituacaoCobertura,
    calcular_cobertura_escala,
)
from escala_app.dominio.modelos import Escala
from escala_app.ui.temas.escuro import PALETA

_ESTILO_SITUACAO = {
    SituacaoCobertura.NAO_AVALIADO: ("#1F2433", "#64748B", "#CBD5E1", "Não def."),
    SituacaoCobertura.ABAIXO: ("#3B151D", "#EF4444", "#FCA5A5", "Abaixo"),
    SituacaoCobertura.DENTRO: ("#123123", "#22C55E", "#86EFAC", "Dentro"),
    SituacaoCobertura.ACIMA: ("#1B2747", "#60A5FA", "#BFDBFE", "Acima"),
}


class ReguaCobertura(QFrame):
    """Régua horizontal abaixo da grade exibindo cobertura hora a hora e comparação com demanda mínima."""

    configurar_demanda_solicitado = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setFixedHeight(112)

        self._escala: Escala | None = None
        self._semana_visivel: int = 0
        self._dia_selecionado: date | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(6)

        # Barra superior da régua
        topo = QHBoxLayout()
        topo.setSpacing(10)

        lbl_tit = QLabel("RÉGUA DE COBERTURA ASSISTENCIAL (TRABALHANDO SEM INTERVALO)")
        lbl_tit.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 11px; font-weight: 700;")
        topo.addWidget(lbl_tit)

        self.lbl_resumo = QLabel("")
        self.lbl_resumo.setStyleSheet(f"color: {PALETA['text_primary']}; font-size: 11px; font-weight: 600;")
        topo.addWidget(self.lbl_resumo)

        topo.addStretch(1)

        self.cmb_escopo = QComboBox()
        self.cmb_escopo.addItems(["Semana visível", "Dia selecionado", "Ciclo completo"])
        self.cmb_escopo.setFixedHeight(24)
        self.cmb_escopo.currentIndexChanged.connect(self._recalcular)
        topo.addWidget(self.cmb_escopo)

        self.cmb_granularidade = QComboBox()
        self.cmb_granularidade.addItems(["Faixas 1h (05h–21h)", "Faixas 2h (padrão análise)"])
        self.cmb_granularidade.setFixedHeight(24)
        self.cmb_granularidade.currentIndexChanged.connect(self._recalcular)
        topo.addWidget(self.cmb_granularidade)

        btn_dem = QPushButton("⚙ Configurar Demanda")
        btn_dem.setFixedHeight(24)
        btn_dem.setStyleSheet("padding: 2px 9px; font-size: 11px;")
        btn_dem.clicked.connect(self.configurar_demanda_solicitado.emit)
        topo.addWidget(btn_dem)

        root.addLayout(topo)

        # Faixas do mapa de calor
        self._lay_faixas = QHBoxLayout()
        self._lay_faixas.setSpacing(4)
        self._lay_faixas.setContentsMargins(0, 0, 0, 0)
        root.addLayout(self._lay_faixas, 1)

    def atualizar(self, escala: Escala, semana_visivel: int = 0, dia_selecionado: date | None = None) -> None:
        self._escala = escala
        self._semana_visivel = semana_visivel
        if dia_selecionado is not None:
            self._dia_selecionado = dia_selecionado
        elif self._dia_selecionado is None:
            self._dia_selecionado = escala.data_inicio
        self._recalcular()

    def _recalcular(self) -> None:
        while self._lay_faixas.count():
            it = self._lay_faixas.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if self._escala is None:
            return

        escopo = self.cmb_escopo.currentIndex()
        datas_recorte: list[date] | None = None
        if escopo == 0 and self._semana_visivel >= 0:
            s_idx = max(0, min(self._semana_visivel, self._escala.num_semanas - 1))
            d0 = self._escala.data_inicio + timedelta(days=s_idx * 7)
            datas_recorte = [d0 + timedelta(days=i) for i in range(7)]
        elif escopo == 1 and self._dia_selecionado is not None:
            datas_recorte = [self._dia_selecionado]

        res = calcular_cobertura_escala(self._escala, datas_recorte=datas_recorte)
        faixas: list[FaixaCoberturaResultado] = (
            res.faixas_1h if self.cmb_granularidade.currentIndex() == 0 else res.faixas_2h
        )

        status_dem = (
            f"Demanda ativa ({res.faixas_abaixo_demanda} abaixo)"
            if res.demanda_configurada
            else "Demanda não configurada (exibindo capacidade)"
        )
        self.lbl_resumo.setText(
            f"Piso 2h: {res.pior_dia_faixa_2h:.1f} • Pico: {res.pico_faixa_2h:.1f} • Mín. minuto: {res.minimo_minuto_global} • {status_dem}"
        )

        for f in faixas:
            bg, borda, fg, sit_txt = _ESTILO_SITUACAO[f.situacao]
            card = QFrame()
            card.setStyleSheet(
                f"QFrame {{ background-color: {bg}; border: 1px solid {borda}; border-radius: 6px; }}"
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(3, 3, 3, 3)
            cl.setSpacing(1)

            lbl_h = QLabel(f.rotulo.replace("h", ""))
            lbl_h.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_h.setStyleSheet(f"color: {PALETA['text_secondary']}; font-size: 9.5px; font-weight: 700; border: none;")

            lbl_v = QLabel(f"{f.trabalhando_media:.1f}")
            lbl_v.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_v.setStyleSheet(f"color: {fg}; font-size: 13px; font-weight: 800; border: none;")

            dem_str = f"mín {f.demanda_minima}" if f.demanda_minima is not None else sit_txt
            lbl_d = QLabel(dem_str)
            lbl_d.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_d.setStyleSheet(f"color: {PALETA['text_muted']}; font-size: 9px; border: none;")

            cl.addWidget(lbl_h)
            cl.addWidget(lbl_v)
            cl.addWidget(lbl_d)

            card.setToolTip(
                f"<b>Faixa {f.rotulo}</b><br>"
                f"Trabalhando (média): <b>{f.trabalhando_media:.2f}</b><br>"
                f"Escaladas: {f.escaladas_media:.2f} | Em intervalo: {f.em_intervalo_media:.2f}<br>"
                f"Pior dia: {f.pior_dia_trabalhando:.2f} | Minuto mais crítico: {f.minimo_minuto_critico}<br>"
                f"Demanda mínima: {f.demanda_minima if f.demanda_minima is not None else 'Não definida'} ({f.situacao.value})"
            )
            self._lay_faixas.addWidget(card, 1)
