"""Repositório SQLite completo com esquema relacional, versionamento e backup local."""

from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import shutil
import sqlite3
from typing import Any

from escala_app.config import BACKUPS_DIR, DB_PATH, garantir_diretorios
from escala_app.dominio.modelos import (
    Atribuicao,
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
from escala_app.dominio.regras import Feriado

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS categorias_profissionais (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE,
    descricao TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS contratos_regimes (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL UNIQUE,
    carga_semanal_horas REAL NOT NULL,
    folgas_semanais INTEGER NOT NULL,
    descricao TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS profissionais (
    id TEXT PRIMARY KEY,
    codigo TEXT NOT NULL,
    nome TEXT NOT NULL,
    categoria TEXT NOT NULL DEFAULT 'Tecnica de Enfermagem',
    tipo_contrato TEXT NOT NULL DEFAULT 'CLT',
    regime_jornada TEXT NOT NULL DEFAULT '5x2',
    carga_contratual_sem REAL NOT NULL DEFAULT 40.0,
    convencao_coletiva TEXT DEFAULT '',
    acordo_individual TEXT DEFAULT '',
    localidade TEXT DEFAULT '',
    turno_preferencial_id TEXT,
    onda_intervalo INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1,
    restricoes_json TEXT DEFAULT '{}',
    observacoes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS turnos (
    id TEXT PRIMARY KEY,
    codigo TEXT NOT NULL,
    nome TEXT NOT NULL,
    hora_inicio_min INTEGER NOT NULL,
    duracao_presenca_min INTEGER NOT NULL,
    intervalo_min INTEGER NOT NULL DEFAULT 60,
    intervalo_gozado INTEGER NOT NULL DEFAULT 1,
    intervalo_offset_min INTEGER NOT NULL DEFAULT 240,
    cor_hex TEXT NOT NULL DEFAULT '#2D7FF9',
    tipo TEXT NOT NULL DEFAULT 'turno',
    regime_vinculado TEXT NOT NULL DEFAULT '5x2',
    descricao TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS escalas (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    data_inicio TEXT NOT NULL,
    num_semanas INTEGER NOT NULL DEFAULT 1,
    semana_inicial INTEGER NOT NULL DEFAULT 1,
    ciclo_repeticao_semanas INTEGER NOT NULL DEFAULT 1,
    regime_padrao TEXT NOT NULL DEFAULT '5x2',
    eh_modelo_biblioteca INTEGER NOT NULL DEFAULT 0,
    modelo_origem_id TEXT,
    versao_atual INTEGER NOT NULL DEFAULT 1,
    versao_regras_aplicada TEXT NOT NULL DEFAULT '2026.12.1',
    descricao TEXT DEFAULT '',
    metadados_json TEXT DEFAULT '{}',
    snapshot_json TEXT NOT NULL,
    criada_em TEXT NOT NULL,
    atualizada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS semanas_escala (
    id TEXT PRIMARY KEY,
    escala_id TEXT NOT NULL REFERENCES escalas(id) ON DELETE CASCADE,
    numero_semana INTEGER NOT NULL,
    data_inicio TEXT NOT NULL,
    data_fim TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS atribuicoes (
    id TEXT PRIMARY KEY,
    escala_id TEXT NOT NULL REFERENCES escalas(id) ON DELETE CASCADE,
    profissional_id TEXT NOT NULL,
    data TEXT NOT NULL,
    tipo_bloco TEXT NOT NULL,
    turno_id TEXT,
    rotulo TEXT DEFAULT '',
    hora_inicio_min INTEGER,
    duracao_presenca_min INTEGER NOT NULL DEFAULT 0,
    cor_hex TEXT DEFAULT '#4A4E5A',
    bloqueada INTEGER NOT NULL DEFAULT 0,
    origem TEXT NOT NULL DEFAULT 'manual',
    situacao_validacao TEXT NOT NULL DEFAULT 'cinza',
    observacoes TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_atribuicoes_escala ON atribuicoes(escala_id);
CREATE INDEX IF NOT EXISTS idx_atribuicoes_prof_data ON atribuicoes(escala_id, profissional_id, data);

CREATE TABLE IF NOT EXISTS intervalos_atribuicao (
    id TEXT PRIMARY KEY,
    atribuicao_id TEXT NOT NULL REFERENCES atribuicoes(id) ON DELETE CASCADE,
    inicio_offset_min INTEGER NOT NULL,
    duracao_min INTEGER NOT NULL,
    gozado INTEGER NOT NULL DEFAULT 1,
    desconta_jornada INTEGER NOT NULL DEFAULT 1,
    observacao TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS feriados (
    id TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    nome TEXT NOT NULL,
    ambito TEXT NOT NULL DEFAULT 'nacional',
    regra TEXT NOT NULL DEFAULT 'pagamento_dobro_ou_folga'
);

CREATE TABLE IF NOT EXISTS cenarios_demanda (
    id TEXT PRIMARY KEY,
    escala_id TEXT NOT NULL REFERENCES escalas(id) ON DELETE CASCADE,
    hora_inicio_min INTEGER NOT NULL,
    hora_fim_min INTEGER NOT NULL,
    minimo_profissionais INTEGER,
    ideal_profissionais INTEGER,
    dia_semana INTEGER
);

CREATE TABLE IF NOT EXISTS versoes_regras (
    id TEXT PRIMARY KEY,
    versao TEXT NOT NULL,
    registrada_em TEXT NOT NULL,
    conteudo_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS versoes_escalas (
    id TEXT PRIMARY KEY,
    escala_id TEXT NOT NULL REFERENCES escalas(id) ON DELETE CASCADE,
    numero_versao INTEGER NOT NULL,
    tipo_alteracao TEXT NOT NULL,
    descricao TEXT DEFAULT '',
    versao_regras TEXT NOT NULL,
    criada_em TEXT NOT NULL,
    snapshot_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_versoes_escala ON versoes_escalas(escala_id, numero_versao);

CREATE TABLE IF NOT EXISTS simulacoes (
    id TEXT PRIMARY KEY,
    escala_origem_id TEXT NOT NULL REFERENCES escalas(id) ON DELETE CASCADE,
    nome TEXT NOT NULL,
    descricao TEXT DEFAULT '',
    criada_em TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    resumo_comparacao_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS historico_alteracoes (
    id TEXT PRIMARY KEY,
    entidade TEXT NOT NULL,
    entidade_id TEXT NOT NULL,
    acao TEXT NOT NULL,
    detalhes TEXT DEFAULT '',
    registrado_em TEXT NOT NULL
);
"""


class RepositorioSQLite:
    """Gerencia a persistência local em SQLite com suporte a transações, histórico e backup."""

    def __init__(self, db_path: Path | None = None) -> None:
        garantir_diretorios()
        self.db_path = Path(db_path) if db_path is not None else DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._inicializar_esquema()

    def _conectar(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _inicializar_esquema(self) -> None:
        with self._conectar() as conn:
            conn.executescript(SCHEMA_SQL)
            # Categorias e regimes padrão (idempotentes)
            conn.execute(
                "INSERT OR IGNORE INTO categorias_profissionais (id, nome, descricao) VALUES (?, ?, ?)",
                ("cat_tec_enf", "Tecnica de Enfermagem", "Técnicas de enfermagem em clínica 05h–21h"),
            )
            conn.execute(
                "INSERT OR IGNORE INTO categorias_profissionais (id, nome, descricao) VALUES (?, ?, ?)",
                ("cat_enf", "Enfermeiro(a)", "Enfermeiros assistenciais / responsáveis técnicos"),
            )
            regimes = [
                ("reg_5x2", "5x2", 40.0, 2, "5 dias de 8h efetivas (40h/sem) + 2 repousos semanais"),
                ("reg_5x2_t42", "5x2_transicao_42h", 42.0, 2, "Transição EC 141 até 15/12/2027 (liminar 8h24)"),
                ("reg_12x36", "12x36", 38.5, 3, "Plantão 12h por 36h descanso — condicional à CCT/ACT"),
            ]
            for r in regimes:
                conn.execute(
                    "INSERT OR IGNORE INTO contratos_regimes (id, nome, carga_semanal_horas, folgas_semanais, descricao) VALUES (?, ?, ?, ?, ?)",
                    r,
                )

    def registrar_historico(self, entidade: str, entidade_id: str, acao: str, detalhes: str = "") -> None:
        with self._conectar() as conn:
            conn.execute(
                "INSERT INTO historico_alteracoes (id, entidade, entidade_id, acao, detalhes, registrado_em) VALUES (?, ?, ?, ?, ?, ?)",
                (novo_id("his_"), entidade, entidade_id, acao, detalhes, datetime.now().isoformat(timespec="seconds")),
            )

    def listar_historico(self, limite: int = 100) -> list[dict[str, Any]]:
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT * FROM historico_alteracoes ORDER BY registrado_em DESC LIMIT ?",
                (limite,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Profissionais ---
    def salvar_profissional(self, prof: Profissional) -> None:
        with self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO profissionais (
                    id, codigo, nome, categoria, tipo_contrato, regime_jornada, carga_contratual_sem,
                    convencao_coletiva, acordo_individual, localidade, turno_preferencial_id,
                    onda_intervalo, ativo, restricoes_json, observacoes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    codigo=excluded.codigo, nome=excluded.nome, categoria=excluded.categoria,
                    tipo_contrato=excluded.tipo_contrato, regime_jornada=excluded.regime_jornada,
                    carga_contratual_sem=excluded.carga_contratual_sem,
                    convencao_coletiva=excluded.convencao_coletiva,
                    acordo_individual=excluded.acordo_individual, localidade=excluded.localidade,
                    turno_preferencial_id=excluded.turno_preferencial_id,
                    onda_intervalo=excluded.onda_intervalo, ativo=excluded.ativo,
                    restricoes_json=excluded.restricoes_json, observacoes=excluded.observacoes
                """,
                (
                    prof.id, prof.codigo, prof.nome, prof.categoria, prof.tipo_contrato,
                    prof.regime_jornada, prof.carga_contratual_sem, prof.convencao_coletiva,
                    prof.acordo_individual, prof.localidade, prof.turno_preferencial_id,
                    prof.onda_intervalo, 1 if prof.ativo else 0,
                    json.dumps(prof.restricoes, ensure_ascii=False), prof.observacoes,
                ),
            )

    def listar_profissionais(self, somente_ativos: bool = False) -> list[Profissional]:
        sql = "SELECT * FROM profissionais"
        if somente_ativos:
            sql += " WHERE ativo = 1"
        sql += " ORDER BY codigo, nome"
        with self._conectar() as conn:
            rows = conn.execute(sql).fetchall()
        lista: list[Profissional] = []
        for r in rows:
            lista.append(
                Profissional(
                    id=r["id"],
                    codigo=r["codigo"],
                    nome=r["nome"],
                    categoria=r["categoria"],
                    tipo_contrato=r["tipo_contrato"],
                    regime_jornada=r["regime_jornada"],
                    carga_contratual_sem=float(r["carga_contratual_sem"]),
                    convencao_coletiva=r["convencao_coletiva"] or "",
                    acordo_individual=r["acordo_individual"] or "",
                    localidade=r["localidade"] or "",
                    turno_preferencial_id=r["turno_preferencial_id"],
                    onda_intervalo=int(r["onda_intervalo"]),
                    ativo=bool(r["ativo"]),
                    restricoes=json.loads(r["restricoes_json"] or "{}"),
                    observacoes=r["observacoes"] or "",
                )
            )
        return lista

    def excluir_profissional(self, prof_id: str) -> None:
        with self._conectar() as conn:
            conn.execute("DELETE FROM profissionais WHERE id = ?", (prof_id,))

    # --- Turnos ---
    def salvar_turno(self, turno: Turno) -> None:
        with self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO turnos (
                    id, codigo, nome, hora_inicio_min, duracao_presenca_min,
                    intervalo_min, intervalo_gozado, intervalo_offset_min,
                    cor_hex, tipo, regime_vinculado, descricao
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    codigo=excluded.codigo, nome=excluded.nome,
                    hora_inicio_min=excluded.hora_inicio_min,
                    duracao_presenca_min=excluded.duracao_presenca_min,
                    intervalo_min=excluded.intervalo_min,
                    intervalo_gozado=excluded.intervalo_gozado,
                    intervalo_offset_min=excluded.intervalo_offset_min,
                    cor_hex=excluded.cor_hex, tipo=excluded.tipo,
                    regime_vinculado=excluded.regime_vinculado, descricao=excluded.descricao
                """,
                (
                    turno.id, turno.codigo, turno.nome, turno.hora_inicio_min,
                    turno.duracao_presenca_min, turno.intervalo_min,
                    1 if turno.intervalo_gozado else 0, turno.intervalo_offset_min,
                    turno.cor_hex, turno.tipo.value, turno.regime_vinculado, turno.descricao,
                ),
            )

    def listar_turnos(self) -> list[Turno]:
        with self._conectar() as conn:
            rows = conn.execute("SELECT * FROM turnos ORDER BY hora_inicio_min, codigo").fetchall()
        return [
            Turno(
                id=r["id"],
                codigo=r["codigo"],
                nome=r["nome"],
                hora_inicio_min=int(r["hora_inicio_min"]),
                duracao_presenca_min=int(r["duracao_presenca_min"]),
                intervalo_min=int(r["intervalo_min"]),
                intervalo_gozado=bool(r["intervalo_gozado"]),
                intervalo_offset_min=int(r["intervalo_offset_min"]),
                cor_hex=r["cor_hex"],
                tipo=TipoBloco(r["tipo"]),
                regime_vinculado=r["regime_vinculado"],
                descricao=r["descricao"] or "",
            )
            for r in rows
        ]

    def excluir_turno(self, turno_id: str) -> None:
        with self._conectar() as conn:
            conn.execute("DELETE FROM turnos WHERE id = ?", (turno_id,))

    # --- Escalas e Versionamento ---
    def salvar_escala(
        self,
        escala: Escala,
        tipo_alteracao: str = "salvamento",
        descricao_versao: str = "",
        criar_versao: bool = True,
    ) -> int:
        """Salva a escala (relacional + snapshot) e registra nova versão imutável quando solicitado."""
        agora = datetime.now().isoformat(timespec="seconds")
        escala.atualizada_em = agora

        with self._conectar() as conn:
            existente = conn.execute(
                "SELECT versao_atual FROM escalas WHERE id = ?",
                (escala.id,),
            ).fetchone()

            if existente is not None and criar_versao:
                escala.versao_atual = int(existente["versao_atual"]) + 1
            elif existente is None:
                escala.versao_atual = max(1, escala.versao_atual)

            snapshot = json.dumps(escala.to_dict(), ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO escalas (
                    id, nome, data_inicio, num_semanas, semana_inicial, ciclo_repeticao_semanas,
                    regime_padrao, eh_modelo_biblioteca, modelo_origem_id, versao_atual,
                    versao_regras_aplicada, descricao, metadados_json, snapshot_json, criada_em, atualizada_em
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    nome=excluded.nome, data_inicio=excluded.data_inicio,
                    num_semanas=excluded.num_semanas, semana_inicial=excluded.semana_inicial,
                    ciclo_repeticao_semanas=excluded.ciclo_repeticao_semanas,
                    regime_padrao=excluded.regime_padrao,
                    eh_modelo_biblioteca=excluded.eh_modelo_biblioteca,
                    modelo_origem_id=excluded.modelo_origem_id,
                    versao_atual=excluded.versao_atual,
                    versao_regras_aplicada=excluded.versao_regras_aplicada,
                    descricao=excluded.descricao, metadados_json=excluded.metadados_json,
                    snapshot_json=excluded.snapshot_json, atualizada_em=excluded.atualizada_em
                """,
                (
                    escala.id, escala.nome, escala.data_inicio.isoformat(), escala.num_semanas,
                    escala.semana_inicial, escala.ciclo_repeticao_semanas, escala.regime_padrao,
                    1 if escala.eh_modelo_biblioteca else 0, escala.modelo_origem_id,
                    escala.versao_atual, escala.versao_regras_aplicada, escala.descricao,
                    json.dumps(escala.metadados, ensure_ascii=False), snapshot,
                    escala.criada_em, escala.atualizada_em,
                ),
            )

            # Sincroniza tabelas relacionais de semanas, atribuições, intervalos e demanda
            conn.execute("DELETE FROM semanas_escala WHERE escala_id = ?", (escala.id,))
            from datetime import timedelta
            for s in range(escala.num_semanas):
                s_ini = escala.data_inicio + timedelta(days=s * 7)
                s_fim = s_ini + timedelta(days=6)
                conn.execute(
                    "INSERT INTO semanas_escala (id, escala_id, numero_semana, data_inicio, data_fim) VALUES (?, ?, ?, ?, ?)",
                    (novo_id("sem_"), escala.id, escala.semana_inicial + s, s_ini.isoformat(), s_fim.isoformat()),
                )

            conn.execute("DELETE FROM atribuicoes WHERE escala_id = ?", (escala.id,))
            for a in escala.atribuicoes:
                conn.execute(
                    """
                    INSERT INTO atribuicoes (
                        id, escala_id, profissional_id, data, tipo_bloco, turno_id, rotulo,
                        hora_inicio_min, duracao_presenca_min, cor_hex, bloqueada, origem,
                        situacao_validacao, observacoes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a.id, escala.id, a.profissional_id, a.data.isoformat(), a.tipo_bloco.value,
                        a.turno_id, a.rotulo, a.hora_inicio_min, a.duracao_presenca_min,
                        a.cor_hex, 1 if a.bloqueada else 0, a.origem.value,
                        a.situacao_validacao.value, a.observacoes,
                    ),
                )
                for iv in a.intervalos:
                    conn.execute(
                        """
                        INSERT INTO intervalos_atribuicao (
                            id, atribuicao_id, inicio_offset_min, duracao_min, gozado, desconta_jornada, observacao
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            novo_id("iv_"), a.id, iv.inicio_offset_min, iv.duracao_min,
                            1 if iv.gozado else 0, 1 if iv.desconta_jornada else 0, iv.observacao,
                        ),
                    )

            conn.execute("DELETE FROM cenarios_demanda WHERE escala_id = ?", (escala.id,))
            for fd in escala.demanda:
                conn.execute(
                    """
                    INSERT INTO cenarios_demanda (
                        id, escala_id, hora_inicio_min, hora_fim_min, minimo_profissionais, ideal_profissionais, dia_semana
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        novo_id("dem_"), escala.id, fd.hora_inicio_min, fd.hora_fim_min,
                        fd.minimo_profissionais, fd.ideal_profissionais, fd.dia_semana,
                    ),
                )

            if criar_versao:
                conn.execute(
                    """
                    INSERT INTO versoes_escalas (
                        id, escala_id, numero_versao, tipo_alteracao, descricao, versao_regras, criada_em, snapshot_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        novo_id("ver_"), escala.id, escala.versao_atual, tipo_alteracao,
                        descricao_versao or f"Versão {escala.versao_atual}: {tipo_alteracao}",
                        escala.versao_regras_aplicada, agora, snapshot,
                    ),
                )

            conn.execute(
                "INSERT INTO historico_alteracoes (id, entidade, entidade_id, acao, detalhes, registrado_em) VALUES (?, ?, ?, ?, ?, ?)",
                (novo_id("his_"), "escala", escala.id, tipo_alteracao, descricao_versao or escala.nome, agora),
            )

        return escala.versao_atual

    def carregar_escala(self, escala_id: str) -> Escala | None:
        with self._conectar() as conn:
            row = conn.execute("SELECT snapshot_json FROM escalas WHERE id = ?", (escala_id,)).fetchone()
            if row is None:
                return None
            return Escala.from_dict(json.loads(row["snapshot_json"]))

    def listar_escalas(self, apenas_modelos: bool | None = None) -> list[Escala]:
        sql = "SELECT snapshot_json FROM escalas"
        params: list[Any] = []
        if apenas_modelos is True:
            sql += " WHERE eh_modelo_biblioteca = 1"
        elif apenas_modelos is False:
            sql += " WHERE eh_modelo_biblioteca = 0"
        sql += " ORDER BY eh_modelo_biblioteca DESC, nome ASC"
        with self._conectar() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [Escala.from_dict(json.loads(r["snapshot_json"])) for r in rows]

    def excluir_escala(self, escala_id: str) -> None:
        with self._conectar() as conn:
            conn.execute("DELETE FROM escalas WHERE id = ?", (escala_id,))

    def listar_versoes_escala(self, escala_id: str) -> list[dict[str, Any]]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT id, escala_id, numero_versao, tipo_alteracao, descricao, versao_regras, criada_em
                FROM versoes_escalas
                WHERE escala_id = ?
                ORDER BY numero_versao DESC
                """,
                (escala_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def carregar_versao_escala(self, escala_id: str, numero_versao: int) -> Escala | None:
        with self._conectar() as conn:
            row = conn.execute(
                "SELECT snapshot_json FROM versoes_escalas WHERE escala_id = ? AND numero_versao = ?",
                (escala_id, numero_versao),
            ).fetchone()
            if row is None:
                return None
            return Escala.from_dict(json.loads(row["snapshot_json"]))

    # --- Simulações ---
    def salvar_simulacao(
        self,
        escala_origem_id: str,
        nome: str,
        descricao: str,
        escala_simulada: Escala,
        resumo_comparacao: dict[str, Any],
    ) -> str:
        sim_id = novo_id("sim_")
        with self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO simulacoes (
                    id, escala_origem_id, nome, descricao, criada_em, snapshot_json, resumo_comparacao_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sim_id,
                    escala_origem_id,
                    nome,
                    descricao,
                    datetime.now().isoformat(timespec="seconds"),
                    json.dumps(escala_simulada.to_dict(), ensure_ascii=False),
                    json.dumps(resumo_comparacao, ensure_ascii=False),
                ),
            )
        return sim_id

    def listar_simulacoes(self, escala_origem_id: str) -> list[dict[str, Any]]:
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT * FROM simulacoes WHERE escala_origem_id = ? ORDER BY criada_em DESC",
                (escala_origem_id,),
            ).fetchall()
        resultado = []
        for r in rows:
            d = dict(r)
            d["escala"] = Escala.from_dict(json.loads(d.pop("snapshot_json")))
            d["resumo_comparacao"] = json.loads(d.pop("resumo_comparacao_json") or "{}")
            resultado.append(d)
        return resultado

    # --- Versões de Regras ---
    def registrar_versao_regras(self, versao: str, conteudo: dict[str, Any]) -> None:
        with self._conectar() as conn:
            conn.execute(
                "INSERT INTO versoes_regras (id, versao, registrada_em, conteudo_json) VALUES (?, ?, ?, ?)",
                (
                    novo_id("vreg_"),
                    versao,
                    datetime.now().isoformat(timespec="seconds"),
                    json.dumps(conteudo, ensure_ascii=False),
                ),
            )

    # --- Backup e Restauração ---
    def criar_backup(self, destino_dir: Path | None = None) -> Path:
        pasta = destino_dir or BACKUPS_DIR
        pasta.mkdir(parents=True, exist_ok=True)
        carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = pasta / f"escala_backup_{carimbo}.db"
        # Usa backup nativo do SQLite para garantir consistência mesmo com conexões abertas
        with self._conectar() as src, sqlite3.connect(str(destino)) as dst:
            src.backup(dst)
        return destino

    def restaurar_backup(self, arquivo_backup: Path) -> None:
        if not arquivo_backup.exists():
            raise FileNotFoundError(f"Backup não encontrado: {arquivo_backup}")
        # Faz cópia de segurança antes de restaurar
        if self.db_path.exists():
            self.criar_backup()
        shutil.copy2(arquivo_backup, self.db_path)
        self._inicializar_esquema()
