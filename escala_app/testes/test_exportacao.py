"""Testes de persistência SQLite, versionamento, backup/restauração e exportação PDF/Excel."""

from pathlib import Path
from openpyxl import load_workbook

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.modelos import TipoBloco
from escala_app.dominio.regras import carregar_conjunto_regras
from escala_app.servicos.exportar_excel import exportar_escala_excel
from escala_app.servicos.exportar_pdf import exportar_escala_pdf
from escala_app.servicos.importar import inicializar_banco_com_modelos
from escala_app.servicos.versionamento import comparar_versoes_salvas, restaurar_versao


def test_persistencia_versionamento_e_backup(tmp_path: Path):
    db_file = tmp_path / "teste.db"
    repo = RepositorioSQLite(db_file)
    modelos = inicializar_banco_com_modelos(repo)
    assert len(modelos) == 8

    ativas = repo.listar_escalas(apenas_modelos=False)
    assert len(ativas) == 1
    esc = ativas[0]
    assert esc.versao_atual == 1

    # Altera uma célula e salva versão 2
    alvo = esc.atribuicoes[0]
    rotulo_v1 = alvo.rotulo
    alvo.tipo_bloco = TipoBloco.FERIAS
    alvo.rotulo = "FÉR"
    v2 = repo.salvar_escala(esc, tipo_alteracao="edicao_manual", descricao_versao="Versão 2: férias teste")
    assert v2 == 2

    # Compara v1 x v2
    comp = comparar_versoes_salvas(repo, esc.id, 1, 2)
    assert comp.total_alteracoes >= 1

    # Backup e restauração de versão
    bkp = repo.criar_backup(tmp_path / "backups")
    assert bkp.exists() and bkp.stat().st_size > 0

    restaurada = restaurar_versao(repo, esc.id, 1)
    assert restaurada.versao_atual == 3
    assert restaurada.atribuicoes[0].rotulo == rotulo_v1

    # Reabre banco do disco simulando fechar/abrir app
    repo2 = RepositorioSQLite(db_file)
    carregada = repo2.carregar_escala(esc.id)
    assert carregada is not None
    assert carregada.versao_atual == 3


def test_exportacao_pdf_e_excel_editavel(tmp_path: Path):
    regras = carregar_conjunto_regras()
    repo = RepositorioSQLite(tmp_path / "exp.db")
    inicializar_banco_com_modelos(repo)
    esc = repo.listar_escalas(apenas_modelos=False)[0]
    # Reduz para 2 semanas no teste de exportação para rapidez mantendo multi-página
    esc.num_semanas = 2

    pdf_path = exportar_escala_pdf(esc, regras, tmp_path / "escala.pdf")
    assert pdf_path.exists()
    cabecalho_pdf = pdf_path.read_bytes()[:5]
    assert cabecalho_pdf == b"%PDF-"
    assert pdf_path.stat().st_size > 3000

    xlsx_path = exportar_escala_excel(esc, regras, tmp_path / "escala.xlsx")
    assert xlsx_path.exists()
    wb = load_workbook(xlsx_path)
    assert len(wb.sheetnames) == 10
    assert "1_Escala_Completa" in wb.sheetnames
    assert "9_Cobertura_Horario" in wb.sheetnames
    assert "10_Info_Ciclo" in wb.sheetnames
    ws4 = wb["4_Horas_Trabalhadas"]
    assert str(ws4.cell(row=2, column=5).value).startswith("=SUM(")
