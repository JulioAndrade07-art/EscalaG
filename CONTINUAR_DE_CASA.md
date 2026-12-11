# Plano de Continuação em Casa — EscalaBlocos

**Repositório GitHub:** `https://github.com/JulioAndrade07-art/EscalaG.git`  
**Data do checkpoint:** 11/12/2026  
**Progresso geral:** Backend 100% pronto e testado (21/21 testes verdes) + núcleo do editor gráfico em `QGraphicsScene` pronto. Faltam os painéis/telas da UI, testes de interface e empacotamento `.exe`.

---

## 1. O Que Já Foi Feito (100% Pronto e Testado)

### Fase 1 — Análise, Referência A–G e Documentação ✅
- Documento original analisado: `Escalas de trabalho — 20 técnicas de enfermagem (05h–21h).docx` (referência consolidada salva em `escala_app/docs/referencia_escalas_ag.md` para não depender do arquivo na pasta Downloads).
- Documentação criada:
  - `escala_app/docs/arquitetura.md`
  - `escala_app/docs/regras.md`
  - `escala_app/docs/referencia_escalas_ag.md`

### Fase 2 — Motor de Domínio, Regras JSON, SQLite e Serviços ✅
Todos os módulos abaixo estão implementados, desacoplados da UI e cobertos por testes:

1. **Configuração e caminhos (`escala_app/config.py`)**:
   - Suporte a modo desenvolvimento e empacotado PyInstaller (`sys.frozen`).
   - Fallback automático para `%LOCALAPPDATA%\EscalaBlocos\dados` caso a pasta `Documentos` esteja bloqueada pelo *Acesso a Pastas Controlado* do Windows Defender.
2. **Regras editáveis em JSON (`escala_app/dados/regras/`)**:
   - `jornada.json` (EC 141/2026 progressivo: 44h até 15/12/2026 → 42h de 16/12/2026 a 15/12/2027 → 40h a partir de 16/12/2027; teto diário 8h; liminar transitória 8h24 marcada como `pendente_validacao`; máx. 5 dias consecutivos).
   - `descanso.json` (interjornada 11h CLT art. 66; 2 repousos de 24h após 16/12/2026 somados às 11h: 1 folga = 35h, 2 folgas = 59h).
   - `intervalos.json` (1h para > 6h; 15 min para 4h–6h; desconto da jornada quando gozado).
   - `regimes_especiais.json` (12x36 condicional à CCT/ACT + hora noturna 22h–05h).
   - `convencoes.json` (status configurável de CCT/ACT da categoria).
   - `feriados.json` (feriados nacionais 2026–2027 + Lei 605/1949).
3. **Motor de domínio puro (`escala_app/dominio/`)**:
   - `modelos.py` — Dataclasses completas (`Profissional`, `Turno`, `IntervaloBloco`, `Atribuicao`, `FaixaDemanda`, `Escala`, `Semaforo`, `TipoBloco`, `ClassificacaoRegra`).
   - `tempo.py` — Cálculos reais de data/hora, suporte a turnos atravessando meia-noite, hora noturna, snap de 15 min.
   - `regras.py` — Carregamento JSON, filtragem por vigência/categoria/regime e atualização preservando versão anterior em `historico_regras.json`.
   - `jornada.py` — Horas diárias, semanais, acumuladas, dias consecutivos (inclusive fronteira de ciclo), domingos e feriados.
   - `descanso.py` — Interjornada real (ex.: 21h→05h = 8h < 11h), soma de repousos (21h + 2 folgas + 05h = 56h < 59h), avaliação de DSR semanal e 36h no 12x36.
   - `cobertura.py` — Cobertura minuto a minuto (faixas 1h e 2h), ondas de intervalo, fluxo do dia (quem entra, sai, trabalha, intervalo) e mapa de calor sem inventar demanda (`nao_avaliado` quando demanda vazia).
   - `validacao.py` — Semáforo `VERDE` / `AMARELO` / `VERMELHO` / `CINZA` por célula, profissional e escala + `validar_atribuicao_candidata()` para validação instantânea no Drag & Drop.
   - `pontuacao.py` — Nota 0–100 com 7 dimensões independentes, listagem de dimensões não avaliadas e trava obrigatória (escala irregular nunca recebe selo `CONFORME`).
   - `otimizacao.py` — Gerador automático de rodízios com separação entre restrições obrigatórias, condicionais e preferências + diagnóstico de inviabilidade.
