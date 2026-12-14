"""Camada de domínio reutilizada integralmente do núcleo validado em escala_app.dominio."""

from escala_app.dominio.cobertura import (
    SituacaoCobertura,
    calcular_cobertura_escala,
    calcular_fluxo_dia,
)
from escala_app.dominio.descanso import avaliar_descanso_semanal, calcular_descansos_entre_turnos
from escala_app.dominio.jornada import calcular_jornada_profissional, calcular_jornadas_escala
from escala_app.dominio.modelos import (
    Atribuicao,
    ClassificacaoRegra,
    Escala,
    FaixaDemanda,
    IntervaloBloco,
    OrigemAtribuicao,
    Profissional,
    Semaforo,
    TipoBloco,
    Turno,
    novo_id,
)
from escala_app.dominio.otimizacao import (
    ParametrosGeracao,
    criar_atribuicao_de_turno,
    criar_atribuicao_folga,
    gerar_escala_automatica,
)
from escala_app.dominio.regras import (
    ConjuntoRegras,
    Feriado,
    RegraConfig,
    carregar_conjunto_regras,
    salvar_conjunto_regras,
)
from escala_app.dominio.tempo import (
    ajustar_snap,
    datas_da_escala,
    formatar_duracao,
    formatar_faixa_curta,
    hm_para_min,
    min_para_hm,
    min_relogio_para_hm,
)
from escala_app.dominio.validacao import (
    AlertaValidacao,
    ResultadoValidacao,
    validar_atribuicao_candidata,
    validar_escala,
)

__all__ = [
    "AlertaValidacao",
    "Atribuicao",
    "ClassificacaoRegra",
    "ConjuntoRegras",
    "Escala",
    "FaixaDemanda",
    "Feriado",
    "IntervaloBloco",
    "OrigemAtribuicao",
    "ParametrosGeracao",
    "Profissional",
    "RegraConfig",
    "ResultadoValidacao",
    "Semaforo",
    "SituacaoCobertura",
    "TipoBloco",
    "Turno",
    "ajustar_snap",
    "avaliar_descanso_semanal",
    "calcular_cobertura_escala",
    "calcular_descansos_entre_turnos",
    "calcular_fluxo_dia",
    "calcular_jornada_profissional",
    "calcular_jornadas_escala",
    "carregar_conjunto_regras",
    "criar_atribuicao_de_turno",
    "criar_atribuicao_folga",
    "datas_da_escala",
    "formatar_duracao",
    "formatar_faixa_curta",
    "gerar_escala_automatica",
    "hm_para_min",
    "min_para_hm",
    "min_relogio_para_hm",
    "novo_id",
    "salvar_conjunto_regras",
    "validar_atribuicao_candidata",
    "validar_escala",
]
