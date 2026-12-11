"""Entidades e estruturas de dados centrais do domínio de escalas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any
import uuid


def novo_id(prefixo: str = "") -> str:
    """Gera identificador único estável (nunca usar nome como PK)."""
    uid = uuid.uuid4().hex[:12]
    return f"{prefixo}{uid}" if prefixo else uid


class TipoBloco(str, Enum):
    TURNO = "turno"
    FOLGA = "folga"
    FOLGA_COMPENSATORIA = "folga_compensatoria"
    FERIADO = "feriado"
    FERIAS = "ferias"
    AFASTAMENTO = "afastamento"
    INTERVALO = "intervalo"

    @property
    def eh_trabalho(self) -> bool:
        return self == TipoBloco.TURNO

    @property
    def eh_descanso_semanal(self) -> bool:
        return self in (TipoBloco.FOLGA, TipoBloco.FOLGA_COMPENSATORIA)

    @property
    def eh_ausencia(self) -> bool:
        return self in (TipoBloco.FERIAS, TipoBloco.AFASTAMENTO, TipoBloco.FERIADO)


class Semaforo(str, Enum):
    VERDE = "verde"          # Permitido — todas as regras aplicáveis e verificáveis atendidas
    AMARELO = "amarelo"      # Condicional / pendente de validação documental ou normativa
    VERMELHO = "vermelho"    # Irregular — violação objetiva de regra aplicável
    CINZA = "cinza"          # Não avaliado — dados ou regras insuficientes

    @property
    def prioridade(self) -> int:
        return {
            Semaforo.VERMELHO: 3,
            Semaforo.AMARELO: 2,
            Semaforo.CINZA: 1,
            Semaforo.VERDE: 0,
        }[self]

    @classmethod
    def combinar(cls, estados: list["Semaforo"]) -> "Semaforo":
        if not estados:
            return cls.CINZA
        return max(estados, key=lambda s: s.prioridade)


class ClassificacaoRegra(str, Enum):
    LEGAL_GERAL = "regra_legal_geral"
    INSTRUMENTO_COLETIVO = "regra_instrumento_coletivo"
    CONTRATUAL = "regra_contratual"
    INTERNA = "regra_interna"
    PARAMETRO_CONFIGURAVEL = "parametro_configuravel"
    HIPOTESE_NAO_VALIDADA = "hipotese_nao_validada"


class OrigemAtribuicao(str, Enum):
    MANUAL = "manual"
    MODELO = "modelo"
    AUTOMATICO = "automatico"
    SIMULACAO = "simulacao"
    PADRAO = "padrao"


@dataclass
class Profissional:
    id: str
    codigo: str                          # Ex.: "T01"
    nome: str                            # Ex.: "Técnica 01"
    categoria: str = "Tecnica de Enfermagem"
    tipo_contrato: str = "CLT"
    regime_jornada: str = "5x2"          # "5x2", "5x2_transicao_42h", "12x36", "nao_informado"
    carga_contratual_sem: float = 40.0
    convencao_coletiva: str = ""
    acordo_individual: str = ""
    localidade: str = ""
    turno_preferencial_id: str | None = None
    onda_intervalo: int = 0              # 0, 1 ou 2 (ondas de 4h, 5h, 6h)
    ativo: bool = True
    restricoes: dict[str, Any] = field(default_factory=dict)
    observacoes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "codigo": self.codigo,
            "nome": self.nome,
            "categoria": self.categoria,
            "tipo_contrato": self.tipo_contrato,
            "regime_jornada": self.regime_jornada,
            "carga_contratual_sem": self.carga_contratual_sem,
            "convencao_coletiva": self.convencao_coletiva,
            "acordo_individual": self.acordo_individual,
            "localidade": self.localidade,
            "turno_preferencial_id": self.turno_preferencial_id,
            "onda_intervalo": self.onda_intervalo,
            "ativo": self.ativo,
            "restricoes": self.restricoes,
            "observacoes": self.observacoes,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Profissional":
        return cls(
            id=str(d["id"]),
            codigo=str(d.get("codigo", d["id"])),
            nome=str(d["nome"]),
            categoria=str(d.get("categoria", "Tecnica de Enfermagem")),
            tipo_contrato=str(d.get("tipo_contrato", "CLT")),
            regime_jornada=str(d.get("regime_jornada", "5x2")),
            carga_contratual_sem=float(d.get("carga_contratual_sem", 40.0)),
            convencao_coletiva=str(d.get("convencao_coletiva", "")),
            acordo_individual=str(d.get("acordo_individual", "")),
            localidade=str(d.get("localidade", "")),
            turno_preferencial_id=d.get("turno_preferencial_id"),
            onda_intervalo=int(d.get("onda_intervalo", 0)),
            ativo=bool(d.get("ativo", True)),
            restricoes=dict(d.get("restricoes", {})),
            observacoes=str(d.get("observacoes", "")),
        )


@dataclass
class Turno:
    id: str
    codigo: str                          # Ex.: "T1", "05-14", "12-21"
    nome: str                            # Ex.: "Manhã 05h–14h"
    hora_inicio_min: int                 # Minutos desde 00:00 (0..1439)
    duracao_presenca_min: int            # Duração total de presença (ex.: 540 = 9h). Suporta cruzar meia-noite!
    intervalo_min: int = 60              # Duração do intervalo intrajornada em minutos
    intervalo_gozado: bool = True        # Se True, desconta da jornada efetiva
    intervalo_offset_min: int = 240      # Início padrão do intervalo após a entrada (ex.: 4h = 240 min)
    cor_hex: str = "#2D7FF9"             # Azul padrão
    tipo: TipoBloco = TipoBloco.TURNO
    regime_vinculado: str = "5x2"
    descricao: str = ""

    @property
    def hora_fim_min(self) -> int:
        return (self.hora_inicio_min + self.duracao_presenca_min) % 1440

    @property
    def atravessa_meia_noite(self) -> bool:
        return (self.hora_inicio_min + self.duracao_presenca_min) > 1440

    @property
    def jornada_efetiva_min(self) -> int:
        if self.tipo != TipoBloco.TURNO:
            return 0
        desconto = self.intervalo_min if self.intervalo_gozado else 0
        return max(0, self.duracao_presenca_min - desconto)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "codigo": self.codigo,
            "nome": self.nome,
            "hora_inicio_min": self.hora_inicio_min,
            "duracao_presenca_min": self.duracao_presenca_min,
            "intervalo_min": self.intervalo_min,
            "intervalo_gozado": self.intervalo_gozado,
            "intervalo_offset_min": self.intervalo_offset_min,
            "cor_hex": self.cor_hex,
            "tipo": self.tipo.value,
            "regime_vinculado": self.regime_vinculado,
            "descricao": self.descricao,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Turno":
        return cls(
            id=str(d["id"]),
            codigo=str(d["codigo"]),
            nome=str(d["nome"]),
            hora_inicio_min=int(d["hora_inicio_min"]),
            duracao_presenca_min=int(d["duracao_presenca_min"]),
            intervalo_min=int(d.get("intervalo_min", 60)),
            intervalo_gozado=bool(d.get("intervalo_gozado", True)),
            intervalo_offset_min=int(d.get("intervalo_offset_min", 240)),
            cor_hex=str(d.get("cor_hex", "#2D7FF9")),
            tipo=TipoBloco(d.get("tipo", TipoBloco.TURNO.value)),
            regime_vinculado=str(d.get("regime_vinculado", "5x2")),
            descricao=str(d.get("descricao", "")),
        )


@dataclass
class IntervaloBloco:
    inicio_offset_min: int               # Minutos após início do turno
    duracao_min: int                     # Ex.: 60
    gozado: bool = True
    desconta_jornada: bool = True
    observacao: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "inicio_offset_min": self.inicio_offset_min,
            "duracao_min": self.duracao_min,
            "gozado": self.gozado,
            "desconta_jornada": self.desconta_jornada,
            "observacao": self.observacao,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "IntervaloBloco":
        return cls(
            inicio_offset_min=int(d.get("inicio_offset_min", 240)),
            duracao_min=int(d.get("duracao_min", 60)),
            gozado=bool(d.get("gozado", True)),
            desconta_jornada=bool(d.get("desconta_jornada", True)),
            observacao=str(d.get("observacao", "")),
        )


@dataclass
class Atribuicao:
    id: str
    profissional_id: str
    data: date
    tipo_bloco: TipoBloco
    turno_id: str | None = None
    rotulo: str = ""                     # Ex.: "05-14", "F", "FER", "FÉR"
    hora_inicio_min: int | None = None   # None para folga/férias/afastamento
    duracao_presenca_min: int = 0
    intervalos: list[IntervaloBloco] = field(default_factory=list)
    cor_hex: str = "#4A4E5A"
    bloqueada: bool = False
    origem: OrigemAtribuicao = OrigemAtribuicao.MANUAL
    situacao_validacao: Semaforo = Semaforo.CINZA
    observacoes: str = ""

    @property
    def total_intervalo_min(self) -> int:
        return sum(iv.duracao_min for iv in self.intervalos)

    @property
    def total_intervalo_descontado_min(self) -> int:
        return sum(iv.duracao_min for iv in self.intervalos if iv.gozado and iv.desconta_jornada)

    @property
    def jornada_efetiva_min(self) -> int:
        if self.tipo_bloco != TipoBloco.TURNO:
            return 0
        return max(0, self.duracao_presenca_min - self.total_intervalo_descontado_min)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "profissional_id": self.profissional_id,
            "data": self.data.isoformat(),
            "tipo_bloco": self.tipo_bloco.value,
            "turno_id": self.turno_id,
            "rotulo": self.rotulo,
            "hora_inicio_min": self.hora_inicio_min,
            "duracao_presenca_min": self.duracao_presenca_min,
            "intervalos": [iv.to_dict() for iv in self.intervalos],
            "cor_hex": self.cor_hex,
            "bloqueada": self.bloqueada,
            "origem": self.origem.value,
            "situacao_validacao": self.situacao_validacao.value,
            "observacoes": self.observacoes,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Atribuicao":
        return cls(
            id=str(d["id"]),
            profissional_id=str(d["profissional_id"]),
            data=date.fromisoformat(d["data"]) if isinstance(d["data"], str) else d["data"],
            tipo_bloco=TipoBloco(d["tipo_bloco"]),
            turno_id=d.get("turno_id"),
            rotulo=str(d.get("rotulo", "")),
            hora_inicio_min=int(d["hora_inicio_min"]) if d.get("hora_inicio_min") is not None else None,
            duracao_presenca_min=int(d.get("duracao_presenca_min", 0)),
            intervalos=[IntervaloBloco.from_dict(iv) for iv in d.get("intervalos", [])],
            cor_hex=str(d.get("cor_hex", "#4A4E5A")),
            bloqueada=bool(d.get("bloqueada", False)),
            origem=OrigemAtribuicao(d.get("origem", OrigemAtribuicao.MANUAL.value)),
            situacao_validacao=Semaforo(d.get("situacao_validacao", Semaforo.CINZA.value)),
            observacoes=str(d.get("observacoes", "")),
        )


@dataclass
class FaixaDemanda:
    hora_inicio_min: int                 # Ex.: 300 (05:00)
    hora_fim_min: int                    # Ex.: 420 (07:00)
    minimo_profissionais: int | None = None   # None = demanda NÃO configurada (nunca inventar!)
    ideal_profissionais: int | None = None
    dia_semana: int | None = None        # None = todos os dias; 0..6 = dia específico

    def to_dict(self) -> dict[str, Any]:
        return {
            "hora_inicio_min": self.hora_inicio_min,
            "hora_fim_min": self.hora_fim_min,
            "minimo_profissionais": self.minimo_profissionais,
            "ideal_profissionais": self.ideal_profissionais,
            "dia_semana": self.dia_semana,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FaixaDemanda":
        return cls(
            hora_inicio_min=int(d["hora_inicio_min"]),
            hora_fim_min=int(d["hora_fim_min"]),
            minimo_profissionais=int(d["minimo_profissionais"]) if d.get("minimo_profissionais") is not None else None,
            ideal_profissionais=int(d["ideal_profissionais"]) if d.get("ideal_profissionais") is not None else None,
            dia_semana=int(d["dia_semana"]) if d.get("dia_semana") is not None else None,
        )


@dataclass
class Escala:
    id: str
    nome: str
    data_inicio: date
    num_semanas: int = 1
    semana_inicial: int = 1
    ciclo_repeticao_semanas: int = 1
    regime_padrao: str = "5x2"
    eh_modelo_biblioteca: bool = False
    modelo_origem_id: str | None = None
    profissionais: list[Profissional] = field(default_factory=list)
    turnos: list[Turno] = field(default_factory=list)
    atribuicoes: list[Atribuicao] = field(default_factory=list)
    demanda: list[FaixaDemanda] = field(default_factory=list)   # Vazia por padrão (não inventar demanda!)
    versao_atual: int = 1
    versao_regras_aplicada: str = "2026.12.1"
    descricao: str = ""
    metadados: dict[str, Any] = field(default_factory=dict)
    criada_em: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    atualizada_em: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    @property
    def total_dias(self) -> int:
        return self.num_semanas * 7

    @property
    def data_fim(self) -> date:
        from datetime import timedelta
        return self.data_inicio + timedelta(days=self.total_dias - 1)

    def mapa_atribuicoes(self) -> dict[tuple[str, date], Atribuicao]:
        return {(a.profissional_id, a.data): a for a in self.atribuicoes}

    def obter_atribuicao(self, profissional_id: str, dia: date) -> Atribuicao | None:
        for a in self.atribuicoes:
            if a.profissional_id == profissional_id and a.data == dia:
                return a
        return None

    def definir_atribuicao(self, atribuicao: Atribuicao) -> None:
        for i, a in enumerate(self.atribuicoes):
            if a.profissional_id == atribuicao.profissional_id and a.data == atribuicao.data:
                self.atribuicoes[i] = atribuicao
                return
        self.atribuicoes.append(atribuicao)

    def remover_atribuicao(self, profissional_id: str, dia: date) -> Atribuicao | None:
        for i, a in enumerate(self.atribuicoes):
            if a.profissional_id == profissional_id and a.data == dia:
                return self.atribuicoes.pop(i)
        return None

    def clonar(self, novo_nome: str | None = None, manter_id: bool = False) -> "Escala":
        dados = self.to_dict()
        if not manter_id:
            dados["id"] = novo_id("esc_")
            dados["eh_modelo_biblioteca"] = False
            dados["modelo_origem_id"] = self.id if self.eh_modelo_biblioteca else self.modelo_origem_id
            for atr in dados.get("atribuicoes", []):
                atr["id"] = novo_id("atr_")
        if novo_nome:
            dados["nome"] = novo_nome
        return Escala.from_dict(dados)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nome": self.nome,
            "data_inicio": self.data_inicio.isoformat(),
            "num_semanas": self.num_semanas,
            "semana_inicial": self.semana_inicial,
            "ciclo_repeticao_semanas": self.ciclo_repeticao_semanas,
            "regime_padrao": self.regime_padrao,
            "eh_modelo_biblioteca": self.eh_modelo_biblioteca,
            "modelo_origem_id": self.modelo_origem_id,
            "profissionais": [p.to_dict() for p in self.profissionais],
            "turnos": [t.to_dict() for t in self.turnos],
            "atribuicoes": [a.to_dict() for a in self.atribuicoes],
            "demanda": [f.to_dict() for f in self.demanda],
            "versao_atual": self.versao_atual,
            "versao_regras_aplicada": self.versao_regras_aplicada,
            "descricao": self.descricao,
            "metadados": self.metadados,
            "criada_em": self.criada_em,
            "atualizada_em": self.atualizada_em,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Escala":
        return cls(
            id=str(d["id"]),
            nome=str(d["nome"]),
            data_inicio=date.fromisoformat(d["data_inicio"]) if isinstance(d["data_inicio"], str) else d["data_inicio"],
            num_semanas=int(d.get("num_semanas", 1)),
            semana_inicial=int(d.get("semana_inicial", 1)),
            ciclo_repeticao_semanas=int(d.get("ciclo_repeticao_semanas", d.get("num_semanas", 1))),
            regime_padrao=str(d.get("regime_padrao", "5x2")),
            eh_modelo_biblioteca=bool(d.get("eh_modelo_biblioteca", False)),
            modelo_origem_id=d.get("modelo_origem_id"),
            profissionais=[Profissional.from_dict(p) for p in d.get("profissionais", [])],
            turnos=[Turno.from_dict(t) for t in d.get("turnos", [])],
            atribuicoes=[Atribuicao.from_dict(a) for a in d.get("atribuicoes", [])],
            demanda=[FaixaDemanda.from_dict(f) for f in d.get("demanda", [])],
            versao_atual=int(d.get("versao_atual", 1)),
            versao_regras_aplicada=str(d.get("versao_regras_aplicada", "2026.12.1")),
            descricao=str(d.get("descricao", "")),
            metadados=dict(d.get("metadados", {})),
            criada_em=str(d.get("criada_em", datetime.now().isoformat(timespec="seconds"))),
            atualizada_em=str(d.get("atualizada_em", datetime.now().isoformat(timespec="seconds"))),
        )
