/**
 * Animações leves: mola no encaixe, balanço na rejeição, balão explicativo e transição de telas.
 */
window.EscalaAnimacoes = (() => {
  let _toastTimer = null;

  function reduzida() {
    return document.documentElement.getAttribute("data-reduce-motion") === "true";
  }

  function animarEncaixe(el) {
    if (!el || reduzida()) return;
    el.classList.remove("anim-spring");
    void el.offsetWidth;
    el.classList.add("anim-spring");
  }

  function animarRejeicao(el) {
    if (!el || reduzida()) return;
    el.classList.remove("anim-reject");
    void el.offsetWidth;
    el.classList.add("anim-reject");
  }

  function animarEntradaTela(el) {
    if (!el || reduzida()) return;
    el.classList.remove("screen-enter");
    void el.offsetWidth;
    el.classList.add("screen-enter");
  }

  function mostrarToast(mensagem, tipo = "info", duracaoMs = 4200) {
    const el = document.getElementById("toast-feedback");
    if (!el) return;
    el.textContent = mensagem;
    el.className = `toast-feedback ${tipo}`;
    el.classList.remove("hidden");
    clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => {
      el.classList.add("hidden");
    }, duracaoMs);
  }

  return { animarEncaixe, animarRejeicao, animarEntradaTela, mostrarToast };
})();
