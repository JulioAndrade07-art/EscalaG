"""Carregamento, vigência, versionamento e consulta de regras configuráveis em JSON."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
import json
from pathlib import Path
from typing import Any

from escala_app.config import REGRAS_DIR
from escala_app.dominio.modelos import ClassificacaoRegra


@dataclass
class RegraConfig:
    id: str
    nome: str
    descricao: str
    valor: Any
    unidade: str
    categoria_aplicavel: str = "todas"
    regime_aplicavel: str = "geral"
    vigencia_inicio: date = field(default_factory=lambda: date(2020, 1, 1))
    vigencia_fim: date | None = None
    fonte: str = ""
    referencia_normativa: str = ""
    classificacao: ClassificacaoRegra = ClassificacaoRegra.PARAMETRO_CONFIGURAVEL
    prioridade: int = 1
    status: str = "ativa"                # "ativa", "pendente_validacao", "inativa", "substituida"
    observacoes: str = ""
    ultima_atualizacao: str = field(default_factory=lambda: date.today().isoformat())
    arquivo_origem: str = ""
    versao_regra: int = 1

    def vigente_em(self, data_ref: date) -> bool:
        if self.status == "inativa" or self.status == "substituida":
            return False
        if data_ref < self.vigencia_inicio:
            return False
        if self.vigencia_fim is not None and data_ref > self.vigencia_fim:
            return False
        return True

    def aplica_para(self, categoria: str, regime: str, data_ref: date) -> bool:
        if not self.vigente_em(data_ref):
            return False
        cat_ok = self.categoria_aplicavel.lower() in ("todas", "geral", "") or (
            self.categoria_aplicavel.lower() == categoria.lower()
        )
        reg_ok = self.regime_aplicavel.lower() in ("todas", "geral", "") or (
            self.regime_aplicavel.lower() == regime.lower()
        )
        return cat_ok and reg_ok

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nome": self.nome,
            "descricao": self.descricao,
            "valor": self.valor,
            "unidade": self.unidade,
            "categoria_aplicavel": self.categoria_aplicavel,
            "regime_aplicavel": self.regime_aplicavel,
            "vigencia_inicio": self.vigencia_inicio.isoformat(),
            "vigencia_fim": self.vigencia_fim.isoformat() if self.vigencia_fim else None,
            "fonte": self.fonte,
            "referencia_normativa": self.referencia_normativa,
            "classificacao": self.classificacao.value,
            "prioridade": self.prioridade,
            "status": self.status,
            "observacoes": self.observacoes,
            "ultima_atualizacao": self.ultima_atualizacao,
            "versao_regra": self.versao_regra,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any], arquivo_origem: str = "") -> "RegraConfig":
        v_ini = d.get("vigencia_inicio") or "2020-01-01"
        v_fim = d.get("vigencia_fim")
        try:
            classif = ClassificacaoRegra(d.get("classificacao", ClassificacaoRegra.PARAMETRO_CONFIGURAVEL.value))
        except ValueError:
            classif = ClassificacaoRegra.PARAMETRO_CONFIGURAVEL
        return cls(
            id=str(d["id"]),
            nome=str(d["nome"]),
            descricao=str(d.get("descricao", "")),
            valor=d.get("valor"),
            unidade=str(d.get("unidade", "")),
            categoria_aplicavel=str(d.get("categoria_aplicavel", "todas")),
            regime_aplicavel=str(d.get("regime_aplicavel", "geral")),
            vigencia_inicio=date.fromisoformat(v_ini) if isinstance(v_ini, str) else v_ini,
            vigencia_fim=date.fromisoformat(v_fim) if isinstance(v_fim, str) and v_fim else (v_fim if isinstance(v_fim, date) else None),
            fonte=str(d.get("fonte", "")),
            referencia_normativa=str(d.get("referencia_normativa", "")),
            classificacao=classif,
            prioridade=int(d.get("prioridade", 1)),
            status=str(d.get("status", "ativa")),
            observacoes=str(d.get("observacoes", "")),
            ultima_atualizacao=str(d.get("ultima_atualizacao", date.today().isoformat())),
            arquivo_origem=arquivo_origem,
            versao_regra=int(d.get("versao_regra", 1)),
        )


@dataclass
class Feriado:
    data: date
    nome: str
    ambito: str = "nacional"
    regra: str = "pagamento_dobro_ou_folga"

    def to_dict(self) -> dict[str, Any]:
        return {
            "data": self.data.isoformat(),
            "nome": self.nome,
            "ambito": self.ambito,
            "regra": self.regra,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Feriado":
        return cls(
            data=date.fromisoformat(d["data"]) if isinstance(d["data"], str) else d["data"],
            nome=str(d["nome"]),
            ambito=str(d.get("ambito", "nacional")),
            regra=str(d.get("regra", "pagamento_dobro_ou_folga")),
        )


@dataclass
class ConjuntoRegras:
    versao: str
    regras: list[RegraConfig] = field(default_factory=list)
    feriados: list[Feriado] = field(default_factory=list)
    historico_regras: list[dict[str, Any]] = field(default_factory=list)
    diretorio: Path | None = None

    def obter_regra(
        self,
        regra_id: str,
        data_ref: date | None = None,
        categoria: str = "todas",
        regime: str = "geral",
    ) -> RegraConfig | None:
        candidatas = [r for r in self.regras if r.id == regra_id]
        if data_ref is not None:
            candidatas = [r for r in candidatas if r.aplica_para(categoria, regime, data_ref)]
        if not candidatas:
            return None
        candidatas.sort(key=lambda r: (r.prioridade, -r.versao_regra, -r.vigencia_inicio.toordinal()))
        return candidatas[0]

    def obter_valor(
        self,
        regra_id: str,
        padrao: Any,
        data_ref: date | None = None,
        categoria: str = "todas",
        regime: str = "geral",
    ) -> Any:
        regra = self.obter_regra(regra_id, data_ref=data_ref, categoria=categoria, regime=regime)
        return regra.valor if regra is not None else padrao

    def limite_semanal_horas(self, data_ref: date, categoria: str = "todas", regime: str = "geral") -> tuple[float, RegraConfig | None]:
        """Retorna o teto semanal vigente na data de referência (44h -> 42h -> 40h conforme EC 141/2026)."""
        for rid in ("JORNADA_SEMANAL_40H", "JORNADA_SEMANAL_42H", "JORNADA_SEMANAL_44H"):
            r = self.obter_regra(rid, data_ref=data_ref, categoria=categoria, regime=regime)
            if r is not None:
                return float(r.valor), r
        # Fallback para qualquer regra JORNADA_SEMANAL_* vigente
        for r in self.regras:
            if r.id.startswith("JORNADA_SEMANAL_") and r.aplica_para(categoria, regime, data_ref):
                return float(r.valor), r
        return 40.0, None

    def limite_diario_horas(self, data_ref: date, categoria: str = "todas", regime: str = "5x2") -> tuple[float, RegraConfig | None]:
        if regime == "5x2_transicao_42h":
            r = self.obter_regra("JORNADA_DIARIA_TRANSICAO_8H24", data_ref=data_ref, categoria=categoria, regime=regime)
            if r is not None:
                return float(r.valor), r
        if regime == "12x36":
            r = self.obter_regra("REGIME_12X36_PLANTAO", data_ref=data_ref, categoria=categoria, regime="12x36")
            if r is not None:
                return float(r.valor), r
            return 12.0, None
        r = self.obter_regra("JORNADA_DIARIA_GERAL", data_ref=data_ref, categoria=categoria, regime=regime)
        if r is not None:
            return float(r.valor), r
        return 8.0, None

    def repousos_semanais_minimos(self, data_ref: date, categoria: str = "todas", regime: str = "5x2") -> tuple[int, RegraConfig | None]:
        r2 = self.obter_regra("DESCANSO_SEMANAL_2_DIAS", data_ref=data_ref, categoria=categoria, regime=regime)
        if r2 is not None:
            return int(r2.valor), r2
        r1 = self.obter_regra("DESCANSO_SEMANAL_1_DIA_ANTERIOR", data_ref=data_ref, categoria=categoria, regime=regime)
        if r1 is not None:
            return int(r1.valor), r1
        return 2, None

    def eh_feriado(self, dia: date) -> Feriado | None:
        for f in self.feriados:
            if f.data == dia:
                return f
        return None

    def atualizar_regra_preservando_historico(
        self,
        regra_id: str,
        novo_valor: Any,
        nova_vigencia_inicio: date,
        nova_referencia: str | None = None,
        novo_status: str | None = None,
        novas_observacoes: str | None = None,
    ) -> RegraConfig:
        """Atualiza uma regra preservando a versão anterior no histórico e encerrando sua vigência."""
        antiga = next((r for r in self.regras if r.id == regra_id and r.status != "substituida"), None)
        if antiga is None:
            raise KeyError(f"Regra '{regra_id}' não encontrada.")

        # Registra snapshot da versão anterior
        self.historico_regras.append({
            "registrado_em": datetime.now().isoformat(timespec="seconds"),
            "regra_anterior": antiga.to_dict(),
        })

        # Encerra vigência da regra anterior no dia anterior à nova vigência (se aplicável)
        from datetime import timedelta
        if nova_vigencia_inicio > antiga.vigencia_inicio:
            antiga.vigencia_fim = nova_vigencia_inicio - timedelta(days=1)
        else:
            antiga.status = "substituida"

        nova = RegraConfig(
            id=antiga.id,
            nome=antiga.nome,
            descricao=antiga.descricao,
            valor=novo_valor,
            unidade=antiga.unidade,
            categoria_aplicavel=antiga.categoria_aplicavel,
            regime_aplicavel=antiga.regime_aplicavel,
            vigencia_inicio=nova_vigencia_inicio,
            vigencia_fim=None,
            fonte=antiga.fonte,
            referencia_normativa=nova_referencia if nova_referencia is not None else antiga.referencia_normativa,
            classificacao=antiga.classificacao,
            prioridade=antiga.prioridade,
            status=novo_status if novo_status is not None else antiga.status,
            observacoes=novas_observacoes if novas_observacoes is not None else antiga.observacoes,
            ultima_atualizacao=date.today().isoformat(),
            arquivo_origem=antiga.arquivo_origem,
            versao_regra=antiga.versao_regra + 1,
        )
        self.regras.append(nova)
        # Incrementa versão do conjunto
        partes = self.versao.split(".")
        if len(partes) == 3 and partes[-1].isdigit():
            self.versao = f"{partes[0]}.{partes[1]}.{int(partes[2]) + 1}"
        else:
            self.versao = f"{self.versao}.1"

        if self.diretorio:
            salvar_conjunto_regras(self, self.diretorio)
        return nova


def carregar_conjunto_regras(diretorio: Path | None = None) -> ConjuntoRegras:
    """Lê todos os arquivos JSON em `dados/regras/`."""
    from escala_app.config import SEED_DATA_DIR, garantir_diretorios

    if diretorio is None:
        garantir_diretorios()
        pasta = REGRAS_DIR
        if not list(pasta.glob("*.json")) and (SEED_DATA_DIR / "regras").exists():
            pasta = SEED_DATA_DIR / "regras"
    else:
        pasta = diretorio
    regras: list[RegraConfig] = []
    feriados: list[Feriado] = []
    versao = "2026.12.1"

    if pasta.exists():
        for arq in sorted(pasta.glob("*.json")):
            if arq.name.startswith("historico_"):
                continue
            try:
                conteudo = json.loads(arq.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if "versao_conjunto" in conteudo:
                versao = str(conteudo["versao_conjunto"])
            for r in conteudo.get("regras", []):
                regras.append(RegraConfig.from_dict(r, arquivo_origem=arq.name))
            for f in conteudo.get("feriados", []):
                feriados.append(Feriado.from_dict(f))

    hist_arq = pasta / "historico_regras.json"
    historico: list[dict[str, Any]] = []
    if hist_arq.exists():
        try:
            historico = json.loads(hist_arq.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            historico = []

    return ConjuntoRegras(
        versao=versao,
        regras=regras,
        feriados=feriados,
        historico_regras=historico,
        diretorio=pasta,
    )


def salvar_conjunto_regras(conjunto: ConjuntoRegras, diretorio: Path | None = None) -> None:
    """Persiste as regras de volta nos arquivos JSON por origem, preservando o histórico."""
    pasta = diretorio or conjunto.diretorio or REGRAS_DIR
    pasta.mkdir(parents=True, exist_ok=True)

    por_arquivo: dict[str, list[RegraConfig]] = {}
    for r in conjunto.regras:
        nome_arq = r.arquivo_origem or "regras_personalizadas.json"
        por_arquivo.setdefault(nome_arq, []).append(r)

    hoje = date.today().isoformat()
    for nome_arq, lista in por_arquivo.items():
        payload: dict[str, Any] = {
            "versao_conjunto": conjunto.versao,
            "ultima_atualizacao": hoje,
            "regras": [r.to_dict() for r in lista],
        }
        if nome_arq == "feriados.json":
            payload["feriados"] = [f.to_dict() for f in conjunto.feriados]
        (pasta / nome_arq).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    if "feriados.json" not in por_arquivo:
        payload_f = {
            "versao_conjunto": conjunto.versao,
            "ultima_atualizacao": hoje,
            "feriados": [f.to_dict() for f in conjunto.feriados],
            "regras": [],
        }
        (pasta / "feriados.json").write_text(json.dumps(payload_f, ensure_ascii=False, indent=2), encoding="utf-8")

    if conjunto.historico_regras:
        (pasta / "historico_regras.json").write_text(
            json.dumps(conjunto.historico_regras, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
