"""Exportação profissional de escalas em PDF A4 paisagem via ReportLab."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from escala_app.config import DIAS_SEMANA
from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import Escala, Semaforo, TipoBloco
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import formatar_duracao, min_relogio_para_hm
from escala_app.dominio.validacao import validar_escala


def _cor_pdf_hex(hex_str: str, fallback: str = "#E2E8F0") -> colors.Color:
    try:
        return colors.HexColor(hex_str)
    except Exception:
        return colors.HexColor(fallback)


def _cor_suave_para_impressao(tipo: TipoBloco, hex_orig: str) -> colors.Color:
    if tipo == TipoBloco.FOLGA:
        return colors.HexColor("#E5E7EB")
    if tipo == TipoBloco.FOLGA_COMPENSATORIA:
        return colors.HexColor("#D1D5DB")
    if tipo == TipoBloco.FERIADO:
        return colors.HexColor("#FECACA")
    if tipo == TipoBloco.FERIAS:
        return colors.HexColor("#A7F3D0")
    if tipo == TipoBloco.AFASTAMENTO:
        return colors.HexColor("#FDE68A")
    # Clareia a cor do turno para manter ótima legibilidade na impressão
    c = _cor_pdf_hex(hex_orig, "#BFDBFE")
    r = c.red * 0.35 + 0.65
    g = c.green * 0.35 + 0.65
    b = c.blue * 0.35 + 0.65
    return colors.Color(r, g, b)


def exportar_escala_pdf(
    escala: Escala,
    regras: ConjuntoRegras,
    caminho_saida: Path,
) -> Path:
    """Gera documento PDF A4 paisagem completo com grade por semana, legenda, resumo e alertas."""
    caminho_saida = Path(caminho_saida)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)

    validacao = validar_escala(escala, regras)
    cobertura = calcular_cobertura_escala(escala)
    pontuacao = calcular_pontuacao_escala(escala, regras, validacao, cobertura)
    gerado_em = datetime.now().strftime("%d/%m/%Y %H:%M")

    def _cabecalho_rodape(canvas, doc):
        canvas.saveState()
        largura, altura = landscape(A4)
        # Cabeçalho discreto
        canvas.setFillColor(colors.HexColor("#1E1B2E"))
        canvas.rect(0, altura - 14 * mm, largura, 14 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(12 * mm, altura - 9 * mm, f"EscalaBlocos — {escala.nome}")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(
            largura - 12 * mm,
            altura - 9 * mm,
            f"Versão {escala.versao_atual} | Regras {escala.versao_regras_aplicada} | Gerado em {gerado_em}",
        )
        # Rodapé com paginação
        canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
        canvas.line(12 * mm, 11 * mm, largura - 12 * mm, 11 * mm)
        canvas.setFillColor(colors.HexColor("#475569"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(
            12 * mm,
            6.5 * mm,
            f"Período: {escala.data_inicio.strftime('%d/%m/%Y')} a {escala.data_fim.strftime('%d/%m/%Y')} "
            f"| Ciclo: {escala.ciclo_repeticao_semanas} sem. | Status: {pontuacao.selo_conformidade} ({pontuacao.nota_final:.1f}/100)",
        )
        canvas.drawRightString(largura - 12 * mm, 6.5 * mm, f"Página {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(caminho_saida),
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=18 * mm,
        bottomMargin=15 * mm,
        title=escala.nome,
        author="EscalaBlocos",
    )

    styles = getSampleStyleSheet()
    st_titulo = ParagraphStyle("Titulo", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1E1B2E"), spaceAfter=4)
    st_sub = ParagraphStyle("Sub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#334155"), spaceAfter=6)
    st_peq = ParagraphStyle("Peq", parent=styles["Normal"], fontSize=7.5, textColor=colors.HexColor("#334155"), leading=10)

    elementos = []
    mapa = escala.mapa_atribuicoes()

    # Informações gerais + Legenda
    elementos.append(Paragraph(f"<b>{escala.nome}</b>", st_titulo))
    elementos.append(
        Paragraph(
            f"Período: <b>{escala.data_inicio.strftime('%d/%m/%Y')}</b> a <b>{escala.data_fim.strftime('%d/%m/%Y')}</b> "
            f"({escala.num_semanas} semana(s), ciclo de {escala.ciclo_repeticao_semanas} semana(s)) | "
            f"Regime: <b>{escala.regime_padrao}</b> | Equipe: <b>{len(escala.profissionais)} profissionais</b> | "
            f"Situação: <b>{pontuacao.selo_conformidade}</b> (Nota operacional: {pontuacao.nota_final:.1f}/100)",
            st_sub,
        )
    )

    # Tabela de legenda dos turnos
    leg_itens = ["Legenda:"]
    for t in escala.turnos:
        leg_itens.append(
            f"{t.codigo} ({min_relogio_para_hm(t.hora_inicio_min)}–{min_relogio_para_hm(t.hora_fim_min)}, iv {t.intervalo_min}m)"
        )
    leg_itens.extend(["F = Folga", "FC = Folga Comp.", "FER = Feriado", "FÉR = Férias", "AFA = Afastamento"])
    elementos.append(Paragraph(" &nbsp;|&nbsp; ".join(leg_itens), st_peq))
    elementos.append(Spacer(1, 3 * mm))

    # Grade semana a semana (1 semana por bloco de tabela para máxima legibilidade)
    for sem_idx in range(escala.num_semanas):
        if sem_idx > 0:
            elementos.append(PageBreak())
        d0 = escala.data_inicio + timedelta(days=sem_idx * 7)
        d6 = d0 + timedelta(days=6)
        elementos.append(
            Paragraph(
                f"<b>Semana {escala.semana_inicial + sem_idx}</b> — {d0.strftime('%d/%m/%Y')} a {d6.strftime('%d/%m/%Y')}",
                st_titulo,
            )
        )

        cabecalho = ["Cód", "Profissional"]
        datas_sem = [d0 + timedelta(days=i) for i in range(7)]
        for d in datas_sem:
            cabecalho.append(f"{DIAS_SEMANA[d.weekday()]}\n{d.strftime('%d/%m')}")
        cabecalho.extend(["Dias", "Horas", "Status"])

        linhas = [cabecalho]
        estilo = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E234E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.5),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("ALIGN", (1, 1), (1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("FONTSIZE", (0, 1), (-1, -1), 7.2),
            ("ROWBACKGROUNDS", (0, 1), (1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]

        for r_idx, p in enumerate(escala.profissionais, start=1):
            j = validacao.jornadas.get(p.id)
            sem_res = j.semanas[sem_idx] if (j and sem_idx < len(j.semanas)) else None
            linha = [p.codigo, p.nome[:20]]
            for c_idx, d in enumerate(datas_sem, start=2):
                a = mapa.get((p.id, d))
                if a is None:
                    linha.append("—")
                    continue
                txt = a.rotulo or a.tipo_bloco.value
                if a.tipo_bloco == TipoBloco.TURNO and a.intervalos:
                    iv = a.intervalos[0]
                    iv_ini = (a.hora_inicio_min or 0) + iv.inicio_offset_min
                    txt = f"{txt}\n(iv {min_relogio_para_hm(iv_ini)})"
                linha.append(txt)
                bg = _cor_suave_para_impressao(a.tipo_bloco, a.cor_hex)
                estilo.append(("BACKGROUND", (c_idx, r_idx), (c_idx, r_idx), bg))
                sem_cel = validacao.semaforo_celulas.get((p.id, d), Semaforo.CINZA)
                if sem_cel == Semaforo.VERMELHO:
                    estilo.append(("TEXTCOLOR", (c_idx, r_idx), (c_idx, r_idx), colors.HexColor("#991B1B")))
                    estilo.append(("FONTNAME", (c_idx, r_idx), (c_idx, r_idx), "Helvetica-Bold"))

            dias_t = sem_res.dias_trabalhados if sem_res else 0
            horas_t = formatar_duracao(sem_res.horas_efetivas_min) if sem_res else "0h00"
            st_p = validacao.semaforo_profissionais.get(p.id, Semaforo.CINZA).value.upper()
            linha.extend([str(dias_t), horas_t, st_p])
            linhas.append(linha)

        col_widths = [14 * mm, 36 * mm] + [24 * mm] * 7 + [12 * mm, 16 * mm, 21 * mm]
        tbl = Table(linhas, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(TableStyle(estilo))
        elementos.append(tbl)

    # Página final: Resumo de horas, Cobertura e Alertas
    elementos.append(PageBreak())
    elementos.append(Paragraph("<b>Resumo Consolidado de Horas, Cobertura e Conformidade</b>", st_titulo))

    # Tabela de cobertura 2h
    cob_rows = [["Faixa (2h)", "Escaladas (méd)", "Intervalo (méd)", "Trabalhando (méd)", "Pior dia", "Mín. minuto", "Demanda mín.", "Situação"]]
    for f in cobertura.faixas_2h:
        cob_rows.append([
            f.rotulo,
            f"{f.escaladas_media:.1f}",
            f"{f.em_intervalo_media:.1f}",
            f"{f.trabalhando_media:.1f}",
            f"{f.pior_dia_trabalhando:.1f}",
            str(f.minimo_minuto_critico),
            str(f.demanda_minima) if f.demanda_minima is not None else "Não definida",
            f.situacao.value.replace("_", " ").title(),
        ])
    tbl_cob = Table(cob_rows, colWidths=[28 * mm, 30 * mm, 30 * mm, 34 * mm, 24 * mm, 24 * mm, 30 * mm, 34 * mm], repeatRows=1)
    tbl_cob.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E234E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ])
    )
    elementos.append(tbl_cob)
    elementos.append(Spacer(1, 5 * mm))

    # Alertas relevantes (agrupados / top 25)
    elementos.append(Paragraph("<b>Alertas e Pendências de Validação</b>", st_titulo))
    if not validacao.alertas:
        elementos.append(Paragraph("Nenhuma irregularidade ou alerta registrado para as regras configuradas.", st_sub))
    else:
        al_rows = [["Nível", "Regra", "Prof.", "Data", "Descrição"]]
        for al in validacao.alertas[:25]:
            al_rows.append([
                al.nivel.value.upper(),
                al.regra_id,
                al.profissional_codigo or "Geral",
                al.data.strftime("%d/%m/%Y") if al.data else "—",
                Paragraph(al.mensagem, st_peq),
            ])
        tbl_al = Table(al_rows, colWidths=[22 * mm, 44 * mm, 18 * mm, 24 * mm, 155 * mm], repeatRows=1)
        tbl_al.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E234E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ])
        )
        elementos.append(tbl_al)

    elementos.append(Spacer(1, 4 * mm))
    elementos.append(Paragraph(f"<i>{pontuacao.aviso_juridico}</i>", st_peq))

    doc.build(elementos, onFirstPage=_cabecalho_rodape, onLaterPages=_cabecalho_rodape)
    return caminho_saida
