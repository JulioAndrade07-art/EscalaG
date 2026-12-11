"""Painel de Qualidade da Escala — nota de 0 a 100 com dimensões transparentes e trava jurídica."""

from __future__ import annotations

from dataclasses import dataclass, field
import statistics

from escala_app.dominio.cobertura import ResultadoCobertura, calcular_cobertura_escala
from escala_app.dominio.modelos import Escala, Semaforo
from escala_app.dominio.regras import ConjuntoRegras
from escala_app.dominio.validacao import ResultadoValidacao, validar_escala


@dataclass
class DimensaoQualidade:
    chave: str
    nome: str
    nota: float | None                   # None quando não avaliada por falta de dados
    peso: float
    avaliada: bool
    detalhe: str


@dataclass
class PontuacaoEscala:
    nota_final: float                    # 0 a 100
    selo_conformidade: str               # "CONFORME", "CONDICIONAL", "IRREGULAR", "NAO_AVALIADO"
    semaforo: Semaforo
    dimensoes: list[DimensaoQualidade] = field(default_factory=list)
    dimensoes_nao_avaliadas: list[str] = field(default_factory=list)
    aviso_juridico: str = (
        "A pontuação é um indicador operacional de apoio à decisão e não substitui análise jurídica "
        "ou validação de convenção coletiva."
    )


def _desvio_para_nota(valores: list[float], tolerancia_zero: float = 0.0, penalidade_por_unidade: float = 18.0) -> float:
    if len(valores) <= 1:
        return 100.0
    amp = max(valores) - min(valores)
    if amp <= tolerancia_zero:
        return 100.0
    std = statistics.pstdev(valores)
    return max(0.0, round(100.0 - std * penalidade_por_unidade - max(0.0, amp - 1.0) * 5.0, 1))


