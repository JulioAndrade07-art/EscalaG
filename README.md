# EscalaBlocos — Sistema Inteligente de Escalas de Trabalho em Blocos

Aplicativo desktop offline para Windows (Python 3.12+ / PySide6 / SQLite) destinado à criação, edição visual em blocos, validação trabalhista configurável (JSON), comparação de modelos (A até G), simulação "E Se?", geração automática de rodízios e exportação profissional em PDF e Excel.

## Estado Atual do Projeto

> Consulte o guia detalhado em [CONTINUAR_DE_CASA.md](CONTINUAR_DE_CASA.md) para ver o planejamento completo e continuar o desenvolvimento a partir de outro computador.

- **Fase 1 (Análise e Arquitetura)**: Concluída (`escala_app/docs/arquitetura.md`, `escala_app/docs/regras.md`, `escala_app/docs/referencia_escalas_ag.md`).
- **Fase 2 (Motor de Domínio, Regras JSON, SQLite e Serviços)**: Concluída e validada com **21/21 testes automatizados passando**.
- **Fase 3 (Editor Interativo PySide6)**: Em andamento — tema escuro (`ui/temas/escuro.py`), peça arrastável/redimensionável (`ui/blocos/bloco_item.py`) e grade interativa `QGraphicsScene`/`QGraphicsView` (`ui/blocos/cena_grade.py`) já implementados. Faltam os painéis laterais, telas e `main.py`.

## Como Rodar os Testes em Casa

```bash
git clone https://github.com/JulioAndrade07-art/EscalaG.git
cd EscalaG
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest escala_app/testes -v
```

## Estrutura de Pastas

```
escala_app/
├── config.py                  # Caminhos (dev/PyInstaller) com fallback seguro para %LOCALAPPDATA%
├── dominio/                   # Motor puro (modelos, tempo, regras, jornada, descanso, cobertura, validação, pontuação, otimização)
├── dados/
│   ├── repositorio.py         # Persistência SQLite (17 entidades, versionamento e backup)
│   └── regras/                # 6 arquivos JSON versionáveis (jornada, descanso, intervalos, regimes, convenções, feriados)
├── servicos/                  # Importador A-G, rodízio, simulador "E Se?", versionamento, exportar PDF e Excel
├── ui/
│   ├── temas/escuro.py        # Paleta grafite/preto/roxo + semáforos acessíveis
│   └── blocos/                # BlocoItem + CenaGradeEscala (QGraphicsScene/QGraphicsView)
├── testes/                    # 8 suítes pytest (21 testes aprovados)
└── docs/                      # Arquitetura, regras e referência consolidada dos modelos A-G
```
