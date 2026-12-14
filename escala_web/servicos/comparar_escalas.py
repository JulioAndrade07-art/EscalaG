"""Serviço de comparação lado a lado entre modelos e serialização limpa para a API FastAPI."""

from __future__ import annotations

from typing import Any

from escala_web.dominio import (
    ConjuntoRegras,
    Escala,
    Semaforo,
    calcular_cobertura_escala,
    formatar_duracao,
    validar_escala,
)


def rotulo_status_pilula(sem: Semaforo, total_vermelhos: int, total_amarelos: int) -> str:
    """Retorna o texto resumido da pílula de status (ex.: 'Regular', '2 problemas', '1 atenção')."""
    if sem == Semaforo.VERMELHO:
        return f"{total_vermelhos} problema" if total_vermelhos == 1 else f"{total_vermelhos} problemas"
    if sem == Semaforo.AMARELO:
        return f"{total_amarelos} atenção" if total_amarelos == 1 else f"{total_amarelos} atenções"
    if sem == Semaforo.CINZA:
        return "Não avaliada"
    return "Regular"


def resumir_escala_para_card(escala: Escala, regras: ConjuntoRegras) -> dict[str, Any]:
    """Resumo enxuto de um modelo ou escala para cards da galeria e comparador."""
    val = validar_escala(escala, regras)
    cob = calcular_cobertura_escala(escala)
    jornadas = list(val.jornadas.values())

    h_sem_min = int(round(jornadas[0].media_semanal_efetiva_min)) if jornadas else 0
    h_dia_max = max((j.max_jornada_diaria_min for j in jornadas), default=0)
    folgas_sem = (
        round(sum(j.total_dias_folga for j in jornadas) / max(1, len(jornadas) * escala.num_semanas), 1)
        if jornadas
        else 0.0
    )
    dom_min = min((j.domingos_trabalhados for j in jornadas), default=0)
    dom_max = max((j.domingos_trabalhados for j in jornadas), default=0)
    dom_tot = jornadas[0].total_domingos_ciclo if jornadas else 0
    dom_str = f"{dom_min}/{dom_tot}" if dom_min == dom_max else f"{dom_min}–{dom_max}/{dom_tot}"
    total_horas_ciclo = round(sum(j.total_horas_efetivas_min for j in jornadas) / 60.0, 1)

    return {
        "id": escala.id,
        "nome": escala.nome,
        "codigo_modelo": escala.metadados.get("codigo_modelo", ""),
        "descricao": escala.descricao,
        "regime_padrao": escala.regime_padrao,
        "num_semanas": escala.num_semanas,
        "ciclo_repeticao_semanas": escala.ciclo_repeticao_semanas,
        "qtd_profissionais": len(escala.profissionais),
        "horas_semanais": formatar_duracao(h_sem_min),
        "horas_semanais_min": h_sem_min,
        "horas_diaria_max": formatar_duracao(h_dia_max),
        "total_horas_ciclo": total_horas_ciclo,
        "folgas_por_semana": folgas_sem,
        "domingos_resumo": dom_str,
        "cobertura_piso_2h": cob.piso_faixa_2h,
        "cobertura_pico_2h": cob.pico_faixa_2h,
        "cobertura_pior_dia": cob.pior_dia_faixa_2h,
        "demanda_configurada": cob.demanda_configurada,
        "semaforo": val.semaforo_geral.value,
        "status_texto": rotulo_status_pilula(val.semaforo_geral, val.total_vermelhos, val.total_amarelos),
        "total_vermelhos": val.total_vermelhos,
        "total_amarelos": val.total_amarelos,
    }


def comparar_dois_modelos(escala_a: Escala, escala_b: Escala, regras: ConjuntoRegras) -> dict[str, Any]:
    """Compara dois modelos lado a lado em todas as métricas exigidas."""
    res_a = resumir_escala_para_card(escala_a, regras)
    res_b = resumir_escala_para_card(escala_b, regras)
    val_a = validar_escala(escala_a, regras)
    val_b = validar_escala(escala_b, regras)
    cob_a = calcular_cobertura_escala(escala_a)
    cob_b = calcular_cobertura_escala(escala_b)

    def _descansos_min(val) -> float:
        gaps = [it.horas_descanso for lst in val.descansos.values() for it in lst]
        return round(min(gaps), 1) if gaps else 0.0

    def _intervalo_resumo(esc: Escala) -> str:
        if not esc.turnos:
            return "—"
        t = esc.turnos[0]
        return f"{t.intervalo_min} min ({'gozado' if t.intervalo_gozado else 'indenizado'})"

    linhas = [
        {"indicador": "Situação trabalhista", "a": res_a["status_texto"], "b": res_b["status_texto"]},
        {"indicador": "Regime", "a": escala_a.regime_padrao, "b": escala_b.regime_padrao},
        {"indicador": "Ciclo", "a": f"{escala_a.ciclo_repeticao_semanas} sem.", "b": f"{escala_b.ciclo_repeticao_semanas} sem."},
        {"indicador": "Jornada diária (máx.)", "a": res_a["horas_diaria_max"], "b": res_b["horas_diaria_max"]},
        {"indicador": "Jornada semanal (média)", "a": res_a["horas_semanais"], "b": res_b["horas_semanais"]},
        {"indicador": "Total de horas do ciclo", "a": f"{res_a['total_horas_ciclo']} h", "b": f"{res_b['total_horas_ciclo']} h"},
        {"indicador": "Folgas por semana", "a": str(res_a["folgas_por_semana"]), "b": str(res_b["folgas_por_semana"])},
        {"indicador": "Domingos trabalhados", "a": res_a["domingos_resumo"], "b": res_b["domingos_resumo"]},
        {"indicador": "Menor descanso entre turnos", "a": f"{_descansos_min(val_a)} h", "b": f"{_descansos_min(val_b)} h"},
        {"indicador": "Intervalo padrão", "a": _intervalo_resumo(escala_a), "b": _intervalo_resumo(escala_b)},
        {"indicador": "Cobertura 2h (mín.–máx.)", "a": f"{cob_a.piso_faixa_2h:.1f}–{cob_a.pico_faixa_2h:.1f}", "b": f"{cob_b.piso_faixa_2h:.1f}–{cob_b.pico_faixa_2h:.1f}"},
        {"indicador": "Pior dia (faixa 2h)", "a": f"{cob_a.pior_dia_faixa_2h:.1f}", "b": f"{cob_b.pior_dia_faixa_2h:.1f}"},
        {"indicador": "Alertas (críticos / atenção)", "a": f"{val_a.total_vermelhos} / {val_a.total_amarelos}", "b": f"{val_b.total_vermelhos} / {val_b.total_amarelos}"},
    ]

    return {
        "modelo_a": {**res_a, "escala": escala_a.to_dict()},
        "modelo_b": {**res_b, "escala": escala_b.to_dict()},
        "linhas": linhas,
    }