def calcular_pontuacao_escala(
    escala: Escala,
    regras: ConjuntoRegras,
    validacao: ResultadoValidacao | None = None,
    cobertura: ResultadoCobertura | None = None,
) -> PontuacaoEscala:
    """Calcula a nota de qualidade (0–100) composta por 7 indicadores independentes."""
    val = validacao if validacao is not None else validar_escala(escala, regras)
    cob = cobertura if cobertura is not None else calcular_cobertura_escala(escala)

    dimensoes: list[DimensaoQualidade] = []
    nao_avaliadas: list[str] = []

    # 1. Conformidade trabalhista (peso 30)
    if val.semaforo_geral == Semaforo.CINZA:
        dimensoes.append(
            DimensaoQualidade(
                chave="conformidade",
                nome="Conformidade trabalhista",
                nota=None,
                peso=30.0,
                avaliada=False,
                detalhe="Não avaliada: dados ou atribuições insuficientes.",
            )
        )
        nao_avaliadas.append("Conformidade trabalhista")
    else:
        pen_verm = val.total_vermelhos * 22.0
        pen_amar = min(25.0, val.total_amarelos * 5.0)
        nota_conf = max(0.0, round(100.0 - pen_verm - pen_amar, 1))
        if val.total_vermelhos > 0:
            nota_conf = min(nota_conf, 45.0)
        det = (
            "Sem violações detectadas nas regras configuradas."
            if val.total_vermelhos == 0 and val.total_amarelos == 0
            else f"{val.total_vermelhos} irregularidade(s) e {val.total_amarelos} pendência(s)."
        )
        dimensoes.append(
            DimensaoQualidade(
                chave="conformidade",
                nome="Conformidade trabalhista",
                nota=nota_conf,
                peso=30.0,
                avaliada=True,
                detalhe=det,
            )
        )

    # 2. Cobertura assistencial (peso 20)
    if cob.demanda_configurada:
        total_faixas = max(1, len(cob.faixas_1h))
        ok_faixas = total_faixas - cob.faixas_abaixo_demanda
        nota_cob = round((ok_faixas / total_faixas) * 100.0, 1)
        det_cob = (
            f"{ok_faixas}/{total_faixas} faixas horárias dentro da demanda mínima "
            f"(piso 2h: {cob.pior_dia_faixa_2h:.1f})."
        )
        dimensoes.append(
            DimensaoQualidade(
                chave="cobertura",
                nome="Cobertura assistencial",
                nota=nota_cob,
                peso=20.0,
                avaliada=True,
                detalhe=det_cob,
            )
        )
    else:
        # Não inventa demanda! Deixa explícito que a adequação à demanda não foi avaliada.
        dimensoes.append(
            DimensaoQualidade(
                chave="cobertura",
                nome="Cobertura assistencial",
                nota=None,
                peso=20.0,
                avaliada=False,
                detalhe=(
                    f"Demanda mínima não cadastrada (piso 2h atual: {cob.pior_dia_faixa_2h:.1f}, "
                    f"pico: {cob.pico_faixa_2h:.1f})."
                ),
            )
        )
        nao_avaliadas.append("Cobertura assistencial (demanda mínima não cadastrada)")

    jornadas = list(val.jornadas.values())

    # 3. Distribuição das folgas (peso 12)
    if jornadas:
        folgas_vals = [float(j.total_dias_folga) for j in jornadas]
        nota_folgas = _desvio_para_nota(folgas_vals, tolerancia_zero=0.0, penalidade_por_unidade=20.0)
        det_folgas = f"Folgas no período: mín {int(min(folgas_vals))}, máx {int(max(folgas_vals))}."
        dimensoes.append(
            DimensaoQualidade("folgas", "Distribuição das folgas", nota_folgas, 12.0, True, det_folgas)
        )
    else:
        dimensoes.append(DimensaoQualidade("folgas", "Distribuição das folgas", None, 12.0, False, "Sem dados."))
        nao_avaliadas.append("Distribuição das folgas")

    # 4. Distribuição de domingos (peso 12)
    if jornadas and any(j.total_domingos_ciclo > 0 for j in jornadas):
        dom_vals = [float(j.domingos_trabalhados) for j in jornadas]
        nota_dom = _desvio_para_nota(dom_vals, tolerancia_zero=1.0, penalidade_por_unidade=25.0)
        det_dom = f"Domingos trabalhados: mín {int(min(dom_vals))}, máx {int(max(dom_vals))}."
        dimensoes.append(
            DimensaoQualidade("domingos", "Distribuição de domingos", nota_dom, 12.0, True, det_dom)
        )
    else:
        dimensoes.append(DimensaoQualidade("domingos", "Distribuição de domingos", None, 12.0, False, "Sem domingos no período."))
        nao_avaliadas.append("Distribuição de domingos")

    # 5. Equilíbrio da jornada (peso 10)
    if jornadas:
        horas_vals = [j.media_semanal_efetiva_min / 60.0 for j in jornadas]
        nota_eq = _desvio_para_nota(horas_vals, tolerancia_zero=0.5, penalidade_por_unidade=15.0)
        det_eq = f"Média semanal: {min(horas_vals):.1f}h a {max(horas_vals):.1f}h."
        dimensoes.append(
            DimensaoQualidade("equilibrio_jornada", "Equilíbrio da jornada", nota_eq, 10.0, True, det_eq)
        )
    else:
        dimensoes.append(DimensaoQualidade("equilibrio_jornada", "Equilíbrio da jornada", None, 10.0, False, "Sem dados."))
        nao_avaliadas.append("Equilíbrio da jornada")

    # 6. Quantidade de alertas (peso 8)
    total_alertas = val.total_vermelhos + val.total_amarelos
    nota_alertas = max(0.0, round(100.0 - val.total_vermelhos * 15.0 - val.total_amarelos * 4.0, 1))
    dimensoes.append(
        DimensaoQualidade(
            "alertas",
            "Quantidade de alertas",
            nota_alertas,
            8.0,
            True,
            f"{total_alertas} alerta(s) ativo(s) ({val.total_vermelhos} críticos, {val.total_amarelos} condicionais).",
        )
    )

    # 7. Justiça na distribuição dos turnos / estabilidade de cobertura (peso 8)
    if cob.faixas_2h and jornadas:
        amplitude = cob.pico_faixa_2h - cob.piso_faixa_2h
        # Menor oscilação entre faixas e maior piso garantem melhor equilíbrio operacional
        nota_justica = max(0.0, min(100.0, round(100.0 - max(0.0, amplitude - 4.0) * 8.0, 1)))
        det_justica = f"Oscilação entre faixas 2h: {amplitude:.1f} técnicas (piso {cob.piso_faixa_2h:.1f}, pico {cob.pico_faixa_2h:.1f})."
        dimensoes.append(
            DimensaoQualidade("justica_turnos", "Equilíbrio de turnos e faixas", nota_justica, 8.0, True, det_justica)
        )
    else:
        dimensoes.append(DimensaoQualidade("justica_turnos", "Equilíbrio de turnos e faixas", None, 8.0, False, "Sem dados."))
        nao_avaliadas.append("Equilíbrio de turnos e faixas")

    # Média ponderada apenas sobre dimensões avaliadas
    soma_peso = sum(d.peso for d in dimensoes if d.avaliada and d.nota is not None)
    if soma_peso > 0:
        nota_bruta = sum((d.nota or 0.0) * d.peso for d in dimensoes if d.avaliada and d.nota is not None) / soma_peso
    else:
        nota_bruta = 0.0

    # Trava obrigatória: escala com irregularidade trabalhista comprovada NÃO recebe selo de conformidade
    if val.semaforo_geral == Semaforo.VERMELHO:
        selo = "IRREGULAR"
        nota_final = min(round(nota_bruta, 1), 59.0)
    elif val.semaforo_geral == Semaforo.AMARELO:
        selo = "CONDICIONAL"
        nota_final = min(round(nota_bruta, 1), 89.0)
    elif val.semaforo_geral == Semaforo.CINZA:
        selo = "NAO_AVALIADO"
        nota_final = round(nota_bruta, 1)
    else:
        selo = "CONFORME"
        nota_final = round(nota_bruta, 1)

    return PontuacaoEscala(
        nota_final=nota_final,
        selo_conformidade=selo,
        semaforo=val.semaforo_geral,
        dimensoes=dimensoes,
        dimensoes_nao_avaliadas=nao_avaliadas,
    )
