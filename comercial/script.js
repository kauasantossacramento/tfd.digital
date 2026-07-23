/* TFD.Digital — página comercial: menu móvel, reveal ao rolar a página,
 * e uma rede animada discreta no cartão do hero (eco do ícone hexagonal
 * de circuito da KS TEC). Sem dependências externas. */
(function () {
  "use strict";

  var prefereMenosMovimento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------------- Tema claro/escuro manual ---------------- */
  var botaoTema = document.getElementById("botao-tema");
  var CHAVE_TEMA = "tfd-comercial-tema";
  var temaSalvo = null;
  try { temaSalvo = window.localStorage.getItem(CHAVE_TEMA); } catch (e) { /* localStorage indisponível — segue sem persistir */ }
  if (temaSalvo === "dark" || temaSalvo === "light") {
    document.documentElement.setAttribute("data-theme", temaSalvo);
  }
  if (botaoTema) {
    botaoTema.addEventListener("click", function () {
      var atual = document.documentElement.getAttribute("data-theme");
      var prefereEscuroDoSistema = window.matchMedia("(prefers-color-scheme: dark)").matches;
      var estaEscuroAgora = atual ? atual === "dark" : prefereEscuroDoSistema;
      var novo = estaEscuroAgora ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", novo);
      try { window.localStorage.setItem(CHAVE_TEMA, novo); } catch (e) { /* sem persistência, tudo bem */ }
    });
  }

  /* ---------------- Menu móvel ---------------- */
  var botaoMenu = document.getElementById("botao-menu");
  var menuMovel = document.getElementById("menu-movel");
  if (botaoMenu && menuMovel) {
    botaoMenu.addEventListener("click", function () {
      var aberto = menuMovel.classList.toggle("aberto");
      botaoMenu.setAttribute("aria-expanded", aberto ? "true" : "false");
    });
    menuMovel.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        menuMovel.classList.remove("aberto");
        botaoMenu.setAttribute("aria-expanded", "false");
      });
    });
  }

  /* ---------------- Reveal ao rolar ---------------- */
  var elementosReveal = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !prefereMenosMovimento) {
    var observador = new IntersectionObserver(
      function (entradas) {
        entradas.forEach(function (entrada) {
          if (entrada.isIntersecting) {
            entrada.target.classList.add("visivel");
            observador.unobserve(entrada.target);
          }
        });
      },
      { threshold: 0.15, rootMargin: "0px 0px -40px 0px" }
    );
    elementosReveal.forEach(function (el) { observador.observe(el); });
  } else {
    elementosReveal.forEach(function (el) { el.classList.add("visivel"); });
  }

  /* ---------------- Rede animada no cartão do hero ---------------- */
  var tela = document.getElementById("tela-rede");
  if (tela && !prefereMenosMovimento) {
    var ctx = tela.getContext("2d");
    var pontos = [];
    var largura, altura;

    function redimensionar() {
      var retangulo = tela.parentElement.getBoundingClientRect();
      largura = tela.width = retangulo.width * window.devicePixelRatio;
      altura = tela.height = retangulo.height * window.devicePixelRatio;
      tela.style.width = retangulo.width + "px";
      tela.style.height = retangulo.height + "px";
    }

    function criarPontos() {
      var quantidade = 26;
      pontos = [];
      for (var i = 0; i < quantidade; i++) {
        pontos.push({
          x: Math.random() * largura,
          y: Math.random() * altura,
          vx: (Math.random() - 0.5) * 0.25,
          vy: (Math.random() - 0.5) * 0.25,
        });
      }
    }

    function desenhar() {
      ctx.clearRect(0, 0, largura, altura);
      ctx.strokeStyle = "rgba(255,255,255,0.14)";
      ctx.fillStyle = "rgba(255,255,255,0.55)";

      for (var i = 0; i < pontos.length; i++) {
        var p = pontos[i];
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < 0 || p.x > largura) p.vx *= -1;
        if (p.y < 0 || p.y > altura) p.vy *= -1;

        for (var j = i + 1; j < pontos.length; j++) {
          var q = pontos[j];
          var dx = p.x - q.x, dy = p.y - q.y;
          var distancia = Math.sqrt(dx * dx + dy * dy);
          var limite = largura * 0.18;
          if (distancia < limite) {
            ctx.globalAlpha = 1 - distancia / limite;
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            ctx.stroke();
          }
        }
        ctx.globalAlpha = 1;
        ctx.beginPath();
        ctx.arc(p.x, p.y, 2 * window.devicePixelRatio, 0, Math.PI * 2);
        ctx.fill();
      }
      requestAnimationFrame(desenhar);
    }

    redimensionar();
    criarPontos();
    window.addEventListener("resize", function () {
      redimensionar();
      criarPontos();
    });
    requestAnimationFrame(desenhar);
  }
})();
