/* TFD.Digital — entrada animada de seções ao rolar a página.
 * Progressive enhancement: sem JS ou com IntersectionObserver ausente,
 * o conteúdo permanece 100% visível (ver .js-sem-reveal em base.css).
 */
(function () {
  "use strict";

  if (!("IntersectionObserver" in window)) return;

  var elementos = document.querySelectorAll(".reveal");
  if (!elementos.length) return;

  var observador = new IntersectionObserver(
    function (entradas) {
      entradas.forEach(function (entrada) {
        if (entrada.isIntersecting) {
          entrada.target.classList.add("reveal--visivel");
          observador.unobserve(entrada.target);
        }
      });
    },
    { threshold: 0.15, rootMargin: "0px 0px -40px 0px" }
  );

  elementos.forEach(function (elemento) { observador.observe(elemento); });

  /* Header ganha sombra mais forte após rolar um pouco a página */
  var header = document.querySelector(".header");
  if (header) {
    window.addEventListener(
      "scroll",
      function () {
        header.classList.toggle("header--comscroll", window.scrollY > 8);
      },
      { passive: true }
    );
  }
})();
