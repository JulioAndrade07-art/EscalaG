# Arquitetura do Sistema — EscalaBlocos

## 1. Visão Geral

O **EscalaBlocos** é um aplicativo desktop offline para Windows desenvolvido em Python + PySide6, estruturado em quatro camadas desacopladas:

1. **Domínio (`escala_app/dominio/`)**: Lógica pura, totalmente independente da interface gráfica e do banco de dados. Contém modelos de dados, cálculos de tempo/jornada/descanso/cobertura minuto a minuto, motor de regras trabalhistas versionado por vigência (JSON), semáforo de conformidade, pontuação de qualidade (0–100) e algoritmo de otimização de rodízios.
2. **Dados (`escala_app/dados/`)**: Persistência em SQLite (`repositorio.py`), arquivos JSON editáveis de regras (`dados/regras/`), catálogo de modelos de escala A–G (`dados/modelos/`) e rotina de backups locais (`dados/backups/`).
3. **Serviços (`escala_app/servicos/`)**: Casos de uso de alto nível: importação dos modelos A–G, exportação em PDF A4 paisagem (ReportLab) e Excel multi-abas editável (openpyxl), gerador automático de rodízios, simulador "E Se?" e versionamento com comparação/restauração.
4. **Interface (`escala_app/ui/`)**: Aplicação PySide6 com tema escuro (grafite/preto/roxo), editor de blocos baseado em `QGraphicsScene`/`QGraphicsView` com encaixe magnético, redimensionamento de 15 em 15 minutos, animações de rejeição, biblioteca comparativa A–G, painel de fluxo/justiça/simulador e configurações.

## 2. Separação de Responsabilidades

- Nenhum cálculo trabalhista ou de cobertura reside na camada `ui/`.
- O motor de domínio recebe estruturas puras (`Escala`, `Profissional`, `Atribuicao`, `ConjuntoRegras`) e devolve diagnósticos determinísticos (`ResultadoValidacao`, `ResultadoCobertura`, `PontuacaoEscala`).
- O banco SQLite utiliza chaves próprias (UUID/IDs inteiros), nunca usando nome de profissional como chave primária.
- Todos os turnos armazenam horários em minutos e datas reais (`date` + `hora_inicio_min` + `duracao_min`), suportando turnos que atravessam a meia-noite com precisão exata.

## 3. Fluxo de Validação em Tempo Real

```
Ação na UI (arrastar / redimensionar / colar / aplicar padrão)
  │
  ├─► Preview (validar_atribuicao_candidata)
  │     ├─► Verde: encaixe permitido
  │     ├─► Amarelo: permitido com pendência documental/condicional
  │     ├─► Vermelho: rejeição com animação shake + explicação + alternativa
  │     └─► Cinza: dados/regras insuficientes
  │
  └─► Commit na Escala + Pilha Undo/Redo
        ├─► Recálculo completo (jornada, descanso, cobertura, pontuação)
        └─► Atualização simultânea: grade, semáforos, painel direito, régua de cobertura
```

## 4. Origem dos Modelos A até G

Todos os modelos da Biblioteca (A, A-42, B, C, D, E, F, G) foram extraídos diretamente do documento de referência do projeto (`escala_app/docs/referencia/Escalas_20_tecnicas_referencia.docx` — *"Escalas de trabalho — 20 técnicas de enfermagem (clínica 05h–21h)"*, análise de 11/12/2026), reproduzindo os turnos, semanas iniciais, ondas de intervalo, ciclos de rodízio e verificações legais.
