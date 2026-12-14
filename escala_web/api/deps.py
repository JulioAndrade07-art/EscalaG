"""Dependências compartilhadas, repositório SQLite, regras JSON e histórico Undo/Redo da API."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.servicos.importar import inicializar_banco_com_modelos
from escala_web.config import DB_PATH, REGRAS_DIR, garantir_diretorios_web
from escala_web.dominio import (
    ConjuntoRegras,
    Escala,
    calcular_cobertura_escala,
    carregar_conjunto_regras,
    formatar_duracao,
    validar_escala,
)
from escala_web.servicos.comparar_escalas import rotulo_status_pilula


class EstadoAplicacao:
    """Mantém o repositório SQLite, conjunto de regras vigente e pilhas Undo/Redo por escala."""

    def __init__(self) -> None:
        garantir_diretorios_web()
        self.repo = RepositorioSQLite(DB_PATH)
        self.regras: ConjuntoRegras = carregar_conjunto_regras(REGRAS_DIR)
        inicializar_banco_com_modelos(self.repo)
        self._undo: dict[str, list[dict[str, Any]]] = {}
        self._redo: dict[str, list[dict[str, Any]]] = {}

    def recarregar_regras(self) -> ConjuntoRegras:
        self.regras = carregar_conjunto_regras(REGRAS_DIR)
        return self.regras

    def registrar_undo(self, escala: Escala) -> None:
        pilha = self._undo.setdefault(escala.id, [])
        pilha.append(escala.to_dict())
        if len(pilha) > 40:
            pilha.pop(0)
        self._redo[escala.id] = []

    def pode_undo(self, escala_id: str) -> bool:
        return bool(self._undo.get(escala_id))

    def pode_redo(self, escala_id: str) -> bool:
        return bool(self._redo.get(escala_id))

    def desfazer(self, escala_id: str) -> Escala | None:
        pilha = self._undo.get(escala_id)
        if not pilha:
            return None
        atual = self.repo.carregar_escala(escala_id)
        if atual is not None:
            self._redo.setdefault(escala_id, []).append(atual.to_dict())
        anterior = Escala.from_dict(pilha.pop())
        self.repo.salvar_escala(anterior, tipo_alteracao="undo", descricao_versao="Desfazer ação", criar_versao=False)
        return anterior

    def refazer(self, escala_id: str) -> Escala | None:
        pilha_r = self._redo.get(escala_id)
        if not pilha_r:
            return None
        atual = self.repo.carregar_escala(escala_id)
        if atual is not None:
            self._undo.setdefault(escala_id, []).append(atual.to_dict())
        proximo = Escala.from_dict(pilha_r.pop())
        self.repo.salvar_escala(proximo, tipo_alteracao="redo", descricao_versao="Refazer ação", criar_versao=False)
        return proximo


estado = EstadoAplicacao()


def serializar_diagnostico_escala(escala: Escala, regras: ConjuntoRegras) -> dict[str, Any]:
    """Serializa a escala junto com validação completa, ocorrências, jornadas e cobertura por hora."""
    val = validar_escala(escala, regras)
    cob = calcular_cobertura_escala(escala)

    celulas_semaforo = {
        f"{pid}|{d.isoformat()}": sem.value
        for (pid, d), sem in val.semaforo_celulas.items()
    }

    ocorrencias = [
        {
            "nivel": a.nivel.value,
            "regra_id": a.regra_id,
            "titulo": a.titulo,
            "mensagem": a.mensagem,
            "classificacao": a.classificacao,
            "referencia_normativa": a.referencia_normativa,
            "profissional_id": a.profissional_id,
            "profissional_codigo": a.profissional_codigo,
            "data": a.data.isoformat() if a.data else None,
            "alternativa": a.alternativa,
            "eh_informativo": a.eh_informativo,
        }
        for a in val.alertas
    ]

    jornadas_resumo = {}
    for pid, j in val.jornadas.items():
        jornadas_resumo[pid] = {
            "codigo": j.codigo,
            "nome": j.nome,
            "total_dias_trabalhados": j.total_dias_trabalhados,
            "total_dias_folga": j.total_dias_folga,
            "total_horas_efetivas": formatar_duracao(j.total_horas_efetivas_min),
            "media_semanal": formatar_duracao(int(round(j.media_semanal_efetiva_min))),
            "max_jornada_diaria": formatar_duracao(j.max_jornada_diaria_min),
            "max_dias_consecutivos": j.max_dias_consecutivos,
            "domingos_trabalhados": j.domingos_trabalhados,
            "total_domingos_ciclo": j.total_domingos_ciclo,
            "feriados_trabalhados": j.feriados_trabalhados,
            "semaforo": val.semaforo_profissionais.get(pid).value if pid in val.semaforo_profissionais else "cinza",
            "semanas": [
                {
                    "semana_indice": s.semana_indice,
                    "horas_efetivas": formatar_duracao(s.horas_efetivas_min),
                    "dias_trabalhados": s.dias_trabalhados,
                    "dias_folga": s.dias_folga,
                }
                for s in j.semanas
            ],
        }

    return {
        "escala": escala.to_dict(),
        "data_fim": escala.data_fim.isoformat(),
        "status_pilula": {
            "semaforo": val.semaforo_geral.value,
            "texto": rotulo_status_pilula(val.semaforo_geral, val.total_vermelhos, val.total_amarelos),
            "total_vermelhos": val.total_vermelhos,
            "total_amarelos": val.total_amarelos,
            "total_cinzas": val.total_cinzas,
            "versao_regras": val.versao_regras,
        },
        "ocorrencias": ocorrencias,
        "celulas_semaforo": celulas_semaforo,
        "jornadas": jornadas_resumo,
        "cobertura": {
            "demanda_configurada": cob.demanda_configurada,
            "piso_faixa_2h": cob.piso_faixa_2h,
            "pico_faixa_2h": cob.pico_faixa_2h,
            "pior_dia_faixa_2h": cob.pior_dia_faixa_2h,
            "faixas_1h": [asdict(f) | {"situacao": f.situacao.value} for f in cob.faixas_1h],
            "faixas_2h": [asdict(f) | {"situacao": f.situacao.value} for f in cob.faixas_2h],
        },
        "pode_undo": estado.pode_undo(escala.id),
        "pode_redo": estado.pode_redo(escala.id),
    }
