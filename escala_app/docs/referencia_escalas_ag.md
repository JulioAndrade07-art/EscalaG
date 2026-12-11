# Referência Consolidada — Escalas A até G (20 Técnicas de Enfermagem, 05h–21h)

Resumo fiel extraído de `Escalas de trabalho — 20 técnicas de enfermagem (05h–21h).docx` (análise de 11/12/2026) para consulta offline diretamente no repositório.

## 1. Marco Normativo de Referência (EC 141/2026 + CLT)

| Tema | Regra de referência | Fonte / Observação |
|---|---|---|
| Jornada semanal | Até 15/12/2026: **44h** · 16/12/2026–15/12/2027: **42h** · A partir de 16/12/2027: **40h** (máx. 8h/dia) | EC 141/2026 arts. 1º e 6º |
| Transição 42h (8h24) | Até 15/12/2027, 5 × 8h24 sem hora extra se não houver ACT | Liminar Min. Flávio Dino (ADIs 8.041/8.042 — pendente referendo STF) |
| Repouso semanal | **2 dias** de 24h consecutivas por semana civil a partir de 16/12/2026 (1 preferencialmente domingo) | EC 141 art. 7º XV; Portaria MTE 2.041/2026 |
| Interjornada + Repouso | 11h entre jornadas (CLT art. 66), somadas às 24h de cada folga (1 folga = 35h; 2 folgas = 59h) | CLT art. 66 + Portaria MTE 2.041/2026 |
| Intervalo intrajornada | 1h para jornada > 6h (descontado da jornada efetiva quando gozado); escalonado em 3 ondas (4h, 5h, 6h após entrada) | CLT art. 71 |
| Regime 12x36 | Condicional à CCT/ACT válida e regulamentação federal pendente (EC 141 art. 7º § 3º) | CLT art. 59-A; EC 141 |
| Divisores salário-hora | 210 (42h) e 200 (40h), sem redução salarial | Decreto 13.173/2026 art. 5º; EC 141 art. 2º |

## 2. Tabela Comparativa Verificada (Modelos A até G)

| Modelo | Turnos e Equipe (20 técnicas) | h/sem efetivas | Ciclo / Folgas | Cobertura 2h (mín–máx; pior dia) | Faixas <4 / <5 / <6 / <7 | Situação |
|---|---|---|---|---|---|---|
| **A** | 10× 05h00–14h34, 10× 11h26–21h00 | **42h50** (8h34/dia) | Fixas (6 sempre folgam dom.) | 4,6–12,7; pior 4,0 | 0 / 2 / 3 / 3 | **IRREGULAR** |
| **A-42** | 10× 05h00–14h24, 10× 11h36–21h00 | **42h00** (8h24/dia) | Fixas | 4,6–12,1; pior 4,0 | 0 / 3 / 3 / 3 | **CONDICIONAL** (até 15/12/2027) |
| **B** | 10× 05h–14h, 10× 12h–21h | **40h00** | Rodízio mensal (28 sem.) | 4,6–10,7; pior 4,0 | 0 / 2 / 3 / 3 | **REGULAR** |
| **C** | 7× 05h–14h, 6× 08h–17h, 7× 12h–21h | **40h00** | Rodízio mensal (28 sem.) | 3,6–10,4; pior 3,0 | 1 / 1 / 3 / 3 | **REGULAR** |
| **D** | 10×/dia: 5× 05h–17h, 5× 09h–21h (12x36) | **38h30** (gozado) | 2 sem. (44h/33h) | 5,0–9,5; pior 5,0 | 0 / 0 / 4 / 4 | **CONDICIONAL** (12x36) |
| **E** | 5× 05h–14h, 5× 07h–16h, 5× 11h–20h, 5× 12h–21h | **40h00** | Rodízio mensal (28 sem.) | 3,6–12,1; pior 3,0 | 1 / 1 / 4 / 5 | **REGULAR** |
| **F** | 10× 05h–14h, 10× 12h–21h | **40h00** | Rodízio semanal (7 sem., 5/7 dom.) | 4,6–10,7; pior 4,0 | 0 / 2 / 3 / 3 | **REGULAR** |
| **G** | 7× 05h–14h, 3× 08h–17h, 3× 10h–19h, 7× 12h–21h | **40h00** | Rodízio semanal (7 sem., 5/7 dom.) | **5,0–10,7; pior 5,0** | **0 / 0 / 3 / 6** | **REGULAR (Recomendado)** |

## 3. Regra de Rodízio Semanal (Modelo F / G)

Sequência canônica de pares de folga (recua 1 posição por semana, garantindo no máximo 5 dias seguidos e 5/7 domingos por técnica):
`Sáb+Dom → Sex+Sáb → Qui+Sex → Qua+Qui → Ter+Qua → Seg+Ter → Dom+Seg → Sáb+Dom`

**Atenção na troca de turno**: trocar de tarde (saída 21h) para manhã (entrada 05h) após 2 folgas resulta em **56h**, abaixo das **59h** exigidas (11h interjornada + 2 × 24h repouso). O motor `dominio/descanso.py` já verifica e alerta automaticamente esse caso.
