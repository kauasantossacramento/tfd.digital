/* TFD.Digital — animação de palavra rotativa no título da capa (home).
 * Uma palavra dentro da frase alterna entre sinônimos (acessível, simples,
 * rápida, humana...), com transição suave. Progressivo: sem JS, a
 * primeira palavra da lista já aparece normalmente (vem do HTML).
 * Respeita prefers-reduced-motion (só troca sem a transição de fade).
 */
document.addEventListener("DOMContentLoaded", function () {
  var elemento = document.querySelector(".hero__palavra-rotativa");
  if (!elemento) return;

  var palavras = (elemento.getAttribute("data-palavras") || "")
    .split(",")
    .map(function (p) { return p.trim(); })
    .filter(Boolean);
  if (palavras.length < 2) return;

  var reduzirMovimento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var indice = 0;

  function trocar() {
    indice = (indice + 1) % palavras.length;
    if (reduzirMovimento) {
      elemento.textContent = palavras[indice];
      return;
    }
    elemento.classList.add("hero__palavra-rotativa--saindo");
    setTimeout(function () {
      elemento.textContent = palavras[indice];
      elemento.classList.remove("hero__palavra-rotativa--saindo");
    }, 240);
  }

  setInterval(trocar, 2400);
});