4. **Persistência SQLite (`escala_app/dados/repositorio.py`)**:
   - Esquema relacional completo (profissionais, categorias, regimes, turnos, escalas, semanas, atribuições, intervalos, demanda, feriados, versões de regras, versões de escalas, simulações, histórico) + backup/restauração nativos do SQLite.
5. **Serviços (`escala_app/servicos/`)**:
   - `importar.py` — Importação fiel dos 8 modelos (**A, A-42, B, C, D, E, F, G**) validados contra a planilha/documento de referência:
     - `Modelo A`: **42h50** | `4.6–12.7` (pior `4.0`) | **VERMELHO (IRREGULAR)** — nota 34.2
     - `Modelo A-42`: **42h00** | `4.6–12.1` (pior `4.0`) | **AMARELO (CONDICIONAL)** — nota 62.8
     - `Modelo B`: **40h00** | `4.6–10.7` (pior `4.0`) | **VERDE (CONFORME)** — nota 98.3
     - `Modelo C`: **40h00** | `3.6–10.4` (pior `3.0`) | **VERDE (CONFORME)** — nota 97.8
     - `Modelo D`: **38h30** | `5.0–9.5` (pior `5.0`) | **AMARELO (CONDICIONAL 12x36)** — nota 82.2
     - `Modelo E`: **40h00** | `3.6–12.1` (pior `3.0`) | **VERDE (CONFORME)** — nota 96.3
     - `Modelo F`: **40h00** | `4.6–10.7` (pior `4.0`) | **VERDE (CONFORME)** — nota 98.3 (5/7 domingos todas)
     - `Modelo G`: **40h00** | `5.0–10.7` (pior `5.0`) | **VERDE (CONFORME)** — nota 98.6 (melhor piso)
   - `gerar_rodizio.py` — Padrões prontos (Rodízio F 7s, 5x2 mensal, Híbrido G 7s, 5x2 fixa, 12x36) + wrapper do otimizador.
   - `simulador.py` — Simulador "E Se?" completo (falta, férias, troca de turno, deslocamento de entrada, aumento de demanda, transferência de folga) com sugestões de substituição estritamente conformes.
   - `versionamento.py` — Comparação célula a célula entre versões, restauração sem perda de histórico e listagem de escalas afetadas por mudança de regra.
   - `exportar_pdf.py` — PDF profissional A4 paisagem (ReportLab) com grade semanal colorida, legenda, intervalos, cobertura, alertas, cabeçalho/rodapé e paginação.
   - `exportar_excel.py` — Excel editável `.xlsx` (openpyxl) com todas as **10 abas** e fórmulas `=SUM(...)`/`=AVERAGE(...)`.
6. **Testes automatizados (`escala_app/testes/`)**:
   - **21 testes passando** (`test_jornada.py`, `test_descanso.py`, `test_regras.py`, `test_cobertura.py`, `test_modelos_ag.py`, `test_rodizio.py`, `test_simulador.py`, `test_exportacao.py`).

### Fase 3 (Parte Inicial) — Núcleo Visual PySide6 ✅
- `escala_app/ui/temas/escuro.py` — Tema escuro profissional (grafite/preto/roxo) e tokens de semáforo com ícones/textos.
- `escala_app/ui/blocos/bloco_item.py` — `BlocoItem(QGraphicsObject)` com peça arredondada, sub-barra amarela de intervalo, badge de semáforo, ícone de bloqueio, alças de redimensionamento ±15 min e animação *shake* de rejeição.
- `escala_app/ui/blocos/cena_grade.py` — `CenaGradeEscala(QGraphicsScene)` + `VisualizadorGradeEscala(QGraphicsView)` com Drag & Drop da paleta e entre células, preview magnético colorido (verde/amarelo/vermelho), redimensionamento 15-min, multi-seleção, copiar/colar, menu contextual completo e bloqueio de célula.

---

## 2. O Que Falta Fazer (Roadmap Passo a Passo em Casa)

