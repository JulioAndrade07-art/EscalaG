# Documentação do Motor de Regras Trabalhistas

## 1. Premissas e Classificação Jurídica

O motor diferencia explicitamente a natureza de cada regra:
- `regra_legal_geral`: norma constitucional ou legal vigente (ex.: EC 141/2026, CLT).
- `regra_instrumento_coletivo`: cláusula dependente de Convenção Coletiva (CCT) ou Acordo Coletivo (ACT).
- `regra_contratual`: parâmetro definido em contrato individual.
- `regra_interna`: política interna do serviço.
- `parametro_configuravel`: limite operacional editável pelo gestor.
- `hipotese_nao_validada`: premissa pendente de confirmação jurídica ou documental.

## 2. Regras de Referência Carregadas em JSON (`dados/regras/`)

| Arquivo | Principais regras | Referência de projeto |
|---|---|---|
| `jornada.json` | Teto diário 8h; transição liminar 8h24 até 15/12/2027; teto semanal 44h (até 15/12/2026), 42h (16/12/2026–15/12/2027), 40h (a partir de 16/12/2027); máx. 5 dias consecutivos em 5x2 | EC 141/2026 arts. 1º e 6º; ADIs 8.041/8.042 (pendente referendo STF) |
| `descanso.json` | Interjornada mínimo 11h contínuas (CLT art. 66); 2 repousos semanais de 24h consecutivas a partir de 16/12/2026 (EC 141 art. 7º XV; Portaria MTE 2.041/2026); soma de repousos + interjornada (1 folga = 35h; 2 folgas = 59h) | EC 141/2026; CLT art. 66; Portaria MTE 2.041/2026 |
| `intervalos.json` | 1h obrigatória para jornada > 6h; 15 min para > 4h e ≤ 6h; desconto da jornada efetiva quando gozado | CLT art. 71 |
| `regimes_especiais.json` | Regime 12x36 (12h plantão, 36h descanso): **condicional** à existência de CCT/ACT vigente e regulamentação (EC 141 art. 7º § 3º) | CLT art. 59-A; EC 141/2026 art. 7º § 3º |
| `convencoes.json` | Cadastro configurável de CCT/ACT da categoria, vigência, compensação mensal de folgas e regra de feriados | A preencher após validação sindical/jurídica |
| `feriados.json` | Calendário de feriados nacionais/locais e regra operacional de rodízio | Lei 605/1949 + convenção aplicável |

## 3. Semáforo de Conformidade

- **VERDE (Permitido)**: Todas as regras aplicáveis e verificáveis foram cumpridas e os dados obrigatórios existem.
- **AMARELO (Condicional / Pendente)**: Regra depende de validação documental, CCT/ACT não cadastrada, liminar pendente de referendo ou regime 12x36 sem instrumento formalizado.
- **VERMELHO (Irregular)**: Violação objetiva de regra aplicável (ex.: Modelo A com 8h34/dia e 42h50/semana; interjornada < 11h; ausência de intervalo > 6h; menos de 2 repousos semanais após 16/12/2026).
- **CINZA (Não avaliado)**: Dados insuficientes (ex.: regime não informado, demanda mínima não configurada) — o sistema nunca declara regularidade por omissão.

## 4. Casos de Referência Validados

- **Modelo A (05h00–14h34 / 11h26–21h00, 1h intervalo, 5 dias)**: 8h34 efetivas/dia e 42h50/semana → **VERMELHO (Irregular)** (excede 8h/dia e 42h/semana em 16/12/2026 e 40h/semana em 16/12/2027).
- **Modelo B (05h00–14h00 / 12h00–21h00, 1h intervalo, 5 dias)**: 8h00 efetivas/dia, 40h00/semana, 2 folgas/semana, interjornada ≥ 15h → **VERDE (Regular)** em ambas as etapas (2026 e 2027).
- **Modelo D (12x36)**: 38h30 média (gozado) ou 42h00 (indenizado) → **AMARELO (Condicional — pendente validação documental)** enquanto não houver CCT/ACT válida cadastrada.
