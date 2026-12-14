# Manual do Usuário — EscalaBlocos

## 1. Visão Geral

O **EscalaBlocos** é um aplicativo desktop **100% offline** para Windows criado para montar, validar, comparar, simular e exportar escalas de trabalho como peças de encaixe. Cada bloco (turno, folga, intervalo, férias ou afastamento) só se encaixa quando respeita as regras configuradas em JSON para a data e o regime de cada profissional.

---

## 2. Áreas do Aplicativo

### 2.1 MONTAR (Editor Visual em Blocos)
- **Painel Esquerdo (Paleta)**:
  - Filtre profissionais por código, nome ou regime.
  - **Arraste** qualquer bloco (Turno, Folga, Folga Compensatória, Feriado, Férias ou Afastamento) para a célula desejada na grade, ou **selecione várias células** (`Ctrl+Clique` ou `Shift+Clique`) e clique na peça para aplicar em lote.
  - Aplique **Padrões de Montagem** prontos (Rodízio F 7 semanas, 5x2 mensal, Híbrido G, 12x36).
- **Grade Central**:
  - **Encaixe magnético**: ao arrastar, a célula alvo acende em **verde** (permitido), **amarelo** (condicional/pendente) ou **vermelho** (irregular).
  - **Rejeição inteligente**: se violar uma regra (ex.: saída às 21h e retorno às 05h = 8h < 11h), o bloco faz animação de rejeição e explica exatamente a regra violada e uma alternativa.
  - **Redimensionar em 15 minutos**: passe o mouse na borda esquerda ou direita de um turno e arraste para ajustar entrada/saída em passos de 15 min (ou clique duas vezes / botão direito para editar detalhes e intervalo).
  - **Atalhos**: `Ctrl+S` (Salvar nova versão), `Ctrl+Z` (Desfazer), `Ctrl+Y` (Refazer), `Ctrl+C` / `Ctrl+V` (Copiar/Colar), `Delete` (Limpar seleção), `Ctrl+Scroll` (Zoom).
- **Régua Inferior de Cobertura**:
  - Mostra quantas profissionais estão efetivamente trabalhando (descontando folgas e intervalos) das 05h às 21h, por Dia, Semana ou Ciclo completo.
  - Inicia com demanda **Não definida** (o sistema nunca inventa demanda). Clique em **Configurar Demanda** para definir mínimos por faixa horária e ativar o mapa de calor.
- **Painel Direito (Qualidade e Alertas)**:
  - Exibe nota operacional 0–100 composta por 7 indicadores, deixando explícitas as dimensões não avaliadas.
  - **Trava jurídica**: escalas com violações vermelhas nunca recebem selo `CONFORME`.
  - Clique em qualquer alerta da lista para navegar e destacar a célula correspondente na grade.

### 2.2 BIBLIOTECA (Modelos A até G)
- Contém os modelos validados **A, A-42, B, C, D, E, F e G** com miniaturas visuais, horas semanais, cobertura e semáforo.
- Use a aba **Comparador Lado a Lado** ou **Matriz Completa A–G** para comparar modelos.
- Clique em **ABRIR NO EDITOR** para criar uma cópia editável sem alterar o modelo original da biblioteca.

### 2.3 FLUXO E RELATÓRIOS
- **Fluxo do Dia (05h–21h)**: gráfico e tabela hora a hora (quem trabalha, entra, sai e faz intervalo).
- **Fluxo do Rodízio (Animado)**: animação semana a semana do ciclo com controles Play/Pause, velocidade e destaque de técnica.
- **Justiça na Distribuição**: gráficos comparativos de domingos, folgas, finais de semana, feriados e horas totais.
- **Simulador "E Se?"**: teste faltas, férias, troca de turno, mudança de horário, aumento de demanda ou transferência de folga em cópia isolada, recebendo **sugestões de substituição estritamente conformes** e comparação *Original vs Simulado*.
- **Gerador Automático**: gere rodízios otimizados informando equipe, turnos, ciclo e restrições; quando inviável, o sistema explica exatamente quais restrições impedem a montagem.
- **Exportação e Versões**: exporte em **PDF (A4 Paisagem)** ou **Excel editável (.xlsx com 10 abas e fórmulas)**, além de comparar e restaurar versões salvas.

### 2.4 CONFIGURAÇÕES
- Cadastre e edite **Profissionais**, **Turnos**, **Feriados**, **Regras Trabalhistas (JSON)** e **Backups SQLite**.
- Ao atualizar uma regra JSON, a versão anterior é preservada no histórico para manter a auditoria das escalas antigas.

---

## 3. Onde os Dados Ficam Salvos (Offline)

Os dados ficam armazenados localmente na pasta `dados/` ao lado do executável (ou automaticamente em `%LOCALAPPDATA%\EscalaBlocos\dados` caso o executável esteja em uma pasta protegida pelo Windows):
- `banco/escala.db`: banco SQLite principal.
- `regras/*.json`: regras editáveis e `historico_regras.json`.
- `backups/`: cópias de segurança criadas pelo aplicativo.
