/**
 * Controlador principal do EscalaBlocos Web:
 * Navegação entre as 3 telas, pílula de status, menu de opções, tema, acessibilidade e modais.
 */
window.EscalaApp = (() => {
  let _diagAtual = null;

  function abrirModal(titulo, corpoHtml, rodapeHtml = "") {
    document.getElementById("modal-titulo").textContent = titulo;
    document.getElementById("modal-corpo").innerHTML = corpoHtml;
    document.getElementById("modal-rodape").innerHTML = rodapeHtml;
    document.getElementById("modal-backdrop").classList.remove("hidden");
  }

  function fecharModal() {
    document.getElementById("modal-backdrop").classList.add("hidden");
  }

  function abrirDrawer(titulo, corpoHtml) {
    document.getElementById("drawer-titulo").textContent = titulo;
    document.getElementById("drawer-corpo").innerHTML = corpoHtml;
    document.getElementById("drawer-contextual").classList.remove("hidden");
  }

  function fecharDrawer() {
    document.getElementById("drawer-contextual").classList.add("hidden");
  }

  function atualizarPilulaStatus(diag) {
    const pill = document.getElementById("btn-status-pilula");
    const txt = document.getElementById("txt-status-pilula");
    const st = diag.status_pilula;
    pill.className = `status-pill ${st.semaforo}`;
    if (st.semaforo === "verde") {
      pill.classList.add("brilho-regular");
    }
    txt.textContent = st.texto;
  }

  function abrirOcorrenciasStatus() {
    if (!_diagAtual) return;
    const relevantes = _diagAtual.ocorrencias.filter((o) => !o.eh_informativo);
    const info = _diagAtual.ocorrencias.filter((o) => o.eh_informativo);
    let html = "";
    if (relevantes.length === 0) {
      html += `<div class="ocorrencia-item"><strong style="color:#15803d;">✓ Escala Regular</strong><div class="meta-text">Todas as regras aplicáveis vigentes (v${_diagAtual.status_pilula.versao_regras}) foram atendidas.</div></div>`;
    } else {
      html += relevantes
        .slice(0, 80)
        .map(
          (o) => `
        <div class="ocorrencia-item ${o.nivel}">
          <div style="display:flex;justify-content:space-between;gap:8px;">
            <strong>${o.profissional_codigo || "Geral"} ${o.data ? `• ${o.data.split("-").reverse().join("/")}` : ""}</strong>
            <span class="meta-text">${o.regra_id}</span>
          </div>
          <div style="margin:3px 0;font-weight:600;">${o.titulo}</div>
          <div class="meta-text">${o.mensagem}</div>
          <div class="meta-text" style="margin-top:4px;">Fonte: ${o.referencia_normativa || "Parâmetro configurado"}</div>
        </div>
      `
        )
        .join("");
    }
    if (info.length > 0) {
      html += `<div class="ocorrencia-item"><div class="meta-text">ℹ ${info.length} plantão(ões) em feriados no ciclo (folga compensatória ou pagamento em dobro).</div></div>`;
    }
    abrirDrawer(`Status: ${_diagAtual.status_pilula.texto}`, html);
  }

  async function carregarEscalaAtiva(escalaId) {
    const diag = await window.EscalaAPI.obterEscala(escalaId);
    aplicarDiagnostico(diag);
  }

  function aplicarDiagnostico(diag) {
    _diagAtual = diag;
    atualizarPilulaStatus(diag);
    window.TelaMontar.render(diag);
    const telaFluxoAtiva = !document.getElementById("tela-fluxo").classList.contains("hidden");
    if (telaFluxoAtiva) {
      window.TelaFluxo.carregar(diag.escala);
    }
  }

  async function recarregarListaEscalas(selecionarId = null) {
    const res = await window.EscalaAPI.listarEscalas();
    const sel = document.getElementById("sel-escala-ativa");
    sel.innerHTML = "";
    res.escalas.forEach((e) => {
      const opt = document.createElement("option");
      opt.value = e.id;
      opt.textContent = `${e.nome} (v${e.versao_atual})`;
      if (selecionarId && e.id === selecionarId) opt.selected = true;
      sel.appendChild(opt);
    });
    if (sel.value) {
      await carregarEscalaAtiva(sel.value);
    }
  }

  function irParaTela(nomeTela) {
    const mapa = { montar: "tela-montar", modelos: "tela-modelos", fluxo: "tela-fluxo" };
    document.querySelectorAll(".nav-pill").forEach((b) => b.classList.toggle("active", b.dataset.tela === nomeTela));
    Object.entries(mapa).forEach(([k, id]) => {
      const el = document.getElementById(id);
      if (k === nomeTela) {
        el.classList.remove("hidden");
        window.EscalaAnimacoes.animarEntradaTela(el);
      } else {
        el.classList.add("hidden");
      }
    });
    if (nomeTela === "modelos") {
      window.TelaModelos.carregar();
    } else if (nomeTela === "fluxo" && _diagAtual) {
      window.TelaFluxo.carregar(_diagAtual.escala);
    }
  }

  // --- Ações do menu discreto ---
  async function executarAcaoMenu(acao) {
    document.getElementById("menu-opcoes").classList.add("hidden");
    if (acao === "nova-escala") {
      const nova = await window.EscalaAPI.criarEscala({ nome: "Nova Escala", data_inicio: "2026-12-21", num_semanas: 4 });
      await recarregarListaEscalas(nova.escala.id);
      irParaTela("montar");
    } else if (acao === "duplicar-semana" && _diagAtual) {
      const resp = await window.EscalaAPI.duplicarSemana(_diagAtual.escala.id, window.TelaMontar.getSemanaAtual());
      aplicarDiagnostico(resp);
      window.EscalaAnimacoes.mostrarToast("Semana duplicada com sucesso.");
    } else if (acao === "exportar-pdf" && _diagAtual) {
      window.open(`/api/exportar/${_diagAtual.escala.id}/pdf`, "_blank");
    } else if (acao === "exportar-excel" && _diagAtual) {
      window.open(`/api/exportar/${_diagAtual.escala.id}/excel`, "_blank");
    } else if (acao === "gerar-rodizio") {
      abrirModalGerarRodizio();
    } else if (acao === "config-turnos") {
      abrirModalTurnos();
    } else if (acao === "config-regras") {
      abrirModalRegras();
    } else if (acao === "historico-versoes" && _diagAtual) {
      abrirModalVersoes();
    } else if (acao === "alternar-tema") {
      const atual = document.documentElement.getAttribute("data-theme") || "light";
      const novo = atual === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", novo);
      localStorage.setItem("escalablocos_tema", novo);
      document.getElementById("lbl-tema").textContent = novo === "dark" ? "Alternar para modo claro" : "Alternar para modo escuro";
      if (_diagAtual) window.TelaMontar.render(_diagAtual);
    } else if (acao === "alternar-animacoes") {
      const atual = document.documentElement.getAttribute("data-reduce-motion") === "true";
      const novo = !atual;
      document.documentElement.setAttribute("data-reduce-motion", String(novo));
      localStorage.setItem("escalablocos_reduce_motion", String(novo));
      document.getElementById("lbl-anim").textContent = `Reduzir animações: ${novo ? "Ligado" : "Desligado"}`;
    }
  }

  function abrirModalGerarRodizio() {
    abrirModal(
      "Gerar rodízio automático",
      `<div class="form-grid">
        <div class="campo"><label>Nome</label><input id="gr-nome" type="text" value="Rodízio Automático" /></div>
        <div class="campo"><label>Início</label><input id="gr-ini" type="date" value="2026-12-21" /></div>
        <div class="campo"><label>Qtd. técnicas</label><input id="gr-qtd" type="number" min="2" max="60" value="20" /></div>
        <div class="campo"><label>Semanas do ciclo</label><input id="gr-sem" type="number" min="1" max="28" value="7" /></div>
        <div class="campo"><label>Folgas / semana</label><input id="gr-fol" type="number" min="1" max="4" value="2" /></div>
        <div class="campo"><label>Frequência rodízio</label><select id="gr-freq"><option value="1">Semanal (7 sem.)</option><option value="4">Mensal (4 sem.)</option><option value="0">Fixo</option></select></div>
      </div>`,
      `<button id="btn-gr-cancel" class="btn-outline">Cancelar</button><button id="btn-gr-ok" class="btn-primary">Gerar escala</button>`
    );
    document.getElementById("btn-gr-cancel").onclick = fecharModal;
    document.getElementById("btn-gr-ok").onclick = async () => {
      const resp = await window.EscalaAPI.gerarRodizio({
        nome_escala: document.getElementById("gr-nome").value,
        data_inicio: document.getElementById("gr-ini").value,
        qtd_profissionais: Number(document.getElementById("gr-qtd").value),
        num_semanas: Number(document.getElementById("gr-sem").value),
        folgas_por_semana: Number(document.getElementById("gr-fol").value),
        frequencia_rodizio_semanas: Number(document.getElementById("gr-freq").value),
      });
      if (!resp.sucesso) {
        window.EscalaAnimacoes.mostrarToast((resp.impeditivas || [resp.mensagem])[0], "erro");
        return;
      }
      fecharModal();
      await recarregarListaEscalas(resp.escala.id);
      irParaTela("montar");
      window.EscalaAnimacoes.mostrarToast(resp.mensagem);
    };
  }

  async function abrirModalTurnos() {
    const res = await window.EscalaAPI.listarTurnos();
    const rows = res.turnos
      .map(
        (t) => `
      <tr>
        <td><strong>${t.codigo}</strong></td>
        <td>${t.nome}</td>
        <td>${t.intervalo_min}m</td>
        <td><input type="color" class="cor-turno-input" data-tid="${t.id}" value="${t.cor_hex}" style="width:42px;height:28px;padding:1px;" /></td>
      </tr>`
      )
      .join("");
    abrirModal(
      "Cadastro centralizado de turnos e cores",
      `<p class="meta-text">A cor definida aqui é aplicada igualmente em todas as telas.</p><table class="comp-table"><thead><tr><th>Código</th><th>Nome</th><th>Intervalo</th><th>Cor</th></tr></thead><tbody>${rows}</tbody></table>`,
      `<button id="btn-tur-ok" class="btn-primary">Concluir</button>`
    );
    document.getElementById("btn-tur-ok").onclick = fecharModal;
    document.querySelectorAll(".cor-turno-input").forEach((inp) => {
      inp.addEventListener("change", async () => {
        if (!_diagAtual) return;
        const resp = await window.EscalaAPI.atualizarCorTurno(_diagAtual.escala.id, inp.dataset.tid, inp.value);
        aplicarDiagnostico(resp);
      });
    });
  }

  async function abrirModalRegras() {
    const res = await window.EscalaAPI.listarRegras();
    const rows = res.regras
      .map(
        (r) => `
      <tr>
        <td><strong>${r.id}</strong><div class="meta-text">${r.nome}</div></td>
        <td>${r.valor} ${r.unidade}</td>
        <td>${r.vigencia_inicio}</td>
        <td>${r.status}</td>
      </tr>`
      )
      .join("");
    abrirModal(
      `Regras Trabalhistas (JSON v${res.versao})`,
      `<table class="comp-table"><thead><tr><th>Regra</th><th>Valor</th><th>Vigência</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>`,
      `<button id="btn-reg-ok" class="btn-primary">Fechar</button>`
    );
    document.getElementById("btn-reg-ok").onclick = fecharModal;
  }

  async function abrirModalVersoes() {
    const res = await window.EscalaAPI.listarVersoes(_diagAtual.escala.id);
    const rows = res.versoes
      .map(
        (v) => `
      <tr>
        <td><strong>v${v.numero_versao}</strong></td>
        <td>${v.criada_em}</td>
        <td>${v.descricao}</td>
        <td><button class="btn-outline btn-restaurar" data-v="${v.numero_versao}">Restaurar</button></td>
      </tr>`
      )
      .join("");
    abrirModal(
      "Histórico de versões e backup local",
      `<table class="comp-table"><thead><tr><th>Versão</th><th>Data</th><th>Descrição</th><th></th></tr></thead><tbody>${rows}</tbody></table>`,
      `<button id="btn-bkp" class="btn-outline">Criar backup SQLite</button><button id="btn-ver-ok" class="btn-primary">Fechar</button>`
    );
    document.getElementById("btn-ver-ok").onclick = fecharModal;
    document.getElementById("btn-bkp").onclick = async () => {
      const b = await window.EscalaAPI.criarBackup();
      window.EscalaAnimacoes.mostrarToast(`Backup criado: ${b.nome}`);
    };
    document.querySelectorAll(".btn-restaurar").forEach((btn) => {
      btn.onclick = async () => {
        const resp = await window.EscalaAPI.restaurarVersao(_diagAtual.escala.id, Number(btn.dataset.v));
        fecharModal();
        aplicarDiagnostico(resp);
        window.EscalaAnimacoes.mostrarToast(`Versão v${btn.dataset.v} restaurada.`);
      };
    });
  }

  async function init() {
    // Carrega tema e preferência de animação salvos
    const temaSalvo = localStorage.getItem("escalablocos_tema") || "light";
    document.documentElement.setAttribute("data-theme", temaSalvo);
    document.getElementById("lbl-tema").textContent = temaSalvo === "dark" ? "Alternar para modo claro" : "Alternar para modo escuro";

    const redSalvo = localStorage.getItem("escalablocos_reduce_motion") === "true";
    document.documentElement.setAttribute("data-reduce-motion", String(redSalvo));
    document.getElementById("lbl-anim").textContent = `Reduzir animações: ${redSalvo ? "Ligado" : "Desligado"}`;

    window.TelaMontar.init();
    window.TelaModelos.init();
    window.TelaFluxo.init();

    window.TelaMontar.setOnScaleChanged(aplicarDiagnostico);
    window.TelaModelos.setOnAbrirParaEditar(async (novaDiag) => {
      await recarregarListaEscalas(novaDiag.escala.id);
      irParaTela("montar");
      window.EscalaAnimacoes.mostrarToast("Cópia editável aberta no editor.");
    });

    document.querySelectorAll(".nav-pill").forEach((btn) => {
      btn.addEventListener("click", () => irParaTela(btn.dataset.tela));
    });
    document.getElementById("sel-escala-ativa").addEventListener("change", (e) => carregarEscalaAtiva(e.target.value));
    document.getElementById("btn-status-pilula").addEventListener("click", abrirOcorrenciasStatus);
    document.getElementById("btn-fechar-drawer").addEventListener("click", fecharDrawer);
    document.getElementById("btn-fechar-modal").addEventListener("click", fecharModal);

    // Menu discreto
    const btnMenu = document.getElementById("btn-menu-opcoes");
    const menu = document.getElementById("menu-opcoes");
    btnMenu.addEventListener("click", (e) => {
      e.stopPropagation();
      menu.classList.toggle("hidden");
    });
    document.addEventListener("click", () => menu.classList.add("hidden"));
    menu.querySelectorAll("[data-acao]").forEach((btn) => {
      btn.addEventListener("click", () => executarAcaoMenu(btn.dataset.acao));
    });

    // Atalhos globais Ctrl+Z, Ctrl+Y, Ctrl+S
    document.addEventListener("keydown", async (ev) => {
      if (ev.ctrlKey && ev.key.toLowerCase() === "s") {
        ev.preventDefault();
        if (_diagAtual) {
          const resp = await window.EscalaAPI.salvarVersao(_diagAtual.escala.id, "Salvamento rápido (Ctrl+S)");
          window.EscalaAnimacoes.mostrarToast(`Versão v${resp.versao} salva.`);
          aplicarDiagnostico(resp);
        }
      } else if (ev.ctrlKey && ev.key.toLowerCase() === "z" && _diagAtual) {
        ev.preventDefault();
        try {
          aplicarDiagnostico(await window.EscalaAPI.undo(_diagAtual.escala.id));
        } catch (_) {}
      } else if (ev.ctrlKey && ev.key.toLowerCase() === "y" && _diagAtual) {
        ev.preventDefault();
        try {
          aplicarDiagnostico(await window.EscalaAPI.redo(_diagAtual.escala.id));
        } catch (_) {}
      }
    });

    await recarregarListaEscalas();
  }

  document.addEventListener("DOMContentLoaded", init);

  return { abrirModal, fecharModal, abrirDrawer, fecharDrawer };
})();
