/**
 * TELA 2 — ESCALAS PRONTAS (A até G)
 * Galeria de cartões com miniatura animada, visualização ampliada,
 * ABRIR PARA EDITAR e COMPARAR lado a lado.
 */
window.TelaModelos = (() => {
  let _modelos = [];
  let _onAbrirParaEditar = null;

  function setOnAbrirParaEditar(cb) {
    _onAbrirParaEditar = cb;
  }

  async function carregar() {
    const res = await window.EscalaAPI.listarModelos();
    _modelos = res.modelos || [];
    renderGaleria();
  }

  function renderGaleria() {
    const gal = document.getElementById("galeria-modelos");
    gal.innerHTML = "";

    _modelos.forEach((m) => {
      const card = document.createElement("article");
      card.className = "modelo-card";

      const miniHtml = (m.semana1_preview || [])
        .map((linha) => {
          const cols = linha.dias
            .map((d) => {
              const est = window.EscalaCores.estiloPastel(d.cor, d.tipo === "turno");
              return `<span class="mini-cel" style="background:${d.tipo === "turno" ? est.borda : est.bg};"></span>`;
            })
            .join("");
          return `<div class="mini-linha">${cols}</div>`;
        })
        .join("");

      card.innerHTML = `
        <div class="modelo-card-topo">
          <h3>${m.nome}</h3>
          <span class="status-pill ${m.semaforo}" style="cursor:default;"><span class="dot"></span>${m.status_texto}</span>
        </div>
        <div class="mini-grade">${miniHtml}</div>
        <div class="modelo-kpis">
          <div class="kpi-box"><span>Horas/sem</span><strong>${m.horas_semanais}</strong></div>
          <div class="kpi-box"><span>Folgas/sem</span><strong>${m.folgas_por_semana}</strong></div>
          <div class="kpi-box"><span>Domingos</span><strong>${m.domingos_resumo}</strong></div>
        </div>
        <p class="meta-text" style="margin:0;">${m.descricao}</p>
      `;

      card.addEventListener("click", () => abrirVisualizacaoAmpliada(m.id));
      gal.appendChild(card);
    });
  }

  async function abrirVisualizacaoAmpliada(modeloId) {
    const diag = await window.EscalaAPI.detalharModelo(modeloId);
    const esc = diag.escala;
    const dias = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
    const d0 = esc.data_inicio;
    const addD = (iso, n) => {
      const [y, m, d] = iso.split("-").map(Number);
      return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
    };
    const mapa = new Map();
    esc.atribuicoes.forEach((a) => mapa.set(`${a.profissional_id}|${a.data}`, a));

    const linhas = esc.profissionais
      .map((p) => {
        const cols = Array.from({ length: 7 }, (_, i) => {
          const at = mapa.get(`${p.id}|${addD(d0, i)}`);
          const cor = window.EscalaCores.corDeAtribuicao(at, esc);
          const est = window.EscalaCores.estiloPastel(cor, at && at.tipo_bloco === "turno");
          return `<td><span style="display:inline-block;padding:2px 7px;border-radius:6px;background:${est.bg};color:${est.texto};font-weight:600;font-size:11.5px;">${at ? at.rotulo : "—"}</span></td>`;
        }).join("");
        const j = diag.jornadas[p.id];
        return `<tr><td><strong>${p.codigo}</strong></td>${cols}<td>${j ? j.media_semanal : "—"}</td></tr>`;
      })
      .join("");

    const corpo = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <span class="meta-text">${esc.descricao}</span>
        <span class="status-pill ${diag.status_pilula.semaforo}"><span class="dot"></span>${diag.status_pilula.texto}</span>
      </div>
      <table class="comp-table">
        <thead><tr><th>Téc</th>${dias.map((d) => `<th>${d}</th>`).join("")}<th>Média/sem</th></tr></thead>
        <tbody>${linhas}</tbody>
      </table>
    `;

    const rodape = `
      <button id="btn-mod-comparar" class="btn-outline">COMPARAR</button>
      <button id="btn-mod-abrir" class="btn-primary">ABRIR PARA EDITAR</button>
    `;

    window.EscalaApp.abrirModal(esc.nome, corpo, rodape);
    document.getElementById("btn-mod-abrir").onclick = async () => {
      const nova = await window.EscalaAPI.abrirModelo(modeloId);
      window.EscalaApp.fecharModal();
      if (_onAbrirParaEditar) _onAbrirParaEditar(nova);
    };
    document.getElementById("btn-mod-comparar").onclick = () => {
      abrirComparador(modeloId, "modelo_G");
    };
  }

  async function abrirComparador(idA = "modelo_A", idB = "modelo_G") {
    if (idA === idB && _modelos.length > 1) {
      idB = _modelos.find((x) => x.id !== idA).id;
    }
    const optsA = _modelos.map((m) => `<option value="${m.id}" ${m.id === idA ? "selected" : ""}>${m.nome}</option>`).join("");
    const optsB = _modelos.map((m) => `<option value="${m.id}" ${m.id === idB ? "selected" : ""}>${m.nome}</option>`).join("");

    const corpo = `
      <div class="form-grid" style="margin-bottom:12px;">
        <div class="campo"><label>Modelo 1</label><select id="cmp-sel-a">${optsA}</select></div>
        <div class="campo"><label>Modelo 2</label><select id="cmp-sel-b">${optsB}</select></div>
      </div>
      <div id="cmp-resultado">Carregando comparação...</div>
    `;
    window.EscalaApp.abrirModal("Comparar Modelos", corpo, `<button id="btn-cmp-ok" class="btn-primary">Fechar</button>`);
    document.getElementById("btn-cmp-ok").onclick = window.EscalaApp.fecharModal;

    async function atualizar() {
      const a = document.getElementById("cmp-sel-a").value;
      const b = document.getElementById("cmp-sel-b").value;
      const dados = await window.EscalaAPI.compararModelos(a, b);
      const rows = dados.linhas
        .map((l) => `<tr><td><strong>${l.indicador}</strong></td><td>${l.a}</td><td>${l.b}</td></tr>`)
        .join("");
      document.getElementById("cmp-resultado").innerHTML = `
        <table class="comp-table">
          <thead><tr><th>Indicador</th><th>${dados.modelo_a.nome}</th><th>${dados.modelo_b.nome}</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    }
    document.getElementById("cmp-sel-a").onchange = atualizar;
    document.getElementById("cmp-sel-b").onchange = atualizar;
    await atualizar();
  }

  function init() {
    document.getElementById("btn-abrir-comparador").addEventListener("click", () => abrirComparador("modelo_A", "modelo_G"));
  }

  return { init, carregar, setOnAbrirParaEditar };
})();