### Etapa A — Concluir Fase 3: Componentes e Tela MONTAR
Criar os arquivos:
1. `escala_app/ui/componentes/__init__.py`
2. `escala_app/ui/componentes/painel_paleta.py`
   - Painel esquerdo do editor: busca/filtro de profissionais, peças arrastáveis (`QDrag` com `MIME_BLOCO_PALETA`) para turnos configurados + descansos (Folga, Folga Comp., Feriado, Férias, Afastamento) + botão para aplicar peça nas células selecionadas + seletor de padrões predefinidos (`PADROES_DISPONIVEIS`).
3. `escala_app/ui/componentes/painel_qualidade.py`
   - Painel direito do editor: nota de qualidade 0–100, selo de conformidade, barras das 7 dimensões (explicitando dimensões não avaliadas), banner de feedback imediato do último encaixe/rejeição, detalhes da célula selecionada e lista clicável de alertas (clicar destaca a célula na grade).
4. `escala_app/ui/componentes/regua_cobertura.py`
   - Régua inferior (05h–21h): mapa de calor por faixa de 1h ou 2h (trabalhando vs demanda mínima), alternador Dia / Semana / Ciclo Completo e botão "Configurar Demanda".
5. `escala_app/ui/componentes/dialogos.py`
   - Diálogos modais: Editar Bloco/Turno/Intervalo (com passo de 15 min), Configurar Ciclo (data início, nº semanas, repetição, regime), Configurar Demanda por Faixa, Cadastrar/Editar Profissional, Cadastrar/Editar Turno, Editar Regra JSON (preservando histórico e vigência), Histórico e Comparador de Versões.
6. `escala_app/ui/telas/__init__.py` e `escala_app/ui/telas/tela_montar.py`
   - Junta os 3 painéis + régua inferior + barra de ferramentas (Salvar nova versão, Desfazer `Ctrl+Z`, Refazer `Ctrl+Y`, Duplicar Semana, Limpar Semana, Navegar Semana 1..N / Todas, Configurar Ciclo, Modo estrito vs livre, Exportar rápido).

### Etapa B — Fase 4: Tela BIBLIOTECA (Modelos A–G + Comparador)
7. `escala_app/ui/telas/tela_biblioteca.py`
   - Grade de cards dos modelos A, A-42, B, C, D, E, F e G com miniatura visual da grade (QPainter/mini-widget), nº semanas, horas semanais, folgas, domingos, cobertura (piso–pico), nota de qualidade e semáforo.
   - Botão **ABRIR NO EDITOR** (clona o modelo sem alterar o original e abre na tela MONTAR).
   - Aba/painel **Comparador lado a lado** (selecionar 2 ou mais modelos → tabela comparativa de jornada, cobertura por faixa, domingos, alertas e diferenças).

### Etapa C — Fases 5 e 6: Tela FLUXO E RELATÓRIOS + Gráficos + Tela CONFIGURAÇÕES + Janela Principal
8. `escala_app/ui/graficos/__init__.py` e `escala_app/ui/graficos/graficos_mpl.py`
   - Gráficos Matplotlib integrados (`FigureCanvasQTAgg`) no tema escuro:
     - Linha do tempo 05h–21h (trabalhando vs intervalo vs demanda).
     - Gráficos de Justiça na distribuição (domingos, feriados, folgas, horas, turnos por técnica — diferenças absolutas e percentuais).
9. `escala_app/ui/telas/tela_fluxo.py` (com sub-abas organizadas):
   - **Fluxo do Dia (05h–21h)**: seletor de data, gráfico + tabela hora a hora (quem trabalha, entra, sai, intervalo, cobertura).
   - **Fluxo do Rodízio (Animado)**: `QTimer` percorrendo semanas do ciclo com controles Play/Pause, Avançar, Retroceder, Velocidade e destaque de técnica específica.
   - **Justiça na Distribuição**: gráficos comparativos + tabela com diferenças absolutas/percentuais considerando férias/afastamentos.
   - **Simulador "E Se?"**: formulário para falta, férias, troca de turno, deslocamento de entrada, aumento de demanda, transferência de folga → comparação Original vs Simulado, lista de sugestões conformes, botões Descartar / Salvar Cenário / Aplicar à Escala (com confirmação).
   - **Gerador Automático de Rodízios**: formulário completo (`ParametrosGeracao`), exibição de restrições impeditivas se inviável, prévia e botão Abrir no Editor.
   - **Exportação e Versões**: botões Exportar PDF A4 Paisagem, Exportar Excel 10 Abas, Histórico Visual de Versões (comparar e restaurar).
