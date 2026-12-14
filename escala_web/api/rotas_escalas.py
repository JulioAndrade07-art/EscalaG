"""Rotas FastAPI para gestão de escalas, atribuições, semanas, Undo/Redo, turnos e profissionais."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from escala_web.api.deps import estado, serializar_diagnostico_escala
from escala_web.dominio import (
    Atribuicao,
    Escala,
    FaixaDemanda,
    IntervaloBloco,
    OrigemAtribuicao,
    Profissional,
    TipoBloco,
    Turno,
    formatar_faixa_curta,
    novo_id,
    validar_atribuicao_candidata,
)
from escala_web.servicos.comparar_escalas import rotulo_status_pilula

router = APIRouter(prefix="/api/escalas", tags=["Escalas"])


class CriarEscalaBody(BaseModel):
    nome: str = "Nova Escala"
    data_inicio: str = "2026-12-21"
    num_semanas: int = 4
    regime_padrao: str = "5x2"


class AtribuicaoBody(BaseModel):
    profissional_id: str
    data: str
    tipo_bloco: str
    turno_id: str | None = None
    rotulo: str = ""
    hora_inicio_min: int | None = None
    duracao_presenca_min: int = 0
    intervalo_offset_min: int = 240
    intervalo_duracao_min: int = 60
    intervalo_gozado: bool = True
    cor_hex: str = "#60A5FA"
    forcar: bool = False


class MoverBody(BaseModel):
    origem_profissional_id: str
    origem_data: str
    destino_profissional_id: str
    destino_data: str
    copiar: bool = False
    forcar: bool = False


class SemanaBody(BaseModel):
    semana_origem: int
    semana_destino: int | None = None


class DemandaItemBody(BaseModel):
    hora_inicio_min: int
    hora_fim_min: int
    minimo_profissionais: int | None = None
    ideal_profissionais: int | None = None


class TurnoBody(BaseModel):
    id: str | None = None
    codigo: str
    nome: str
    hora_inicio_min: int
    duracao_presenca_min: int
    intervalo_min: int = 60
    intervalo_gozado: bool = True
    intervalo_offset_min: int = 240
    cor_hex: str = "#60A5FA"
    regime_vinculado: str = "5x2"


class ProfissionalBody(BaseModel):
    id: str | None = None
    codigo: str
    nome: str
    categoria: str = "Tecnica de Enfermagem"
    tipo_contrato: str = "CLT"
    regime_jornada: str = "5x2"
    carga_contratual_sem: float = 40.0
    convencao_coletiva: str = ""
    localidade: str = ""


def _obter_escala_ou_404(escala_id: str) -> Escala:
    esc = estado.repo.carregar_escala(escala_id)
    if esc is None:
        raise HTTPException(status_code=404, detail="Escala não encontrada.")
    return esc


def _construir_atribuicao(body: AtribuicaoBody, escala: Escala) -> Atribuicao:
    tb = TipoBloco(body.tipo_bloco)
    dia = date.fromisoformat(body.data)
    if tb == TipoBloco.TURNO:
        ini = body.hora_inicio_min if body.hora_inicio_min is not None else 5 * 60
        dur = body.duracao_presenca_min if body.duracao_presenca_min > 0 else 9 * 60
        ivs = []
        if body.intervalo_duracao_min > 0:
            max_off = max(0, dur - body.intervalo_duracao_min - 15)
            off = min(body.intervalo_offset_min, max_off)
            ivs.append(
                IntervaloBloco(
                    inicio_offset_min=off,
                    duracao_min=body.intervalo_duracao_min,
                    gozado=body.intervalo_gozado,
                    desconta_jornada=body.intervalo_gozado,
                )
            )
        cor = body.cor_hex
        if body.turno_id:
            t_ref = next((t for t in escala.turnos if t.id == body.turno_id), None)
            if t_ref and body.cor_hex == "#60A5FA":
                cor = t_ref.cor_hex
        rot = body.rotulo.strip() or formatar_faixa_curta(ini, dur)
        return Atribuicao(
            id=novo_id("atr_"),
            profissional_id=body.profissional_id,
            data=dia,
            tipo_bloco=TipoBloco.TURNO,
            turno_id=body.turno_id,
            rotulo=rot,
            hora_inicio_min=ini,
            duracao_presenca_min=dur,
            intervalos=ivs,
            cor_hex=cor,
            origem=OrigemAtribuicao.MANUAL,
        )

    padroes = {
        TipoBloco.FOLGA: ("Folga", "#94A3B8"),
        TipoBloco.FOLGA_COMPENSATORIA: ("Folga C.", "#64748B"),
        TipoBloco.FERIADO: ("Feriado", "#F87171"),
        TipoBloco.FERIAS: ("Férias", "#34D399"),
        TipoBloco.AFASTAMENTO: ("Afast.", "#FBBF24"),
    }
    rot_def, cor_def = padroes.get(tb, ("Folga", "#94A3B8"))
    return Atribuicao(
        id=novo_id("atr_"),
        profissional_id=body.profissional_id,
        data=dia,
        tipo_bloco=tb,
        rotulo=body.rotulo.strip() or rot_def,
        hora_inicio_min=None,
        duracao_presenca_min=0,
        intervalos=[],
        cor_hex=cor_def,
        origem=OrigemAtribuicao.MANUAL,
    )


@router.get("")
def listar_escalas() -> dict[str, Any]:
    escalas = estado.repo.listar_escalas(apenas_modelos=False)
    itens = [
        {
            "id": e.id,
            "nome": e.nome,
            "data_inicio": e.data_inicio.isoformat(),
            "data_fim": e.data_fim.isoformat(),
            "num_semanas": e.num_semanas,
            "regime_padrao": e.regime_padrao,
            "versao_atual": e.versao_atual,
        }
        for e in escalas
    ]
    return {"escalas": itens}


@router.post("")
def criar_escala(body: CriarEscalaBody) -> dict[str, Any]:
    profs = estado.repo.listar_profissionais(somente_ativos=True)
    turnos = estado.repo.listar_turnos()
    esc = Escala(
        id=novo_id("esc_"),
        nome=body.nome.strip() or "Nova Escala",
        data_inicio=date.fromisoformat(body.data_inicio),
        num_semanas=max(1, min(28, body.num_semanas)),
        semana_inicial=1,
        ciclo_repeticao_semanas=max(1, min(28, body.num_semanas)),
        regime_padrao=body.regime_padrao,
        profissionais=profs,
        turnos=turnos,
        versao_regras_aplicada=estado.regras.versao,
    )
    estado.repo.salvar_escala(esc, tipo_alteracao="criacao", descricao_versao="Nova escala criada via web")
    return serializar_diagnostico_escala(esc, estado.regras)


@router.get("/turnos/catalogo")
def listar_turnos_catalogo() -> dict[str, Any]:
    return {"turnos": [t.to_dict() for t in estado.repo.listar_turnos()]}


@router.post("/turnos/catalogo")
def salvar_turno_catalogo(body: TurnoBody) -> dict[str, Any]:
    tid = body.id or novo_id("tur_")
    turno = Turno(
        id=tid,
        codigo=body.codigo.strip() or formatar_faixa_curta(body.hora_inicio_min, body.duracao_presenca_min),
        nome=body.nome.strip() or body.codigo,
        hora_inicio_min=body.hora_inicio_min,
        duracao_presenca_min=body.duracao_presenca_min,
        intervalo_min=body.intervalo_min,
        intervalo_gozado=body.intervalo_gozado,
        intervalo_offset_min=body.intervalo_offset_min,
        cor_hex=body.cor_hex,
        tipo=TipoBloco.TURNO,
        regime_vinculado=body.regime_vinculado,
    )
    estado.repo.salvar_turno(turno)
    return {"turno": turno.to_dict()}


@router.get("/profissionais/catalogo")
def listar_profissionais_catalogo() -> dict[str, Any]:
    return {"profissionais": [p.to_dict() for p in estado.repo.listar_profissionais()]}


@router.post("/profissionais/catalogo")
def salvar_profissional_catalogo(body: ProfissionalBody) -> dict[str, Any]:
    pid = body.id or novo_id("prof_")
    prof = Profissional(
        id=pid,
        codigo=body.codigo.strip(),
        nome=body.nome.strip(),
        categoria=body.categoria,
        tipo_contrato=body.tipo_contrato,
        regime_jornada=body.regime_jornada,
        carga_contratual_sem=body.carga_contratual_sem,
        convencao_coletiva=body.convencao_coletiva,
        localidade=body.localidade,
    )
    estado.repo.salvar_profissional(prof)
    return {"profissional": prof.to_dict()}


@router.get("/{escala_id}")
def obter_escala(escala_id: str) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    return serializar_diagnostico_escala(esc, estado.regras)


@router.put("/{escala_id}/atribuicoes")
def definir_atribuicao(escala_id: str, body: AtribuicaoBody) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    cand = _construir_atribuicao(body, esc)
    check = validar_atribuicao_candidata(esc, cand, estado.regras)
    if not check.permitido and not body.forcar:
        return {
            "aceito": False,
            "motivo": check.motivo,
            "regra_violada": check.regra_violada,
            "alternativa": check.alternativa,
            "semaforo": check.semaforo.value,
        }

    estado.registrar_undo(esc)
    esc.definir_atribuicao(cand)
    estado.repo.salvar_escala(esc, tipo_alteracao="edicao_bloco", descricao_versao=f"{cand.rotulo} em {body.data}", criar_versao=False)
    diag = serializar_diagnostico_escala(esc, estado.regras)
    return {
        "aceito": True,
        "motivo": check.motivo,
        "semaforo_bloco": check.semaforo.value,
        **diag,
    }


@router.delete("/{escala_id}/atribuicoes/{profissional_id}/{data_iso}")
def remover_atribuicao(escala_id: str, profissional_id: str, data_iso: str) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    dia = date.fromisoformat(data_iso)
    atual = esc.obter_atribuicao(profissional_id, dia)
    if atual is not None and atual.bloqueada:
        return {"aceito": False, "motivo": "Célula bloqueada contra remoção."}
    estado.registrar_undo(esc)
    esc.remover_atribuicao(profissional_id, dia)
    estado.repo.salvar_escala(esc, tipo_alteracao="remocao_bloco", descricao_versao=f"Remoção {data_iso}", criar_versao=False)
    return {"aceito": True, **serializar_diagnostico_escala(esc, estado.regras)}


@router.post("/{escala_id}/mover")
def mover_ou_copiar_bloco(escala_id: str, body: MoverBody) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    d_orig = date.fromisoformat(body.origem_data)
    d_dest = date.fromisoformat(body.destino_data)
    at_orig = esc.obter_atribuicao(body.origem_profissional_id, d_orig)
    if at_orig is None:
        raise HTTPException(status_code=404, detail="Bloco de origem não encontrado.")

    cand = Atribuicao.from_dict(at_orig.to_dict())
    cand.id = novo_id("atr_")
    cand.profissional_id = body.destino_profissional_id
    cand.data = d_dest
    cand.bloqueada = False
    cand.origem = OrigemAtribuicao.MANUAL

    check = validar_atribuicao_candidata(esc, cand, estado.regras)
    if not check.permitido and not body.forcar:
        return {
            "aceito": False,
            "motivo": check.motivo,
            "regra_violada": check.regra_violada,
            "alternativa": check.alternativa,
            "semaforo": check.semaforo.value,
        }

    estado.registrar_undo(esc)
    if not body.copiar:
        esc.remover_atribuicao(body.origem_profissional_id, d_orig)
    esc.definir_atribuicao(cand)
    estado.repo.salvar_escala(esc, tipo_alteracao="mover_bloco", descricao_versao=f"{cand.rotulo} -> {body.destino_data}", criar_versao=False)
    return {"aceito": True, "motivo": check.motivo, **serializar_diagnostico_escala(esc, estado.regras)}


@router.post("/{escala_id}/duplicar-semana")
def duplicar_semana(escala_id: str, body: SemanaBody) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    estado.registrar_undo(esc)
    s_orig = max(0, body.semana_origem)
    s_dest = body.semana_destino if body.semana_destino is not None else (s_orig + 1)
    if s_dest >= esc.num_semanas:
        esc.num_semanas = s_dest + 1
        esc.ciclo_repeticao_semanas = max(esc.ciclo_repeticao_semanas, esc.num_semanas)

    d0_orig = esc.data_inicio + timedelta(days=s_orig * 7)
    d0_dest = esc.data_inicio + timedelta(days=s_dest * 7)
    for p in esc.profissionais:
        for wd in range(7):
            at = esc.obter_atribuicao(p.id, d0_orig + timedelta(days=wd))
            if at is not None:
                novo = Atribuicao.from_dict(at.to_dict())
                novo.id = novo_id("atr_")
                novo.data = d0_dest + timedelta(days=wd)
                novo.bloqueada = False
                esc.definir_atribuicao(novo)
    estado.repo.salvar_escala(esc, tipo_alteracao="duplicar_semana", descricao_versao=f"Semana {s_orig + 1} -> {s_dest + 1}", criar_versao=False)
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/{escala_id}/demanda")
def salvar_demanda(escala_id: str, faixas: list[DemandaItemBody]) -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    estado.registrar_undo(esc)
    esc.demanda = [
        FaixaDemanda(
            hora_inicio_min=f.hora_inicio_min,
            hora_fim_min=f.hora_fim_min,
            minimo_profissionais=f.minimo_profissionais if (f.minimo_profissionais and f.minimo_profissionais > 0) else None,
            ideal_profissionais=f.ideal_profissionais if (f.ideal_profissionais and f.ideal_profissionais > 0) else None,
        )
        for f in faixas
        if f.hora_fim_min > f.hora_inicio_min and f.minimo_profissionais and f.minimo_profissionais > 0
    ]
    estado.repo.salvar_escala(esc, tipo_alteracao="demanda", descricao_versao="Atualização de demanda mínima", criar_versao=False)
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/{escala_id}/turno-cor")
def atualizar_cor_turno(escala_id: str, turno_id: str, cor_hex: str) -> dict[str, Any]:
    """Atualiza cor centralizada de um turno na escala e no catálogo, mantendo consistência em todas as telas."""
    esc = _obter_escala_ou_404(escala_id)
    estado.registrar_undo(esc)
    for t in esc.turnos:
        if t.id == turno_id:
            t.cor_hex = cor_hex
    for a in esc.atribuicoes:
        if a.turno_id == turno_id:
            a.cor_hex = cor_hex
    for t_cat in estado.repo.listar_turnos():
        if t_cat.id == turno_id:
            t_cat.cor_hex = cor_hex
            estado.repo.salvar_turno(t_cat)
    estado.repo.salvar_escala(esc, tipo_alteracao="cor_turno", descricao_versao=f"Cor {cor_hex} em {turno_id}", criar_versao=False)
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/{escala_id}/undo")
def desfazer(escala_id: str) -> dict[str, Any]:
    esc = estado.desfazer(escala_id)
    if esc is None:
        raise HTTPException(status_code=400, detail="Não há ação para desfazer.")
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/{escala_id}/redo")
def refazer(escala_id: str) -> dict[str, Any]:
    esc = estado.refazer(escala_id)
    if esc is None:
        raise HTTPException(status_code=400, detail="Não há ação para refazer.")
    return serializar_diagnostico_escala(esc, estado.regras)


@router.post("/{escala_id}/salvar-versao")
def salvar_versao(escala_id: str, descricao: str = "Salvamento manual") -> dict[str, Any]:
    esc = _obter_escala_ou_404(escala_id)
    v = estado.repo.salvar_escala(esc, tipo_alteracao="versao_salva", descricao_versao=descricao, criar_versao=True)
    return {"versao": v, **serializar_diagnostico_escala(esc, estado.regras)}


@router.get("/{escala_id}/versoes")
def listar_versoes(escala_id: str) -> dict[str, Any]:
    return {"versoes": estado.repo.listar_versoes_escala(escala_id)}


@router.post("/{escala_id}/restaurar/{numero_versao}")
def restaurar_versao_escala(escala_id: str, numero_versao: int) -> dict[str, Any]:
    antiga = estado.repo.carregar_versao_escala(escala_id, numero_versao)
    if antiga is None:
        raise HTTPException(status_code=404, detail="Versão não encontrada.")
    estado.registrar_undo(_obter_escala_ou_404(escala_id))
    estado.repo.salvar_escala(
        antiga,
        tipo_alteracao="restauracao",
        descricao_versao=f"Restauração da versão v{numero_versao}",
        criar_versao=True,
    )
    return serializar_diagnostico_escala(antiga, estado.regras)
