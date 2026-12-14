"""Canvas Matplotlib em estilo claro e leve para Fluxo do Dia e Justiça na Distribuição."""

from __future__ import annotations

import matplotlib
matplotlib.use("QtAgg")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np

from escala_app.dominio.cobertura import FluxoMinutoDia
from escala_app.dominio.jornada import ResumoJornadaProfissional
from escala_app.ui.temas.escuro import PALETA


def _estilizar_eixo(ax) -> None:
    ax.set_facecolor("#FFFFFF")
    ax.tick_params(colors=PALETA["text_secondary"], labelsize=8.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(PALETA["border"])
    ax.spines["bottom"].set_color(PALETA["border"])
    ax.grid(axis="y", color="#E2E8F0", linestyle="--", alpha=0.8)
    ax.set_axisbelow(True)


class GraficoFluxoDiaCanvas(FigureCanvasQTAgg):
    """Linha do tempo 05h–21h em cores leves: trabalhando, intervalo e demanda mínima."""

    def __init__(self, parent=None) -> None:
        self.fig = Figure(figsize=(8, 2.9), dpi=100, facecolor="#FFFFFF")
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)

    def plotar(self, fluxo: FluxoMinutoDia) -> None:
        self.ax.clear()
        _estilizar_eixo(self.ax)

        horas = list(range(fluxo.hora_inicio, fluxo.hora_fim))
        labels = [f"{h:02d}h" for h in horas]
        trab = [fluxo.trabalhando_por_hora.get(h, 0.0) for h in horas]
        interv = [fluxo.em_intervalo_por_hora.get(h, 0.0) for h in horas]
        dem = [fluxo.demanda_por_hora.get(h) for h in horas]

        x = np.arange(len(horas))
        self.ax.bar(x, trab, width=0.64, color="#818CF8", label="Trabalhando (efetivo)")
        self.ax.bar(x, interv, width=0.64, bottom=trab, color="#FDE68A", edgecolor="#F59E0B", linewidth=0.6, label="Em intervalo")

        if any(d is not None for d in dem):
            y_dem = [d if d is not None else np.nan for d in dem]
            self.ax.step(x, y_dem, where="mid", color="#EF4444", linewidth=2.0, label="Demanda mínima")

        for i, val in enumerate(trab):
            self.ax.text(i, val + 0.18, f"{val:.1f}", ha="center", va="bottom", color="#1E293B", fontsize=7.5, fontweight="bold")

        topo_max = max((t + iv for t, iv in zip(trab, interv)), default=1.0)
        if any(d is not None for d in dem):
            topo_max = max(topo_max, max(d for d in dem if d is not None))
        self.ax.set_ylim(0, max(1.0, topo_max) * 1.18)

        self.ax.set_xticks(x)
        self.ax.set_xticklabels(labels)
        self.ax.set_ylabel("Profissionais", color=PALETA["text_secondary"], fontsize=9)
        self.ax.set_title(
            f"Fluxo Assistencial — {fluxo.data.strftime('%d/%m/%Y')} ({fluxo.hora_inicio:02d}h às {fluxo.hora_fim:02d}h)",
            color=PALETA["text_primary"],
            fontsize=10.5,
            fontweight="bold",
            pad=8,
        )
        self.ax.legend(
            loc="upper right",
            facecolor="#FFFFFF",
            edgecolor=PALETA["border"],
            labelcolor=PALETA["text_primary"],
            fontsize=8,
        )
        self.fig.tight_layout()
        self.draw()


class GraficoJusticaCanvas(FigureCanvasQTAgg):
    """Gráfico claro e limpo de justiça na distribuição por profissional."""

    def __init__(self, parent=None) -> None:
        self.fig = Figure(figsize=(8, 3.0), dpi=100, facecolor="#FFFFFF")
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)

    def plotar(self, jornadas: list[ResumoJornadaProfissional], metrica: str = "domingos") -> None:
        self.ax.clear()
        _estilizar_eixo(self.ax)

        if not jornadas:
            self.draw()
            return

        cods = [j.codigo for j in jornadas]
        if metrica == "domingos":
            vals = [j.domingos_trabalhados for j in jornadas]
            titulo = "Domingos Trabalhados por Profissional"
            cor = "#818CF8"
            unid = "domingos"
        elif metrica == "folgas":
            vals = [j.total_dias_folga for j in jornadas]
            titulo = "Folgas Recebidas no Ciclo"
            cor = "#4ADE80"
            unid = "folgas"
        elif metrica == "horas":
            vals = [round(j.total_horas_efetivas_min / 60.0, 1) for j in jornadas]
            titulo = "Total de Horas Efetivas no Ciclo"
            cor = "#60A5FA"
            unid = "horas"
        elif metrica == "fds":
            vals = [j.domingos_trabalhados + j.sabados_trabalhados for j in jornadas]
            titulo = "Dias de Final de Semana Trabalhados (Sáb + Dom)"
            cor = "#38BDF8"
            unid = "dias"
        else:
            vals = [j.feriados_trabalhados for j in jornadas]
            titulo = "Feriados Trabalhados"
            cor = "#F87171"
            unid = "feriados"

        x = np.arange(len(cods))
        media = float(np.mean(vals)) if vals else 0.0
        self.ax.bar(x, vals, width=0.62, color=cor)
        self.ax.axhline(media, color="#D97706", linestyle="--", linewidth=1.6, label=f"Média: {media:.2f} {unid}")

        self.ax.set_xticks(x)
        self.ax.set_xticklabels(cods, rotation=45 if len(cods) > 12 else 0, fontsize=8)
        self.ax.set_ylabel(unid.title(), color=PALETA["text_secondary"], fontsize=9)
        self.ax.set_title(titulo, color=PALETA["text_primary"], fontsize=10.5, fontweight="bold", pad=8)
        self.ax.legend(
            loc="upper right",
            facecolor="#FFFFFF",
            edgecolor=PALETA["border"],
            labelcolor=PALETA["text_primary"],
            fontsize=8,
        )
        self.fig.tight_layout()
        self.draw()
