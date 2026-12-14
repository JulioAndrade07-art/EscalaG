/**
 * Cadastro centralizado de cores dos turnos e blocos.
 * Garante cores pastéis idênticas nas telas Montar, Escalas Prontas e Fluxo do Dia.
 */
window.EscalaCores = (() => {
  const PADROES = {
    "05-14": "#3B82F6", // Azul pastel
    "12-21": "#8B5CF6", // Lilás pastel
    "08-17": "#14B8A6", // Menta pastel
    "10-19": "#6366F1", // Índigo pastel
    "07-16": "#0EA5E9",
    "11-20": "#A855F7",
    "05-17": "#0D9488",
    "09-21": "#7C3AED",
    folga: "#94A3B8",
    folga_compensatoria: "#64748B",
    feriado: "#EF4444",
    ferias: "#10B981",
    afastamento: "#F59E0B",
    intervalo: "#F59E0B",
  };

  function hexParaRgb(hex) {
    const clean = (hex || "#3B82F6").replace("#", "");
    if (clean.length !== 6) return { r: 59, g: 130, b: 246 };
    return {
      r: parseInt(clean.slice(0, 2), 16),
      g: parseInt(clean.slice(2, 4), 16),
      b: parseInt(clean.slice(4, 6), 16),
    };
  }

  function estiloPastel(corHex, ehTurno = true) {
    const escuro = document.documentElement.getAttribute("data-theme") === "dark";
    const { r, g, b } = hexParaRgb(corHex);
    if (!ehTurno) {
      if (escuro) {
        return {
          bg: `rgba(${r}, ${g}, ${b}, 0.14)`,
          borda: `rgba(${r}, ${g}, ${b}, 0.28)`,
          texto: "#CBD5E1",
        };
      }
      return {
        bg: "#F1F5F9",
        borda: "#E2E8F0",
        texto: "#475569",
      };
    }

    if (escuro) {
      return {
        bg: `rgba(${r}, ${g}, ${b}, 0.22)`,
        borda: `rgba(${r}, ${g}, ${b}, 0.48)`,
        texto: "#F8FAFC",
      };
    }
    const bgR = Math.round(r * 0.16 + 255 * 0.84);
    const bgG = Math.round(g * 0.16 + 255 * 0.84);
    const bgB = Math.round(b * 0.16 + 255 * 0.84);
    const brR = Math.round(r * 0.36 + 255 * 0.64);
    const brG = Math.round(g * 0.36 + 255 * 0.64);
    const brB = Math.round(b * 0.36 + 255 * 0.64);
    const txR = Math.round(r * 0.45);
    const txG = Math.round(g * 0.45);
    const txB = Math.round(b * 0.45);
    return {
      bg: `rgb(${bgR}, ${bgG}, ${bgB})`,
      borda: `rgb(${brR}, ${brG}, ${brB})`,
      texto: `rgb(${txR}, ${txG}, ${txB})`,
    };
  }

  function corDeAtribuicao(at, escala) {
    if (!at) return PADROES.folga;
    if (at.tipo_bloco !== "turno") {
      return PADROES[at.tipo_bloco] || PADROES.folga;
    }
    if (escala && escala.turnos && at.turno_id) {
      const t = escala.turnos.find((x) => x.id === at.turno_id);
      if (t && t.cor_hex) return t.cor_hex;
    }
    return at.cor_hex || PADROES[at.rotulo] || "#3B82F6";
  }

  return { PADROES, estiloPastel, corDeAtribuicao };
})();
