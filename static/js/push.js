/* TFD.Digital — notificações push via Firebase Cloud Messaging.
 *
 * Só faz algo se `window.TFD_FIREBASE_CONFIG` existir (injetado no
 * base.html apenas quando o município configurou as chaves — ver
 * settings.FIREBASE_WEB_CONFIG). Pede o token só sob um gesto explícito
 * do usuário (clique em "Ativar notificações"), nunca automaticamente.
 */
(function () {
  "use strict";

  if (!window.TFD_FIREBASE_CONFIG || !window.TFD_FIREBASE_VAPID_KEY) return;
  if (!("Notification" in window) || !("serviceWorker" in navigator)) return;

  function pegarCookie(nome) {
    const valor = document.cookie.split("; ").find((linha) => linha.startsWith(nome + "="));
    return valor ? decodeURIComponent(valor.split("=")[1]) : "";
  }

  function enviarTokenAoServidor(token) {
    return fetch("/notificacoes/registrar-dispositivo/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": pegarCookie("csrftoken"),
      },
      body: JSON.stringify({ token: token }),
    });
  }

  function ativarNotificacoes(botao) {
    if (botao) botao.classList.add("botao--carregando");
    Notification.requestPermission()
      .then(function (permissao) {
        if (permissao !== "granted") {
          throw new Error("Permissão não concedida.");
        }
        firebase.initializeApp(window.TFD_FIREBASE_CONFIG);
        const messaging = firebase.messaging();
        return navigator.serviceWorker
          .register("/firebase-messaging-sw.js")
          .then(function (registro) {
            return messaging.getToken({
              vapidKey: window.TFD_FIREBASE_VAPID_KEY,
              serviceWorkerRegistration: registro,
            });
          });
      })
      .then(function (token) {
        return enviarTokenAoServidor(token);
      })
      .then(function () {
        if (botao) {
          botao.textContent = "✓ Notificações ativadas";
          botao.disabled = true;
        }
      })
      .catch(function () {
        if (botao) botao.textContent = "Não foi possível ativar agora";
      })
      .finally(function () {
        if (botao) botao.classList.remove("botao--carregando");
      });
  }

  document.addEventListener("click", function (evento) {
    const botao = evento.target.closest("[data-ativar-notificacoes]");
    if (botao) ativarNotificacoes(botao);
  });
})();
