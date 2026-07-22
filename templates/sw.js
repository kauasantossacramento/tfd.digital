{% load static %}/* TFD.Digital — Service Worker (seção 3.12 do manual)
 * Cache de assets estáticos + fallback offline claro. Não finge funcionar
 * 100% offline: dados vivos sempre vêm do servidor.
 * A versão do cache muda a cada deploy (estratégia definida na Fase 11).
 */
const VERSAO_CACHE = "tfd-v1";
const ASSETS_ESTATICOS = [
  "{% static 'css/design-tokens.css' %}",
  "{% static 'css/base.css' %}",
  "{% static 'js/pwa.js' %}",
  "{% static 'img/ks-tec-logo.png' %}",
  "/offline/",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches.open(VERSAO_CACHE).then((cache) => cache.addAll(ASSETS_ESTATICOS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches.keys().then((chaves) =>
      Promise.all(
        chaves.filter((chave) => chave !== VERSAO_CACHE).map((chave) => caches.delete(chave))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (evento) => {
  const requisicao = evento.request;
  if (requisicao.method !== "GET") return;

  const url = new URL(requisicao.url);

  // Estáticos: cache-first (rápido em conexões ruins)
  if (url.pathname.startsWith("/static/")) {
    evento.respondWith(
      caches.match(requisicao).then(
        (cacheado) =>
          cacheado ||
          fetch(requisicao).then((resposta) => {
            const copia = resposta.clone();
            caches.open(VERSAO_CACHE).then((cache) => cache.put(requisicao, copia));
            return resposta;
          })
      )
    );
    return;
  }

  // Navegação: network-first com fallback para a tela de "sem conexão"
  if (requisicao.mode === "navigate") {
    evento.respondWith(
      fetch(requisicao).catch(() =>
        caches.match("/offline/").then((pagina) => pagina || Response.error())
      )
    );
  }
});
