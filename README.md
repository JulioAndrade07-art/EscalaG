# EscalaBlocos — Sistema Inteligente de Escalas de Trabalho em Blocos

Aplicativo desktop **100% offline** para Windows (Python 3.12+ / PySide6 / SQLite) destinado à criação, edição visual em blocos, validação trabalhista configurável (JSON), comparação de modelos (A até G), simulação "E Se?", geração automática de rodízios e exportação profissional em PDF e Excel.

## Funcionalidades Concluídas (Fases 1 a 7)

- **MONTAR (Editor Interativo em Blocos)**: Grade multi-semana em `QGraphicsScene`/`QGraphicsView` com peças arrastáveis, encaixe magnético, redimensionamento em passos de 15 minutos, sub-peça visual de intervalo intrajornada, animação de rejeição com explicação da regra violada, multi-seleção, copiar/colar, Undo/Redo, bloqueio de células, painel de qualidade 0–100 (semáforo + trava jurídica) e régua inferior de cobertura assistencial.
- **BIBLIOTECA (Modelos A até G)**: Catálogo completo com miniaturas visuais da grade, KPIs, matriz consolidada, comparador lado a lado e botão **ABRIR NO EDITOR** (clonagem não destrutiva).
- **FLUXO E RELATÓRIOS**: Fluxo do Dia 05h–21h (gráfico Matplotlib + tabela), Fluxo do Rodízio Animado (Play/Pause, velocidade, destaque de técnica), Justiça na Distribuição, Simulador "E Se?" (faltas, férias, troca de turno, deslocamento, aumento de demanda, transferência de folga com sugestões estritamente conformes), Gerador Automático de Rodízios (com diagnóstico de inviabilidade) e Exportação **PDF A4 Paisagem** (ReportLab) e **Excel editável 10 abas** (openpyxl).
- **CONFIGURAÇÕES**: CRUD completo de profissionais, turnos configuráveis, regras trabalhistas JSON com preservação de histórico/vigências (EC 141/2026 + CLT), feriados e backups SQLite locais.
- **EMPACOTAMENTO WINDOWS OFFLINE**: Script `build_exe.py` com ícone próprio e geração de executável independente via PyInstaller (`EscalaBlocos.exe`).

## Como Executar em Modo Desenvolvimento

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m escala_app.main
```

## Como Rodar Todos os Testes (23 testes)

```powershell
python -m pytest escala_app/testes -v
```

## Como Gerar o Executável Windows Offline

```powershell
python build_exe.py
# Ou arquivo único:
python build_exe.py --onefile
```

Consulte também a documentação técnica e o manual em:
- `escala_app/docs/arquitetura.md`
- `escala_app/docs/regras.md`
- `escala_app/docs/manual.md`
- `escala_app/docs/referencia_escalas_ag.md`
