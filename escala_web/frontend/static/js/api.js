/**
 * Cliente HTTP local para a API FastAPI (sem dependências externas).
 */
window.EscalaAPI = (() => {
  async function req(url, opts = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    if (!resp.ok) {
      let msg = `Erro ${resp.status}`;
      try {
        const err = await resp.json();
        msg = err.detail || msg;
      } catch (_) {}
      throw new Error(msg);
    }
    return resp.json();
  }

  return {
    saude: () => req("/api/saude"),
    listarEscalas: () => req("/api/escalas"),
    criarEscala: (body) => req("/api/escalas", { method: "POST", body: JSON.stringify(body) }),
    obterEscala: (id) => req(`/api/escalas/${id}`),
    definirAtribuicao: (id, body) => req(`/api/escalas/${id}/atribuicoes`, { method: "PUT", body: JSON.stringify(body) }),
    removerAtribuicao: (id, pid, data) => req(`/api/escalas/${id}/atribuicoes/${pid}/${data}`, { method: "DELETE" }),
    moverBloco: (id, body) => req(`/api/escalas/${id}/mover`, { method: "POST", body: JSON.stringify(body) }),
    duplicarSemana: (id, semOrig) => req(`/api/escalas/${id}/duplicar-semana`, { method: "POST", body: JSON.stringify({ semana_origem: semOrig }) }),
    salvarDemanda: (id, faixas) => req(`/api/escalas/${id}/demanda`, { method: "POST", body: JSON.stringify(faixas) }),
    atualizarCorTurno: (id, turnoId, corHex) => req(`/api/escalas/${id}/turno-cor?turno_id=${encodeURIComponent(turnoId)}&cor_hex=${encodeURIComponent(corHex)}`, { method: "POST" }),
    undo: (id) => req(`/api/escalas/${id}/undo`, { method: "POST" }),
    redo: (id) => req(`/api/escalas/${id}/redo`, { method: "POST" }),
    salvarVersao: (id, desc = "Salvamento manual") => req(`/api/escalas/${id}/salvar-versao?descricao=${encodeURIComponent(desc)}`, { method: "POST" }),
    listarVersoes: (id) => req(`/api/escalas/${id}/versoes`),
    restaurarVersao: (id, v) => req(`/api/escalas/${id}/restaurar/${v}`, { method: "POST" }),
    listarTurnos: () => req("/api/escalas/turnos/catalogo"),
    salvarTurno: (body) => req("/api/escalas/turnos/catalogo", { method: "POST", body: JSON.stringify(body) }),

    previewAtribuicao: (id, body) => req(`/api/validacao/escala/${id}/preview`, { method: "POST", body: JSON.stringify(body) }),
    listarRegras: () => req("/api/validacao/regras"),
    atualizarRegra: (rid, body) => req(`/api/validacao/regras/${rid}`, { method: "PUT", body: JSON.stringify(body) }),
    criarBackup: () => req("/api/validacao/backup", { method: "POST" }),

    listarModelos: () => req("/api/modelos"),
    detalharModelo: (id) => req(`/api/modelos/${id}`),
    abrirModelo: (id) => req(`/api/modelos/${id}/abrir`, { method: "POST" }),
    compararModelos: (a, b) => req(`/api/modelos/comparar/${a}/${b}`),

    fluxoDia: (id, dataIso) => req(`/api/fluxo/${id}/dia/${dataIso}`),
    fluxoRodizio: (id) => req(`/api/fluxo/${id}/rodizio`),
    gerarRodizio: (body) => req("/api/fluxo/gerar-rodizio", { method: "POST", body: JSON.stringify(body) }),
  };
})();