10. `escala_app/ui/telas/tela_configuracoes.py`
    - Abas: Profissionais (CRUD completo), Turnos Configuráveis (CRUD + cor), Regras Trabalhistas JSON (editar criando nova vigência + histórico + escalas afetadas), Feriados (CRUD), Demanda Assistencial, Banco de Dados & Backups (criar/restaurar backup).
11. `escala_app/ui/janela_principal.py` e `escala_app/main.py`
    - `QMainWindow` com menu lateral escuro (1. MONTAR, 2. BIBLIOTECA, 3. FLUXO E RELATÓRIOS, 4. CONFIGURAÇÕES), transições suaves, seletor de escala ativa, atalhos globais (`Ctrl+S`, `Ctrl+Z`, `Ctrl+Y`, `Ctrl+C`, `Ctrl+V`, `Del`) e barra de status.

### Etapa D — Fase 7: Testes de UI, Validação Visual, Manual e Empacotamento Windows (`.exe`)
12. `escala_app/testes/test_ui.py` — Testes automatizados PySide6 (`QT_QPA_PLATFORM=offscreen`): arrastar/encaixar bloco, rejeitar bloco irregular (21h→05h), redimensionar ±15 min, desfazer/refazer, copiar semana, aplicar rodízio, abrir modelo da biblioteca.
13. Executar a aplicação real no Windows e revisar visualmente cada tela (MONTAR, BIBLIOTECA, FLUXO, CONFIGURAÇÕES).
14. `escala_app/docs/manual.md` — Manual do usuário final.
15. `build_exe.py` — Geração de ícone `.ico` + build offline com PyInstaller (`--onedir` ou `--onefile --windowed --add-data "escala_app/dados/regras;escala_app/dados/regras"`) + teste do executável final sem depender do Python instalado.

---

## 3. Como Continuar em Casa (Passo a Passo)

1. Abra o terminal no computador de casa e clone o repositório:
   ```powershell
   git clone https://github.com/JulioAndrade07-art/EscalaG.git
   cd EscalaG
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   python -m pytest escala_app/testes -v
   ```
2. Confirme que os **21 testes passam** antes de começar a codar.
3. Abra a pasta `EscalaG` no Antigravity e cole o prompt abaixo para continuar exatamente de onde paramos!

---

## 4. Prompt Pronto para Colar ao Continuar de Casa

> Copie e cole o bloco abaixo em uma nova conversa no Antigravity com a pasta `EscalaG` aberta:

```text
Leia o arquivo `CONTINUAR_DE_CASA.md`, `escala_app/docs/arquitetura.md` e `escala_app/docs/regras.md` neste repositório.

Já concluímos a Fase 1, toda a Fase 2 (motor de domínio, regras JSON, SQLite, importação dos modelos A-G, simulador, otimizador, PDF/Excel e 21/21 testes pytest passando) e o núcleo do editor em QGraphicsScene (`ui/temas/escuro.py`, `ui/blocos/bloco_item.py`, `ui/blocos/cena_grade.py`).

Continue o desenvolvimento exatamente da Etapa A em diante descrita em `CONTINUAR_DE_CASA.md` até finalizar todas as etapas (Etapas A, B, C e D):
1. Concluir os componentes e tela MONTAR (`painel_paleta.py`, `painel_qualidade.py`, `regua_cobertura.py`, `dialogos.py`, `tela_montar.py`).
2. Implementar a tela BIBLIOTECA com cards A–G, miniaturas, comparador lado a lado e botão ABRIR NO EDITOR (`tela_biblioteca.py`).
3. Implementar `graficos_mpl.py`, tela FLUXO E RELATÓRIOS (Fluxo do Dia, Fluxo do Rodízio animado, Justiça, Simulador E Se, Gerador Automático, Exportação/Versões), tela CONFIGURAÇÕES, `janela_principal.py` e `main.py`.
4. Criar `escala_app/testes/test_ui.py`, rodar toda a suíte `pytest`, executar o aplicativo, revisar as telas, escrever `escala_app/docs/manual.md` e gerar o executável Windows offline com PyInstaller (`build_exe.py`).

Regras importantes: manter todos os 21 testes existentes verdes, não inventar demanda assistencial padrão, não deixar botões sem ação nem telas desconectadas do SQLite, e preservar a separação entre domínio, serviços, dados e UI.
```
