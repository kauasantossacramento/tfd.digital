/* TFD.Digital — widget do assistente de IA (seção 3.9 do manual, MVP Fase 7).
 * Chat simples: pergunta → resposta. Nunca opina sobre casos individuais
 * (isso é garantido no prompt de sistema do backend). Quando a IA não sabe
 * responder ou o cidadão pede um atendente, mostra o botão de WhatsApp.
 */
function pegarCookieCSRF() {
  const linha = document.cookie.split("; ").find((l) => l.startsWith("csrftoken="));
  return linha ? decodeURIComponent(linha.split("=")[1]) : "";
}

document.addEventListener("alpine:init", function () {
  Alpine.data("assistenteChat", function () {
    return {
      aberto: false,
      mensagens: [],
      pergunta: "",
      carregando: false,
      precisaAtendente: false,

      enviar() {
        const texto = this.pergunta.trim();
        if (!texto || this.carregando) return;
        this.mensagens.push({ autor: "usuario", texto: texto });
        this.pergunta = "";
        this._perguntarAoServidor({ pergunta: texto });
      },

      pedirAtendente() {
        this.precisaAtendente = true;
      },

      _perguntarAoServidor(corpo) {
        this.carregando = true;
        fetch("/assistente/perguntar/", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRFToken": pegarCookieCSRF() },
          body: JSON.stringify(corpo),
        })
          .then(function (r) { return r.json(); })
          .then((dados) => {
            if (dados.resposta) this.mensagens.push({ autor: "assistente", texto: dados.resposta });
            if (dados.precisa_atendente) this.precisaAtendente = true;
          })
          .catch(() => {
            this.mensagens.push({
              autor: "assistente",
              texto: "Não consegui responder agora. Fale com a Secretaria pelo WhatsApp.",
            });
            this.precisaAtendente = true;
          })
          .finally(() => { this.carregando = false; });
      },
    };
  });
});
