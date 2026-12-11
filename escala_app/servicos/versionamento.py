"""Serviço de versionamento de escalas: snapshots, comparação de versões, restauração e auditoria de regras."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from escala_app.dados.repositorio import RepositorioSQLite
from escala_app.dominio.modelos import Escala


@dataclass
class DiferencaCelula:
    profissional_codigo: str
    data_iso: str
    antes: str
    depois: str


@dataclass
class ComparacaoVersoes:
    escala_id: str
    versao_a: int
    versao_b: int
    versao_regras_a: str
    versao_regras_b: str
    total_alteracoes: int
    diferencas: list[DiferencaCelula] = field(default_factory=list)


def comparar_escalas_celula_a_celula(escala_a: Escala, escala_b: Escala) -> ComparacaoVersoes:
    """Compara duas escalas/versões célula por célula."""
    prof_cod = {p.id: p.codigo for p in escala_a.profissionais}
    for p in escala_b.profissionais:
        prof_cod.setdefault(p.id, p.codigo)

    mapa_a = {(a.profissional_id, a.data.isoformat()): a.rotulo or a.tipo_bloco.value for a in escala_a.atribuicoes}
    mapa_b = {(a.profissional_id, a.data.isoformat()): a.rotulo or a.tipo_bloco.value for a in escala_b.atribuicoes}

    chaves = sorted(set(mapa_a.keys()) | set(mapa_b.keys()), key=lambda x: (prof_cod.get(x[0], x[0]), x[1]))
    diffs: list[DiferencaCelula] = []
    for pid, d_iso in chaves:
        va = mapa_a.get((pid, d_iso), "(vazio)")
        vb = mapa_b.get((pid, d_iso), "(vazio)")
        if va != vb:
            diffs.append(
                DiferencaCelula(
                    profissional_codigo=prof_cod.get(pid, pid),
                    data_iso=d_iso,
                    antes=va,
                    depois=vb,
                )
            )

    return ComparacaoVersoes(
        escala_id=escala_a.id,
        versao_a=escala_a.versao_atual,
        versao_b=escala_b.versao_atual,
        versao_regras_a=escala_a.versao_regras_aplicada,
        versao_regras_b=escala_b.versao_regras_aplicada,
        total_alteracoes=len(diffs),
        diferencas=diffs,
    )


def comparar_versoes_salvas(
    repo: RepositorioSQLite,
    escala_id: str,
    versao_a: int,
    versao_b: int,
) -> ComparacaoVersoes:
    ea = repo.carregar_versao_escala(escala_id, versao_a)
    eb = repo.carregar_versao_escala(escala_id, versao_b)
    if ea is None or eb is None:
        raise ValueError(f"Versões {versao_a} ou {versao_b} não encontradas para a escala {escala_id}.")
    return comparar_escalas_celula_a_celula(ea, eb)


def restaurar_versao(repo: RepositorioSQLite, escala_id: str, numero_versao: int) -> Escala:
    """Restaura uma versão anterior como nova versão vigente (sem apagar histórico)."""
    antiga = repo.carregar_versao_escala(escala_id, numero_versao)
    if antiga is None:
        raise ValueError(f"Versão {numero_versao} não encontrada.")
    repo.salvar_escala(
        antiga,
        tipo_alteracao="restauracao",
        descricao_versao=f"Restauração da versão {numero_versao}",
        criar_versao=True,
    )
    return antiga


def escalas_afetadas_por_regra(
    repo: RepositorioSQLite,
    data_inicio_nova_vigencia,
) -> list[dict[str, Any]]:
    """Lista escalas cujo período alcança ou ultrapassa a data de início de uma regra atualizada."""
    afetadas: list[dict[str, Any]] = []
    for esc in repo.listar_escalas(apenas_modelos=False):
        if esc.data_fim >= data_inicio_nova_vigencia:
            afetadas.append({
                "id": esc.id,
                "nome": esc.nome,
                "data_inicio": esc.data_inicio.isoformat(),
                "data_fim": esc.data_fim.isoformat(),
                "versao_atual": esc.versao_atual,
                "versao_regras_aplicada": esc.versao_regras_aplicada,
            })
    return afetadas
