"""Exportação editável em Excel (.xlsx) com 10 abas estruturadas via openpyxl."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from escala_app.config import DIAS_SEMANA
from escala_app.dominio.cobertura import calcular_cobertura_escala
from escala_app.dominio.modelos import Escala, Semaforo, TipoBloco
from escala_app.dominio.pontuacao import calcular_pontuacao_escala
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.tempo import datas_da_escala, formatar_duracao, min_relogio_para_hm
from escala_app.dominio.validacao import validar_escala

_FILL_HEADER = PatternFill("solid", fgColor="2E234E")
_FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
_FONT_BODY = Font(name="Calibri", size=10, color="1E293B")
_FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="1E293B")
_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)
_ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
_ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _estilizar_cabecalho(ws, num_cols: int, linha: int = 1) -> None:
    ws.row_dimensions[linha].height = 24
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=linha, column=col)
        cell.fill = _FILL_HEADER
        cell.font = _FONT_HEADER
        cell.alignment = _ALIGN_CENTER
        cell.border = _BORDER


def _auto_ajustar_colunas(ws, min_w: int = 10, max_w: int = 38) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        maior = min_w
        for c in col_cells:
            val = str(c.value or "")
            linhas = val.split("\n")
            maior = max(maior, max((len(l) for l in linhas), default=0) + 3)
        ws.column_dimensions[col_letter].width = min(max_w, maior)


def _fill_bloco(tipo: TipoBloco, hex_cor: str) -> PatternFill:
    if tipo == TipoBloco.FOLGA:
        return PatternFill("solid", fgColor="E5E7EB")
    if tipo == TipoBloco.FOLGA_COMPENSATORIA:
        return PatternFill("solid", fgColor="D1D5DB")
    if tipo == TipoBloco.FERIADO:
        return PatternFill("solid", fgColor="FECACA")
    if tipo == TipoBloco.FERIAS:
        return PatternFill("solid", fgColor="A7F3D0")
    if tipo == TipoBloco.AFASTAMENTO:
        return PatternFill("solid", fgColor="FDE68A")
    # Tom pastel legível derivado da cor do turno
    clean = hex_cor.lstrip("#")
    if len(clean) == 6:
        try:
            r = int(int(clean[0:2], 16) * 0.35 + 255 * 0.65)
            g = int(int(clean[2:4], 16) * 0.35 + 255 * 0.65)
            b = int(int(clean[4:6], 16) * 0.35 + 255 * 0.65)
            return PatternFill("solid", fgColor=f"{r:02X}{g:02X}{b:02X}")
        except ValueError:
            pass
    return PatternFill("solid", fgColor="DBEAFE")


def exportar_escala_excel(
    escala: Escala,
    regras: ConjuntoRegras,
    caminho_saida: Path,
) -> Path:
    """Exporta pasta de trabalho Excel (.xlsx) editável com todas as 10 abas especificadas."""
    caminho_saida = Path(caminho_saida)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)

    validacao = validar_escala(escala, regras)
    cobertura = calcular_cobertura_escala(escala)
    pontuacao = calcular_pontuacao_escala(escala, regras, validacao, cobertura)
    datas = datas_da_escala(escala.data_inicio, escala.num_semanas)
    mapa = escala.mapa_atribuicoes()

    wb = Workbook()

    # 1. Escala completa
    ws1 = wb.active
    ws1.title = "1_Escala_Completa"
    cab1 = ["Código", "Profissional", "Regime"] + [
        f"{DIAS_SEMANA[d.weekday()]} {d.strftime('%d/%m')}" for d in datas
    ]
    ws1.append(cab1)
    _estilizar_cabecalho(ws1, len(cab1))
    ws1.freeze_panes = "D2"

    for p in escala.profissionais:
        linha = [p.codigo, p.nome, p.regime_jornada]
        for d in datas:
            a = mapa.get((p.id, d))
            linha.append(a.rotulo if a else "")
        ws1.append(linha)
        r_num = ws1.max_row
        for c_i in range(1, 4):
            cell = ws1.cell(row=r_num, column=c_i)
            cell.font = _FONT_BOLD if c_i == 1 else _FONT_BODY
            cell.alignment = _ALIGN_CENTER if c_i != 2 else _ALIGN_LEFT
            cell.border = _BORDER
        for idx_d, d in enumerate(datas, start=4):
            cell = ws1.cell(row=r_num, column=idx_d)
            cell.alignment = _ALIGN_CENTER
            cell.border = _BORDER
            cell.font = _FONT_BODY
            a = mapa.get((p.id, d))
            if a is not None:
                cell.fill = _fill_bloco(a.tipo_bloco, a.cor_hex)
    _auto_ajustar_colunas(ws1, min_w=10, max_w=24)

    # 2. Resumo por técnica
    ws2 = wb.create_sheet("2_Resumo_Tecnica")
    cab2 = [
        "Código", "Profissional", "Regime", "Dias Trab.", "Folgas", "Horas Efetivas (h)",
        "Média Semanal (h)", "Máx. Consecutivos", "Domingos Trab.", "Sábados Trab.",
        "Feriados Trab.", "Status",
    ]
    ws2.append(cab2)
    _estilizar_cabecalho(ws2, len(cab2))
    for p in escala.profissionais:
        j = validacao.jornadas.get(p.id)
        if j is None:
            continue
        ws2.append([
            p.codigo, p.nome, p.regime_jornada, j.total_dias_trabalhados, j.total_dias_folga,
            round(j.total_horas_efetivas_min / 60.0, 2),
            round(j.media_semanal_efetiva_min / 60.0, 2),
            j.max_dias_consecutivos, j.domingos_trabalhados, j.sabados_trabalhados,
            j.feriados_trabalhados,
            validacao.semaforo_profissionais.get(p.id, Semaforo.CINZA).value.upper(),
        ])
    _auto_ajustar_colunas(ws2)

    # 3. Resumo semanal
    ws3 = wb.create_sheet("3_Resumo_Semanal")
    cab3 = ["Semana", "Código", "Profissional", "Início", "Fim", "Dias Trab.", "Folgas", "Horas Efetivas (h)", "Trabalhou Dom."]
    ws3.append(cab3)
    _estilizar_cabecalho(ws3, len(cab3))
    for p in escala.profissionais:
        j = validacao.jornadas.get(p.id)
        if not j:
            continue
        for s in j.semanas:
            ws3.append([
                s.semana_indice, p.codigo, p.nome,
                s.data_inicio.strftime("%d/%m/%Y"), s.data_fim.strftime("%d/%m/%Y"),
                s.dias_trabalhados, s.dias_folga,
                round(s.horas_efetivas_min / 60.0, 2),
                "Sim" if s.trabalhou_domingo else "Não",
            ])
    _auto_ajustar_colunas(ws3)

    # 4. Horas trabalhadas (com fórmulas Excel!)
    ws4 = wb.create_sheet("4_Horas_Trabalhadas")
    cab4 = ["Código", "Profissional"] + [f"Sem {i+1} (h)" for i in range(escala.num_semanas)] + ["Total (h)", "Média Semanal (h)"]
    ws4.append(cab4)
    _estilizar_cabecalho(ws4, len(cab4))
    for p in escala.profissionais:
        j = validacao.jornadas.get(p.id)
        if not j:
            continue
        r_idx = ws4.max_row + 1
        vals = [p.codigo, p.nome] + [round(s.horas_efetivas_min / 60.0, 2) for s in j.semanas]
        col_ini = get_column_letter(3)
        col_fim = get_column_letter(2 + len(j.semanas))
        vals.append(f"=SUM({col_ini}{r_idx}:{col_fim}{r_idx})")
        vals.append(f"=AVERAGE({col_ini}{r_idx}:{col_fim}{r_idx})")
        ws4.append(vals)
    _auto_ajustar_colunas(ws4)

    # 5. Folgas
    ws5 = wb.create_sheet("5_Folgas")
    cab5 = ["Código", "Profissional", "Total Folgas", "Média Folgas/Sem", "Datas de Folga"]
    ws5.append(cab5)
    _estilizar_cabecalho(ws5, len(cab5))
    for p in escala.profissionais:
        datas_f = [
            d.strftime("%d/%m")
            for d in datas
            if (p.id, d) in mapa and mapa[(p.id, d)].tipo_bloco.eh_descanso_semanal
        ]
        ws5.append([p.codigo, p.nome, len(datas_f), round(len(datas_f) / max(1, escala.num_semanas), 2), ", ".join(datas_f)])
    _auto_ajustar_colunas(ws5)

    # 6. Domingos
    ws6 = wb.create_sheet("6_Domingos")
    cab6 = ["Código", "Profissional", "Domingos Trabalhados", "Domingos de Folga", "% Domingos Trab."]
    ws6.append(cab6)
    _estilizar_cabecalho(ws6, len(cab6))
    for p in escala.profissionais:
        j = validacao.jornadas.get(p.id)
        if not j:
            continue
        dom_f = max(0, j.total_domingos_ciclo - j.domingos_trabalhados)
        pct = round((j.domingos_trabalhados / j.total_domingos_ciclo) * 100.0, 1) if j.total_domingos_ciclo else 0.0
        ws6.append([p.codigo, p.nome, j.domingos_trabalhados, dom_f, f"{pct:.1f}%"])
    _auto_ajustar_colunas(ws6)

    # 7. Feriados
    ws7 = wb.create_sheet("7_Feriados")
    cab7 = ["Data", "Feriado", "Âmbito", "Profissionais Escaladas", "Regra"]
    ws7.append(cab7)
    _estilizar_cabecalho(ws7, len(cab7))
    for d in datas:
        fer = regras.eh_feriado(d)
        if fer is not None:
            escaladas = [
                p.codigo for p in escala.profissionais
                if (p.id, d) in mapa and mapa[(p.id, d)].tipo_bloco == TipoBloco.TURNO
            ]
            ws7.append([d.strftime("%d/%m/%Y"), fer.nome, fer.ambito, ", ".join(escaladas) or "Nenhuma", fer.regra])
    _auto_ajustar_colunas(ws7)

    # 8. Alertas
    ws8 = wb.create_sheet("8_Alertas")
    cab8 = ["Nível", "Regra ID", "Título", "Profissional", "Data", "Mensagem", "Alternativa", "Referência"]
    ws8.append(cab8)
    _estilizar_cabecalho(ws8, len(cab8))
    for al in validacao.alertas:
        ws8.append([
            al.nivel.value.upper(),
            al.regra_id,
            al.titulo,
            al.profissional_codigo or "Geral",
            al.data.strftime("%d/%m/%Y") if al.data else "",
            al.mensagem,
            al.alternativa,
            al.referencia_normativa,
        ])
    _auto_ajustar_colunas(ws8)

    # 9. Cobertura por horário
    ws9 = wb.create_sheet("9_Cobertura_Horario")
    cab9 = ["Faixa (1h)", "Escaladas (méd)", "Em Intervalo (méd)", "Trabalhando (méd)", "Pior Dia", "Mín. Minuto", "Demanda Mín.", "Situação"]
    ws9.append(cab9)
    _estilizar_cabecalho(ws9, len(cab9))
    for f in cobertura.faixas_1h:
        ws9.append([
            f.rotulo, f.escaladas_media, f.em_intervalo_media, f.trabalhando_media,
            f.pior_dia_trabalhando, f.minimo_minuto_critico,
            f.demanda_minima if f.demanda_minima is not None else "Não definida",
            f.situacao.value,
        ])
    _auto_ajustar_colunas(ws9)

    # 10. Informações do ciclo
    ws10 = wb.create_sheet("10_Info_Ciclo")
    cab10 = ["Parâmetro", "Valor"]
    ws10.append(cab10)
    _estilizar_cabecalho(ws10, 2)
    infos = [
        ("Nome da escala", escala.nome),
        ("ID da escala", escala.id),
        ("Versão da escala", escala.versao_atual),
        ("Conjunto de regras aplicado", escala.versao_regras_aplicada),
        ("Data de início", escala.data_inicio.strftime("%d/%m/%Y")),
        ("Data de encerramento", escala.data_fim.strftime("%d/%m/%Y")),
        ("Quantidade de semanas", escala.num_semanas),
        ("Ciclo de repetição (semanas)", escala.ciclo_repeticao_semanas),
        ("Regime padrão", escala.regime_padrao),
        ("Quantidade de profissionais", len(escala.profissionais)),
        ("Semáforo geral", validacao.semaforo_geral.value.upper()),
        ("Selo de conformidade", pontuacao.selo_conformidade),
        ("Nota de qualidade (0-100)", pontuacao.nota_final),
        ("Dimensões não avaliadas", "; ".join(pontuacao.dimensoes_nao_avaliadas) or "Nenhuma"),
        ("Aviso jurídico", pontuacao.aviso_juridico),
        ("Gerado em", datetime.now().strftime("%d/%m/%Y %H:%M:%S")),
    ]
    for k, v in infos:
        ws10.append([k, v])
    _auto_ajustar_colunas(ws10, max_w=65)

    wb.save(str(caminho_saida))
    return caminho_saida
