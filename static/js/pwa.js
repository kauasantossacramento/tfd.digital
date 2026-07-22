/* TFD.Digital — instalação do PWA (seção 3.12 do manual)
 *
 * Estados do botão "Instalar aplicativo":
 *  - escondido até o navegador sinalizar instalabilidade (beforeinstallprompt)
 *    ou até detectarmos iOS/Safari sem instalação;
 *  - clique abre SEMPRE o modal explicativo antes do prompt nativo;
 *  - em modo standalone (app instalado) nenhum botão aparece;
 *  - se instalado mas acessando pelo navegador, mostra selo discreto.
 */
(function () {
  "use strict";

  var promptInstalacao = null;
  var conviteRecusadoNestaSessao = false;

  var botoes = function () { return document.querySelectorAll("[data-pwa-instalar]"); };
  var selos = function () { return document.querySelectorAll("[data-pwa-instalado]"); };
  var modal = document.getElementById("modal-instalar-app");
  var blocoIOS = document.getElementById("modal-instalar-ios");

  function emModoStandalone() {
    return window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true;
  }

  function ehIOS() {
    return /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream;
  }

  function jaFoiInstalado() {
    return localStorage.getItem("tfd_pwa_instalado") === "1";
  }

  function mostrarBotoes() {
    if (emModoStandalone() || conviteRecusadoNestaSessao) return;
    if (jaFoiInstalado()) {
      selos().forEach(function (s) { s.hidden = false; });
      return;
    }
    botoes().forEach(function (b) { b.hidden = false; });
  }

  function esconderBotoes() {
    botoes().forEach(function (b) { b.hidden = true; });
  }

  function marcarCarregando(carregando) {
    botoes().forEach(function (b) { b.disabled = carregando; });
  }

  function abrirModal() {
    if (!modal) return;
    if (blocoIOS) blocoIOS.hidden = !ehIOS();
    modal.hidden = false;
  }

  function fecharModal() {
    if (modal) modal.hidden = true;
  }

  // Android/desktop: navegador sinaliza que o app é instalável
  window.addEventListener("beforeinstallprompt", function (evento) {
    evento.preventDefault(); // nunca deixar o prompt nativo disparar sem contexto
    promptInstalacao = evento;
    mostrarBotoes();
  });

  window.addEventListener("appinstalled", function () {
    localStorage.setItem("tfd_pwa_instalado", "1");
    promptInstalacao = null;
    esconderBotoes();
    fecharModal();
  });

  document.addEventListener("click", function (evento) {
    var alvo = evento.target;

    if (alvo.closest("[data-pwa-instalar]")) {
      abrirModal(); // sempre o modal explicativo primeiro (critério da Fase 0)
      return;
    }

    if (alvo.closest("[data-pwa-agora-nao]")) {
      conviteRecusadoNestaSessao = true;
      fecharModal();
      esconderBotoes();
      return;
    }

    if (alvo.closest("[data-pwa-confirmar]")) {
      if (promptInstalacao) {
        marcarCarregando(true);
        promptInstalacao.prompt();
        promptInstalacao.userChoice.finally(function () {
          marcarCarregando(false);
          promptInstalacao = null;
          fecharModal();
          esconderBotoes();
        });
      } else if (ehIOS() && blocoIOS) {
        // iOS não tem beforeinstallprompt: mantém o modal com o passo a passo
        blocoIOS.hidden = false;
        blocoIOS.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } else {
        fecharModal();
      }
      return;
    }

    if (modal && !modal.hidden && !alvo.closest(".modal-pwa__caixa")) {
      fecharModal();
    }
  });

  // iOS nunca dispara beforeinstallprompt: oferecer o caminho manual
  if (ehIOS() && !emModoStandalone() && !jaFoiInstalado()) {
    mostrarBotoes();
  }

  // Registro do Service Worker (cache de estáticos + fallback offline)
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {
        /* sem SW o site continua funcionando normalmente */
      });
    });
  }
})();
