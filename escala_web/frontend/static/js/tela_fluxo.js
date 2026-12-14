/**
 * TELA 3 — FLUXO DO DIA
 * Aba 1: Linha do tempo animada 05h–21h estilo vídeo com contador "Técnicas trabalhando agora: X"
 * Aba 2: RODÍZIO semanal animado mostrando movimento das folgas
 */
window.TelaFluxo = (() => {
  const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];
  let _escala = null;
  let _dadosDia = null;
  let _dadosRodizio = null;
  let _minutoAtual = 300;
  let _timerDia = null;
  let _timerRod = null;
  let _semRodIdx = 0;

  function hm(min) {
    return `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
  }

  function addDias(iso, n) {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
  }

  async function carregar(escala) {
    _escala = escala;
    pausarDia();
    pausarRodizio();

    const selDia = document.getElementById("sel-fluxo-dia");
    selDia.innerHTML = "";
    const totalDias = Math.min(escala.num_semanas * 7, 49);
    for (let i = 0; i < totalDias; i++) {
      const dIso = addDias(escala.data_inicio, i);
      const opt = document.createElement("option");
      opt.value = dIso;
      opt.textContent = `${DIAS[i % 7]} ${dIso.split("-").reverse().join("/")}`;
      selDia.appendChild(opt);
    }

    const selTec = document.getElementById("sel-rod-tecnica");
    selTec.innerHTML = `<option value="">Todas as técnicas</option>`;
    escala.profissionais.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = `${p.codigo} — ${p.nome}`;
      selTec.appendChild(opt);
    });

    await carregarDia(selDia.value);
    _dadosRodizio = await window.EscalaAPI.fluxoRodizio(escala.id);
    _semRodIdx = 0;
    renderRodizio();
  }

  async function carregarDia(dataIso) {
    if (!_escala || !dataIso) return;
    _dadosDia = await window.EscalaAPI.fluxoDia(_escala.id, dataIso);
    renderTimeline();
    atualizarPosicaoMinuto(_minutoAtual);
  }

  function renderTimeline() {
    const cont = document.getElementById("timeline-container");
    if (!_dadosDia) return;
    const min0 = 300; // 05:00
    const span = 960; // 16h até 21:00

    cont.innerHTML = "";
    _dadosDia.linhas_tecnicas.forEach((lt) => {
      const row = document.createElement("div");
      row.className = "tl-row";
      row.dataset.profId = lt.profissional_id;

      let barraHtml = "";
      if (lt.trabalhando) {
        const leftPct = Math.max(0, ((lt.inicio_min - min0) / span) * 100);
        const widthPct = Math.min(100 - leftPct, ((lt.fim_min - lt.inicio_min) / span) * 100);
        const est = window.EscalaCores.estiloPastel(lt.cor, true);

        const ivsHtml = (lt.intervalos || [])
          .map((iv) => {
            const ivLeft = ((iv.inicio_min - lt.inicio_min) / (lt.fim_min - lt.inicio_min)) * 100;
            const ivWidth = ((iv.fim_min - iv.inicio_min) / (lt.fim_min - lt.inicio_min)) * 100;
            return `<div class="tl-iv" style="left:${ivLeft}%;width:${ivWidth}%;" title="Intervalo ${iv.inicio_hm}–${iv.fim_hm}"></div>`;
          })
          .join("");

        barraHtml = `
          <div class="tl-bar" style="left:${leftPct}%;width:${widthPct}%;background:${est.bg};border:1px solid ${est.borda};color:${est.texto};">
            <span>${lt.inicio_hm}–${lt.fim_hm}</span>
            ${ivsHtml}
          </div>
        `;
      } else {
        barraHtml = `<span class="meta-text" style="padding-left:8px;font-size:11px;">${lt.rotulo}</span>`;
      }

      row.innerHTML = `
        <div class="tl-label"><span>${lt.codigo}</span><span class="meta-text" data-estado></span></div>
        <div class="tl-track">${barraHtml}<div class="tl-cursor"></div></div>
      `;
      cont.appendChild(row);
    });
  }

  function atualizarPosicaoMinuto(minuto) {
    _minutoAtual = minuto;
    document.getElementById("slider-fluxo-hora").value = String(minuto);
    document.getElementById("fluxo-hora-atual").textContent = hm(minuto);
    if (!_dadosDia) return;

    const pct = ((minuto - 300) / 960) * 100;
    document.querySelectorAll("#timeline-container .tl-cursor").forEach((c) => {
      c.style.left = `${pct}%`;
    });

    const ponto = _dadosDia.serie_15m.find((s) => s.minuto === minuto) || _dadosDia.serie_15m[0];
    document.getElementById("fluxo-agora-num").textContent = ponto ? String(ponto.trabalhando) : "0";

    // Atualiza estado individual de cada técnica neste minuto
    _dadosDia.linhas_tecnicas.forEach((lt) => {
      const row = document.querySelector(`#timeline-container .tl-row[data-prof-id="${lt.profissional_id}"]`);
      if (!row) return;
      const lbl = row.querySelector("[data-estado]");
      const bar = row.querySelector(".tl-bar");
      if (!lt.trabalhando) {
        lbl.textContent = "Folga";
        return;
      }
      if (minuto < lt.inicio_min) {
        lbl.textContent = `Entra ${lt.inicio_hm}`;
        if (bar) bar.style.opacity = "0.45";
      } else if (minuto >= lt.fim_min) {
        lbl.textContent = `Saiu ${lt.fim_hm}`;
        if (bar) bar.style.opacity = "0.35";
      } else {
        const emIv = (lt.intervalos || []).some((iv) => iv.gozado && iv.inicio_min <= minuto && minuto < iv.fim_min);
        lbl.textContent = emIv ? "Intervalo" : "Trabalhando";
        lbl.style.color = emIv ? "#d97706" : "#16a34a";
        if (bar) bar.style.opacity = "1";
      }
    });
  }

  function pausarDia() {
    clearInterval(_timerDia);
    _timerDia = null;
    document.getElementById("btn-fluxo-play").textContent = "▶ Reproduzir";
  }

  function alternarPlayDia() {
    if (_timerDia) {
      pausarDia();
      return;
    }
    const vel = Number(document.getElementById("sel-fluxo-vel").value || 1);
    document.getElementById("btn-fluxo-play").textContent = "⏸ Pausar";
    _timerDia = setInterval(() => {
      let prox = _minutoAtual + 15;
      if (prox > 1260) prox = 300;
      atualizarPosicaoMinuto(prox);
    }, Math.round(450 / vel));
  }

  // --- ABA 2: RODÍZIO ---
  function renderRodizio() {
    const cont = document.getElementById("rodizio-container");
    if (!_dadosRodizio || !_dadosRodizio.semanas.length) return;
    const sem = _dadosRodizio.semanas[_semRodIdx];
    document.getElementById("lbl-rod-semana").textContent = `Semana ${sem.numero}/${_dadosRodizio.num_semanas} (${sem.data_inicio.slice(5)} a ${sem.data_fim.slice(5)})`;

    const tecFiltro = document.getElementById("sel-rod-tecnica").value;
    const rows = sem.linhas
      .map((l) => {
        const op = tecFiltro && tecFiltro !== l.id ? "opacity:0.35;" : "";
        const cols = l.dias
          .map((d) => {
            const ehTurno = d.tipo === "turno";
            const est = window.EscalaCores.estiloPastel(d.cor, ehTurno);
            const destFolga = !ehTurno ? "outline:1px solid var(--border);" : "";
            return `<td><span style="display:block;text-align:center;padding:4px 6px;border-radius:7px;background:${est.bg};color:${est.texto};font-weight:600;font-size:12px;${destFolga}">${d.rotulo}</span></td>`;
          })
          .join("");
        return `<tr style="${op}"><td><strong>${l.codigo}</strong> <span class="meta-text">${l.nome}</span></td>${cols}<td style="text-align:center;">${l.domingos_acum}</td></tr>`;
      })
      .join("");

    cont.innerHTML = `
      <table class="comp-table">
        <thead><tr><th>Técnica</th>${DIAS.map((d) => `<th style="text-align:center;">${d}</th>`).join("")}<th style="text-align:center;">Dom. acum.</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  function pausarRodizio() {
    clearInterval(_timerRod);
    _timerRod = null;
    document.getElementById("btn-rod-play").textContent = "▶ Reproduzir";
  }

  function alternarPlayRodizio() {
    if (_timerRod) {
      pausarRodizio();
      return;
    }
    document.getElementById("btn-rod-play").textContent = "⏸ Pausar";
    _timerRod = setInterval(() => {
      if (!_dadosRodizio) return;
      _semRodIdx = (_semRodIdx + 1) % _dadosRodizio.semanas.length;
      renderRodizio();
    }, 1000);
  }

  function init() {
    // Sub-abas Fluxo do dia / RODÍZIO
    document.querySelectorAll("[data-fluxo-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const alvo = btn.dataset.fluxoTab;
        document.querySelectorAll("[data-fluxo-tab]").forEach((b) => b.classList.toggle("active", b === btn));
        document.getElementById("aba-fluxo-dia").classList.toggle("hidden", alvo !== "dia");
        document.getElementById("aba-fluxo-rodizio").classList.toggle("hidden", alvo !== "rodizio");
        document.getElementById("fluxo-controles-dia").classList.toggle("hidden", alvo !== "dia");
        document.getElementById("fluxo-controles-rodizio").classList.toggle("hidden", alvo !== "rodizio");
      });
    });

    document.getElementById("sel-fluxo-dia").addEventListener("change", (e) => carregarDia(e.target.value));
    document.getElementById("slider-fluxo-hora").addEventListener("input", (e) => atualizarPosicaoMinuto(Number(e.target.value)));
    document.getElementById("btn-fluxo-play").addEventListener("click", alternarPlayDia);
    document.getElementById("btn-fluxo-reiniciar").addEventListener("click", () => {
      pausarDia();
      atualizarPosicaoMinuto(300);
    });

    document.getElementById("btn-rod-ant").addEventListener("click", () => {
      if (!_dadosRodizio) return;
      _semRodIdx = (_semRodIdx - 1 + _dadosRodizio.semanas.length) % _dadosRodizio.semanas.length;
      renderRodizio();
    });
    document.getElementById("btn-rod-prox").addEventListener("click", () => {
      if (!_dadosRodizio) return;
      _semRodIdx = (_semRodIdx + 1) % _dadosRodizio.semanas.length;
      renderRodizio();
    });
    document.getElementById("btn-rod-play").addEventListener("click", alternarPlayRodizio);
    document.getElementById("sel-rod-tecnica").addEventListener("change", renderRodizio);
  }

  return { init, carregar };
})();
