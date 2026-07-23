/* TFD.Digital — animação de digitação no título da capa (home).
 * Progressivo: sem JS, o texto normal do servidor já aparece; com JS,
 * digita a partir do vazio. Respeita prefers-reduced-motion.
 */
document.addEventListener("DOMContentLoaded", function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var titulo = document.querySelector("[data-titulo-animado]");
  if (!titulo) return;

  var textoCompleto = titulo.textContent.trim();
  if (!textoCompleto) return;

  titulo.textContent = "";
  titulo.classList.add("hero__titulo--digitando");

  var indice = 0;
  function digitar() {
    indice++;
    titulo.textContent = textoCompleto.slice(0, indice);
    if (indice < textoCompleto.length) {
      setTimeout(digitar, 28);
    } else {
      titulo.classList.remove("hero__titulo--digitando");
    }
  }
  setTimeout(digitar, 150);
});
