/**
 * TELA 1 — MONTAR
 * Grade interativa com drag-and-drop, preview de validação, resize ±15 min,
 * peça interna de intervalo, faixa fina de cobertura e bandeja flutuante.
 */
window.TelaMontar = (() => {
  const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
  let _diag = null;
  let _semanaIdx = 0;
  let _dragPayload = null;
  let _celulaSelecionada = null; // {profId, data}
  let _clipboard = null;
  let _ultimaCelulaAnimar = null;
  let _onScaleChanged = null;

  function setOnScaleChanged(cb) {
    _onScaleChanged = cb;
  }

  function hm(min) {
    const m = ((min % 1440) + 1440) % 1440;
    return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  }

  function addDias(iso, n) {
    const [y, m, d] = iso.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d + n));
    return dt.toISOString().slice(0, 10);
  }

  function fmtBr(iso) {
    const [y, m, d] = iso.split("-");
    return `${d}/${m}`;
  }

  function render(diag) {
    _diag = diag;
    const esc = diag.escala;
    if (_semanaIdx >= esc.num_semanas) _semanaIdx = 0;

    document.getElementById("montar-nome").textContent = esc.nome;
    document.getElementById("montar-periodo").textContent = `${fmtBr(esc.data_inicio)} — ${fmtBr(diag.data_fim)}`;
    document.getElementById("montar-ciclo").textContent = `Ciclo ${esc.ciclo_repeticao_semanas}s • v${esc.versao_atual}`;

    const btnUndo = document.getElementById("btn-undo");
    const btnRedo = document.getElementById("btn-redo");
    btnUndo.disabled = !diag.pode_undo;
    btnRedo.disabled = !diag.pode_redo;

    renderSeletorSemanas(esc);
    renderGrade(diag);
    renderCoberturaStrip(diag.cobertura);
    renderBandeja(esc);
  }

  function renderSeletorSemanas(esc) {
    const sel = document.getElementById("sel-semana");
    sel.innerHTML = "";
    for (let s = 0; s < esc.num_semanas; s++) {
      const d0 = addDias(esc.data_inicio, s * 7);
      const d6 = addDias(d0, 6);
      const opt = document.createElement("option");
      opt.value = String(s);
      opt.textContent = `Semana ${esc.semana_inicial + s} (${fmtBr(d0)}–${fmtBr(d6)})`;
      if (s === _semanaIdx) opt.selected = true;
      sel.appendChild(opt);
    }
  }

  function renderGrade(diag) {
    const esc = diag.escala;
    const head = document.getElementById("grade-head");
    const body = document.getElementById("grade-body");
    const d0 = addDias(esc.data_inicio, _semanaIdx * 7);
    const datas = Array.from({ length: 7 }, (_, i) => addDias(d0, i));

    // Cabeçalho
    const trH = document.createElement("tr");
    const thTec = document.createElement("th");
    thTec.className = "col-tecnica";
    thTec.textContent = `Técnica (${esc.profissionais.length})`;
    trH.appendChild(thTec);

    datas.forEach((dIso, idx) => {
      const th = document.createElement("th");
      if (idx >= 5) th.classList.add("dia-fds");
      th.innerHTML = `<div>${DIAS[idx]}</div><div style="font-weight:500;opacity:.8">${fmtBr(dIso)}</div>`;
      trH.appendChild(th);
    });
    head.innerHTML = "";
    head.appendChild(trH);

    // Mapa rápido de atribuições
    const mapa = new Map();
    esc.atribuicoes.forEach((a) => mapa.set(`${a.profissional_id}|${a.data}`, a));

    body.innerHTML = "";
    esc.profissionais.forEach((prof) => {
      const tr = document.createElement("tr");
      const thP = document.createElement("th");
      thP.className = "cel-tecnica";
      const j = diag.jornadas[prof.id];
      const semInfo = j && j.semanas[_semanaIdx] ? j.semanas[_semanaIdx].horas_efetivas : "0h00";
      const semP = j ? j.semaforo : "cinza";
      const dotCor = semP === "vermelho" ? "#dc2626" : semP === "amarelo" ? "#d97706" : semP === "verde" ? "#16a34a" : "#94a3b8";

      thP.innerHTML = `
        <div class="tec-nome">
          <span style="width:7px;height:7px;border-radius:50%;background:${dotCor};display:inline-block;"></span>
          <span>${prof.codigo} — ${prof.nome}</span>
        </div>
        <div class="tec-horas">${semInfo} • ${prof.regime_jornada}</div>
      `;
      thP.addEventListener("click", () => abrirPainelTecnica(prof.id));
      tr.appendChild(thP);

      datas.forEach((dIso) => {
        const td = document.createElement("td");
        td.className = "grade-cell";
        td.dataset.profId = prof.id;
        td.dataset.data = dIso;

        const at = mapa.get(`${prof.id}|${dIso}`);
        if (at) {
          const semCel = diag.celulas_semaforo[`${prof.id}|${dIso}`] || "cinza";
          const bloco = criarElementoBloco(at, semCel, esc);
          td.appendChild(bloco);
          if (_ultimaCelulaAnimar === `${prof.id}|${dIso}`) {
            window.EscalaAnimacoes.animarEncaixe(bloco);
            _ultimaCelulaAnimar = null;
          }
        }

        configurarDropCelula(td);
        td.addEventListener("click", (ev) => {
          if (ev.target === td) {
            selecionarCelula(prof.id, dIso);
          }
        });
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  function criarElementoBloco(at, semCel, esc) {
    const ehTurno = at.tipo_bloco === "turno";
    const corBase = window.EscalaCores.corDeAtribuicao(at, esc);
    const est = window.EscalaCores.estiloPastel(corBase, ehTurno);

    const div = document.createElement("div");
    div.className = "bloco-peca";
    if (semCel === "vermelho") div.classList.add("sem-vermelho");
    else if (semCel === "amarelo") div.classList.add("sem-amarelo");

    if (_celulaSelecionada && _celulaSelecionada.profId === at.profissional_id && _celulaSelecionada.data === at.data) {
      div.classList.add("selecionado");
    }

    div.style.background = est.bg;
    div.style.borderColor = semCel === "vermelho" ? "#ef4444" : semCel === "amarelo" ? "#f59e0b" : est.borda;
    div.style.color = est.texto;
    div.draggable = !at.bloqueada;

    const badge =
      semCel === "vermelho"
        ? `<span class="bloco-badge-alerta" style="background:#fee2e2;color:#b91c1c;">!</span>`
        : semCel === "amarelo"
        ? `<span class="bloco-badge-alerta" style="background:#fef3c7;color:#b45309;">•</span>`
        : "";

    let html = `<div class="bloco-topo"><span>${at.rotulo || at.tipo_bloco}</span>${badge}</div>`;

    if (ehTurno && at.hora_inicio_min !== null && at.intervalos && at.intervalos.length > 0) {
      const iv = at.intervalos[0];
      const ivIni = at.hora_inicio_min + iv.inicio_offset_min;
      const ivFim = ivIni + iv.duracao_min;
      html += `<div class="bloco-intervalo-interno" title="Intervalo intrajornada">${hm(ivIni)}–${hm(ivFim)}</div>`;
    }

    if (ehTurno && !at.bloqueada) {
      html += `<div class="resize-handle left" title="Arraste para ajustar entrada (±15 min)"></div>`;
      html += `<div class="resize-handle right" title="Arraste para ajustar saída (±15 min)"></div>`;
    }

    div.innerHTML = html;

    div.addEventListener("click", (ev) => {
      ev.stopPropagation();
      selecionarCelula(at.profissional_id, at.data);
    });
    div.addEventListener("dblclick", (ev) => {
      ev.stopPropagation();
      abrirEditorBloco(at.profissional_id, at.data, at);
    });

    // Arrastar bloco existente na grade
    div.addEventListener("dragstart", (ev) => {
      _dragPayload = {
        origem: "grade",
        origem_profissional_id: at.profissional_id,
        origem_data: at.data,
        atribuicao: at,
      };
      ev.dataTransfer.effectAllowed = "copyMove";
      document.querySelectorAll(".grade-cell").forEach((c) => c.classList.add("drop-disponivel"));
    });
    div.addEventListener("dragend", () => {
      _dragPayload = null;
      limparHighlightsDrop();
    });

    // Redimensionamento em passos de 15 min pelas bordas
    if (ehTurno && !at.bloqueada) {
      const hLeft = div.querySelector(".resize-handle.left");
      const hRight = div.querySelector(".resize-handle.right");
      if (hLeft) hLeft.addEventListener("mousedown", (e) => iniciarResize(e, div, at, "left"));
      if (hRight) hRight.addEventListener("mousedown", (e) => iniciarResize(e, div, at, "right"));
    }

    return div;
  }

  function iniciarResize(ev, elBloco, at, lado) {
    ev.preventDefault();
    ev.stopPropagation();
    elBloco.draggable = false;
    const x0 = ev.clientX;
    let deltaMin = 0;
    const lblTop = elBloco.querySelector(".bloco-topo span");

    function onMove(mEv) {
      const dx = mEv.clientX - x0;
      const passos = Math.round(dx / 12);
      const novoDelta = passos * 15;
      if (novoDelta !== deltaMin) {
        deltaMin = novoDelta;
        let ini = at.hora_inicio_min;
        let dur = at.duracao_presenca_min;
        if (lado === "left") {
          ini = Math.max(0, Math.min(1380, ini + deltaMin));
          dur = Math.max(60, at.duracao_presenca_min - (ini - at.hora_inicio_min));
        } else {
          dur = Math.max(60, Math.min(960, at.duracao_presenca_min + deltaMin));
        }
        if (lblTop) lblTop.textContent = `${hm(ini)}-${hm(ini + dur)}`;
      }
    }

    async function onUp() {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      elBloco.draggable = !at.bloqueada;
      if (deltaMin === 0) return;

      let ini = at.hora_inicio_min;
      let dur = at.duracao_presenca_min;
      if (lado === "left") {
        ini = Math.max(0, Math.min(1380, ini + deltaMin));
        dur = Math.max(60, at.duracao_presenca_min - (ini - at.hora_inicio_min));
      } else {
        dur = Math.max(60, Math.min(960, at.duracao_presenca_min + deltaMin));
      }

      const iv0 = at.intervalos && at.intervalos[0] ? at.intervalos[0] : { inicio_offset_min: 240, duracao_min: 60, gozado: true };
      const resp = await window.EscalaAPI.definirAtribuicao(_diag.escala.id, {
        profissional_id: at.profissional_id,
        data: at.data,
        tipo_bloco: "turno",
        turno_id: at.turno_id,
        hora_inicio_min: ini,
        duracao_presenca_min: dur,
        intervalo_offset_min: iv0.inicio_offset_min,
        intervalo_duracao_min: iv0.duracao_min,
        intervalo_gozado: iv0.gozado,
        cor_hex: at.cor_hex,
      });
      if (!resp.aceito) {
        window.EscalaAnimacoes.animarRejeicao(elBloco);
        window.EscalaAnimacoes.mostrarToast(resp.motivo, "erro");
        render(_diag);
      } else {
        _ultimaCelulaAnimar = `${at.profissional_id}|${at.data}`;
        if (_onScaleChanged) _onScaleChanged(resp);
      }
    }

    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  }

  function limparHighlightsDrop() {
    document.querySelectorAll(".grade-cell").forEach((c) => {
      c.classList.remove("drop-disponivel", "drop-over-valido", "drop-over-aviso", "drop-over-invalido");
    });
  }

  function configurarDropCelula(td) {
    let previewToken = 0;

    td.addEventListener("dragenter", async (ev) => {
      if (!_dragPayload) return;
      ev.preventDefault();
      const profId = td.dataset.profId;
      const dataIso = td.dataset.data;
      const token = ++previewToken;

      const body = montarPayloadParaApi(_dragPayload, profId, dataIso);
      try {
        const prev = await window.EscalaAPI.previewAtribuicao(_diag.escala.id, body);
        if (token !== previewToken) return;
        td.classList.remove("drop-over-valido", "drop-over-aviso", "drop-over-invalido");
        if (!prev.permitido) td.classList.add("drop-over-invalido");
        else if (prev.semaforo === "amarelo") td.classList.add("drop-over-aviso");
        else td.classList.add("drop-over-valido");
      } catch (_) {}
    });

    td.addEventListener("dragover", (ev) => {
      if (_dragPayload) {
        ev.preventDefault();
        ev.dataTransfer.dropEffect = ev.ctrlKey ? "copy" : "move";
      }
    });

    td.addEventListener("dragleave", () => {
      td.classList.remove("drop-over-valido", "drop-over-aviso", "drop-over-invalido");
    });

    td.addEventListener("drop", async (ev) => {
      ev.preventDefault();
      const payload = _dragPayload;
      limparHighlightsDrop();
      if (!payload) return;

      const profId = td.dataset.profId;
      const dataIso = td.dataset.data;

      if (payload.origem === "grade") {
        if (payload.origem_profissional_id === profId && payload.origem_data === dataIso) return;
        const resp = await window.EscalaAPI.moverBloco(_diag.escala.id, {
          origem_profissional_id: payload.origem_profissional_id,
          origem_data: payload.origem_data,
          destino_profissional_id: profId,
          destino_data: dataIso,
          copiar: ev.ctrlKey,
        });
        if (!resp.aceito) {
          const blocoOrig = document.querySelector(`.grade-cell[data-prof-id="${payload.origem_profissional_id}"][data-data="${payload.origem_data}"] .bloco-peca`);
          window.EscalaAnimacoes.animarRejeicao(blocoOrig);
          window.EscalaAnimacoes.mostrarToast(resp.motivo, "erro");
        } else {
          _ultimaCelulaAnimar = `${profId}|${dataIso}`;
          if (_onScaleChanged) _onScaleChanged(resp);
        }
      } else {
        // Peça da bandeja (inclui intervalo interno se arrastado sobre um turno existente!)
        if (payload.tipo === "intervalo_interno") {
          const atAtual = _diag.escala.atribuicoes.find((a) => a.profissional_id === profId && a.data === dataIso);
          if (!atAtual || atAtual.tipo_bloco !== "turno") {
            window.EscalaAnimacoes.mostrarToast("Solte o bloco de intervalo sobre um turno existente.", "aviso");
            return;
          }
          abrirEditorBloco(profId, dataIso, atAtual);
          return;
        }
        const body = montarPayloadParaApi(payload, profId, dataIso);
        const resp = await window.EscalaAPI.definirAtribuicao(_diag.escala.id, body);
        if (!resp.aceito) {
          window.EscalaAnimacoes.animarRejeicao(td);
          window.EscalaAnimacoes.mostrarToast(resp.motivo, "erro");
        } else {
          _ultimaCelulaAnimar = `${profId}|${dataIso}`;
          if (_onScaleChanged) _onScaleChanged(resp);
        }
      }
    });
  }

  function montarPayloadParaApi(payload, profId, dataIso) {
    if (payload.origem === "grade") {
      const a = payload.atribuicao;
      const iv0 = a.intervalos && a.intervalos[0] ? a.intervalos[0] : { inicio_offset_min: 240, duracao_min: 60, gozado: true };
      return {
        profissional_id: profId,
        data: dataIso,
        tipo_bloco: a.tipo_bloco,
        turno_id: a.turno_id,
        rotulo: a.rotulo,
        hora_inicio_min: a.hora_inicio_min,
        duracao_presenca_min: a.duracao_presenca_min,
        intervalo_offset_min: iv0.inicio_offset_min,
        intervalo_duracao_min: iv0.duracao_min,
        intervalo_gozado: iv0.gozado,
        cor_hex: a.cor_hex,
      };
    }
    if (payload.tipo === "turno") {
      const t = payload.turno;
      return {
        profissional_id: profId,
        data: dataIso,
        tipo_bloco: "turno",
        turno_id: t.id,
        rotulo: t.codigo,
        hora_inicio_min: t.hora_inicio_min,
        duracao_presenca_min: t.duracao_presenca_min,
        intervalo_offset_min: t.intervalo_offset_min,
        intervalo_duracao_min: t.intervalo_min,
        intervalo_gozado: t.intervalo_gozado,
        cor_hex: t.cor_hex,
      };
    }
    return {
      profissional_id: profId,
      data: dataIso,
      tipo_bloco: payload.tipo_bloco || "folga",
    };
  }

  function renderBandeja(esc) {
    const band = document.getElementById("bandeja-blocos");
    band.innerHTML = "";

    const t05 = esc.turnos.find((t) => t.codigo === "05-14") || esc.turnos[0];
    const t12 = esc.turnos.find((t) => t.codigo === "12-21") || esc.turnos[1];

    const itens = [];
    if (t05) itens.push({ label: t05.codigo, cor: t05.cor_hex, ehTurno: true, payload: { origem: "bandeja", tipo: "turno", turno: t05 } });
    if (t12 && (!t05 || t12.id !== t05.id)) itens.push({ label: t12.codigo, cor: t12.cor_hex, ehTurno: true, payload: { origem: "bandeja", tipo: "turno", turno: t12 } });
    itens.push({ label: "Folga", cor: window.EscalaCores.PADROES.folga, ehTurno: false, payload: { origem: "bandeja", tipo: "folga", tipo_bloco: "folga" } });
    itens.push({ label: "Intervalo", cor: "#F59E0B", ehTurno: true, payload: { origem: "bandeja", tipo: "intervalo_interno" } });

    itens.forEach((item) => {
      const est = window.EscalaCores.estiloPastel(item.cor, item.ehTurno);
      const chip = document.createElement("div");
      chip.className = "peca-bandeja";
      chip.textContent = item.label;
      chip.draggable = true;
      chip.style.background = item.label === "Intervalo" ? "#FEF3C7" : est.bg;
      chip.style.borderColor = item.label === "Intervalo" ? "#FCD34D" : est.borda;
      chip.style.color = item.label === "Intervalo" ? "#92400E" : est.texto;
      chip.title = "Arraste até a grade";

      chip.addEventListener("dragstart", () => {
        _dragPayload = item.payload;
        document.querySelectorAll(".grade-cell").forEach((c) => c.classList.add("drop-disponivel"));
      });
      chip.addEventListener("dragend", () => {
        _dragPayload = null;
        limparHighlightsDrop();
      });
      band.appendChild(chip);
    });

    // Botão Personalizado
    const btnPers = document.createElement("button");
    btnPers.className = "btn-ghost";
    btnPers.textContent = "+ Personalizado";
    btnPers.addEventListener("click", () => {
      if (!_celulaSelecionada) {
        window.EscalaAnimacoes.mostrarToast("Clique em uma célula da grade para inserir um bloco personalizado.", "info");
        return;
      }
      abrirEditorBloco(_celulaSelecionada.profId, _celulaSelecionada.data, null);
    });
    band.appendChild(btnPers);
  }

  function renderCoberturaStrip(cob) {
    const elResumo = document.getElementById("cobertura-resumo");
    const elBarras = document.getElementById("cobertura-barras");
    elResumo.textContent = cob.demanda_configurada
      ? `Piso 2h: ${cob.pior_dia_faixa_2h} • Demanda configurada`
      : `Piso 2h: ${cob.pior_dia_faixa_2h} • Pico: ${cob.pico_faixa_2h} (demanda não definida)`;

    elBarras.innerHTML = "";
    const maxVal = Math.max(1, ...cob.faixas_1h.map((f) => f.trabalhando_media));

    cob.faixas_1h.forEach((f) => {
      const ratio = f.trabalhando_media / maxVal;
      const alpha = (0.08 + ratio * 0.42).toFixed(2);
      const cel = document.createElement("div");
      cel.className = "cob-cel";
      cel.style.background = `rgba(99, 102, 241, ${alpha})`;
      if (f.situacao === "abaixo") {
        cel.style.borderColor = "#ef4444";
      }
      const demTxt = f.demanda_minima !== null ? `Mínimo: ${f.demanda_minima} (dif: ${(f.trabalhando_media - f.demanda_minima).toFixed(1)})` : "Demanda: não definida";
      cel.title = `${f.rotulo}\nTrabalhando (média): ${f.trabalhando_media}\nEscaladas: ${f.escaladas_media} | Intervalo: ${f.em_intervalo_media}\n${demTxt}`;
      cel.innerHTML = `<span class="h">${f.rotulo.slice(0, 3)}</span><span class="v">${f.trabalhando_media.toFixed(1)}</span>`;
      elBarras.appendChild(cel);
    });
  }

  function selecionarCelula(profId, dataIso) {
    _celulaSelecionada = { profId, data: dataIso };
    if (_diag) renderGrade(_diag);
  }

  function abrirPainelTecnica(profId) {
    if (!_diag) return;
    const prof = _diag.escala.profissionais.find((p) => p.id === profId);
    const j = _diag.jornadas[profId];
    const alerts = _diag.ocorrencias.filter((o) => o.profissional_id === profId && !o.eh_informativo);

    const html = `
      <div class="kpi-box"><span>Profissional</span><strong>${prof.codigo} — ${prof.nome}</strong></div>
      <div class="kpi-box"><span>Regime / Categoria</span><strong>${prof.regime_jornada} • ${prof.categoria}</strong></div>
      <div class="form-grid">
        <div class="kpi-box"><span>Média semanal</span><strong>${j ? j.media_semanal : "0h00"}</strong></div>
        <div class="kpi-box"><span>Total ciclo</span><strong>${j ? j.total_horas_efetivas : "0h00"}</strong></div>
        <div class="kpi-box"><span>Folgas</span><strong>${j ? j.total_dias_folga : 0}</strong></div>
        <div class="kpi-box"><span>Domingos</span><strong>${j ? `${j.domingos_trabalhados}/${j.total_domingos_ciclo}` : "0"}</strong></div>
      </div>
      <h4 style="margin:8px 0 4px;">Alertas individuais</h4>
      ${alerts.length === 0 ? `<p class="meta-text">Nenhuma ocorrência registrada.</p>` : alerts.map((a) => `<div class="ocorrencia-item ${a.nivel}"><strong>${a.titulo}</strong><div class="meta-text">${a.mensagem}</div></div>`).join("")}
    `;
    window.EscalaApp.abrirDrawer(`${prof.codigo} — ${prof.nome}`, html);
  }

  function abrirEditorBloco(profId, dataIso, atAtual) {
    const iniPad = atAtual && atAtual.hora_inicio_min !== null ? atAtual.hora_inicio_min : 300;
    const durPad = atAtual && atAtual.duracao_presenca_min > 0 ? atAtual.duracao_presenca_min : 540;
    const iv0 = atAtual && atAtual.intervalos && atAtual.intervalos[0] ? atAtual.intervalos[0] : { inicio_offset_min: 240, duracao_min: 60, gozado: true };

    const opts15 = Array.from({ length: 96 }, (_, i) => i * 15)
      .map((m) => `<option value="${m}" ${m === iniPad ? "selected" : ""}>${hm(m)}</option>`)
      .join("");

    const corpo = `
      <div class="form-grid">
        <div class="campo">
          <label>Tipo de bloco</label>
          <select id="ed-tipo">
            <option value="turno" ${!atAtual || atAtual.tipo_bloco === "turno" ? "selected" : ""}>Turno</option>
            <option value="folga" ${atAtual && atAtual.tipo_bloco === "folga" ? "selected" : ""}>Folga</option>
            <option value="folga_compensatoria" ${atAtual && atAtual.tipo_bloco === "folga_compensatoria" ? "selected" : ""}>Folga Compensatória</option>
            <option value="feriado" ${atAtual && atAtual.tipo_bloco === "feriado" ? "selected" : ""}>Feriado</option>
            <option value="ferias" ${atAtual && atAtual.tipo_bloco === "ferias" ? "selected" : ""}>Férias</option>
            <option value="afastamento" ${atAtual && atAtual.tipo_bloco === "afastamento" ? "selected" : ""}>Afastamento</option>
          </select>
        </div>
        <div class="campo">
          <label>Entrada (passos 15 min)</label>
          <select id="ed-ini">${opts15}</select>
        </div>
        <div class="campo">
          <label>Duração presença (min, passo 15)</label>
          <input id="ed-dur" type="number" step="15" min="60" max="960" value="${durPad}" />
        </div>
        <div class="campo">
          <label>Início intervalo (min após entrada)</label>
          <input id="ed-iv-off" type="number" step="15" min="0" max="720" value="${iv0.inicio_offset_min}" />
        </div>
        <div class="campo">
          <label>Duração do intervalo (min)</label>
          <input id="ed-iv-dur" type="number" step="15" min="0" max="180" value="${iv0.duracao_min}" />
        </div>
        <div class="campo">
          <label>Cor do bloco</label>
          <input id="ed-cor" type="color" value="${atAtual ? atAtual.cor_hex : "#3B82F6"}" style="height:34px;padding:2px;" />
        </div>
      </div>
      <div style="margin-top:10px;">
        <label><input id="ed-iv-goz" type="checkbox" ${iv0.gozado ? "checked" : ""}/> Intervalo gozado (desconta da jornada efetiva)</label>
      </div>
    `;

    const rodape = `
      ${atAtual ? `<button id="btn-ed-apagar" class="btn-ghost" style="color:#dc2626;margin-right:auto;">Remover bloco</button>` : ""}
      <button id="btn-ed-cancelar" class="btn-outline">Cancelar</button>
      <button id="btn-ed-salvar" class="btn-primary">Encaixar bloco</button>
    `;

    window.EscalaApp.abrirModal(`Editar bloco (${fmtBr(dataIso)})`, corpo, rodape);
    document.getElementById("btn-ed-cancelar").onclick = window.EscalaApp.fecharModal;

    const btnDel = document.getElementById("btn-ed-apagar");
    if (btnDel) {
      btnDel.onclick = async () => {
        const resp = await window.EscalaAPI.removerAtribuicao(_diag.escala.id, profId, dataIso);
        window.EscalaApp.fecharModal();
        if (resp.aceito && _onScaleChanged) _onScaleChanged(resp);
      };
    }

    document.getElementById("btn-ed-salvar").onclick = async () => {
      const resp = await window.EscalaAPI.definirAtribuicao(_diag.escala.id, {
        profissional_id: profId,
        data: dataIso,
        tipo_bloco: document.getElementById("ed-tipo").value,
        hora_inicio_min: Number(document.getElementById("ed-ini").value),
        duracao_presenca_min: Number(document.getElementById("ed-dur").value),
        intervalo_offset_min: Number(document.getElementById("ed-iv-off").value),
        intervalo_duracao_min: Number(document.getElementById("ed-iv-dur").value),
        intervalo_gozado: document.getElementById("ed-iv-goz").checked,
        cor_hex: document.getElementById("ed-cor").value,
      });
      if (!resp.aceito) {
        window.EscalaAnimacoes.mostrarToast(resp.motivo, "erro");
        return;
      }
      _ultimaCelulaAnimar = `${profId}|${dataIso}`;
      window.EscalaApp.fecharModal();
      if (_onScaleChanged) _onScaleChanged(resp);
    };
  }

  function init() {
    document.getElementById("sel-semana").addEventListener("change", (e) => {
      _semanaIdx = Number(e.target.value);
      if (_diag) renderGrade(_diag);
    });
    document.getElementById("btn-sem-ant").addEventListener("click", () => {
      if (_semanaIdx > 0) {
        _semanaIdx--;
        render(_diag);
      }
    });
    document.getElementById("btn-sem-prox").addEventListener("click", () => {
      if (_diag && _semanaIdx < _diag.escala.num_semanas - 1) {
        _semanaIdx++;
        render(_diag);
      }
    });

    document.getElementById("btn-undo").addEventListener("click", async () => {
      if (!_diag) return;
      const resp = await window.EscalaAPI.undo(_diag.escala.id);
      if (_onScaleChanged) _onScaleChanged(resp);
    });
    document.getElementById("btn-redo").addEventListener("click", async () => {
      if (!_diag) return;
      const resp = await window.EscalaAPI.redo(_diag.escala.id);
      if (_onScaleChanged) _onScaleChanged(resp);
    });
    document.getElementById("btn-salvar-versao").addEventListener("click", async () => {
      if (!_diag) return;
      const resp = await window.EscalaAPI.salvarVersao(_diag.escala.id);
      window.EscalaAnimacoes.mostrarToast(`Versão v${resp.versao} salva no banco local.`);
      if (_onScaleChanged) _onScaleChanged(resp);
    });

    document.getElementById("btn-config-demanda").addEventListener("click", () => {
      if (!_diag) return;
      const atual = _diag.escala.demanda || [];
      const padroes = [
        { hi: 300, hf: 420, label: "05h–07h" },
        { hi: 420, hf: 720, label: "07h–12h" },
        { hi: 720, hf: 1020, label: "12h–17h" },
        { hi: 1020, hf: 1260, label: "17h–21h" },
      ];
      const rows = padroes
        .map((p, idx) => {
          const ex = atual.find((d) => d.hora_inicio_min === p.hi && d.hora_fim_min === p.hf);
          const v = ex && ex.minimo_profissionais ? ex.minimo_profissionais : "";
          return `<div class="campo"><label>${p.label} (mín. técnicas)</label><input class="dem-input" data-hi="${p.hi}" data-hf="${p.hf}" type="number" min="0" max="50" placeholder="Não definida" value="${v}" /></div>`;
        })
        .join("");
      window.EscalaApp.abrirModal(
        "Demanda mínima por faixa horária",
        `<p class="meta-text">Deixe em branco para manter como não definida.</p><div class="form-grid">${rows}</div>`,
        `<button id="btn-dem-limpar" class="btn-outline">Limpar tudo</button><button id="btn-dem-ok" class="btn-primary">Salvar demanda</button>`
      );
      document.getElementById("btn-dem-limpar").onclick = async () => {
        const resp = await window.EscalaAPI.salvarDemanda(_diag.escala.id, []);
        window.EscalaApp.fecharModal();
        if (_onScaleChanged) _onScaleChanged(resp);
      };
      document.getElementById("btn-dem-ok").onclick = async () => {
        const faixas = Array.from(document.querySelectorAll(".dem-input"))
          .map((inp) => ({
            hora_inicio_min: Number(inp.dataset.hi),
            hora_fim_min: Number(inp.dataset.hf),
            minimo_profissionais: inp.value ? Number(inp.value) : null,
          }))
          .filter((f) => f.minimo_profissionais && f.minimo_profissionais > 0);
        const resp = await window.EscalaAPI.salvarDemanda(_diag.escala.id, faixas);
        window.EscalaApp.fecharModal();
        if (_onScaleChanged) _onScaleChanged(resp);
      };
    });

    // Atalhos de teclado: Delete, Ctrl+C, Ctrl+V
    document.addEventListener("keydown", async (ev) => {
      if (!_diag || document.getElementById("tela-montar").classList.contains("hidden")) return;
      if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) return;

      if (ev.key === "Delete" && _celulaSelecionada) {
        const resp = await window.EscalaAPI.removerAtribuicao(_diag.escala.id, _celulaSelecionada.profId, _celulaSelecionada.data);
        if (resp.aceito && _onScaleChanged) _onScaleChanged(resp);
      } else if (ev.ctrlKey && ev.key.toLowerCase() === "c" && _celulaSelecionada) {
        const at = _diag.escala.atribuicoes.find((a) => a.profissional_id === _celulaSelecionada.profId && a.data === _celulaSelecionada.data);
        if (at) {
          _clipboard = at;
          window.EscalaAnimacoes.mostrarToast(`Bloco ${at.rotulo} copiado.`);
        }
      } else if (ev.ctrlKey && ev.key.toLowerCase() === "v" && _celulaSelecionada && _clipboard) {
        const body = montarPayloadParaApi({ origem: "grade", atribuicao: _clipboard }, _celulaSelecionada.profId, _celulaSelecionada.data);
        const resp = await window.EscalaAPI.definirAtribuicao(_diag.escala.id, body);
        if (!resp.aceito) window.EscalaAnimacoes.mostrarToast(resp.motivo, "erro");
        else if (_onScaleChanged) _onScaleChanged(resp);
      }
    });
  }

  return {
    init,
    render,
    setOnScaleChanged,
    getSemanaAtual: () => _semanaIdx,
  };
})();
