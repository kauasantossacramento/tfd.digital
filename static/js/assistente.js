/* TFD.Digital — widget do assistente de IA (seção 3.9 do manual, Fase 7).
 * Chat com texto e voz: pergunta por texto ou por microfone (Web Speech
 * Recognition), resposta em texto sempre e falada em voz alta quando o
 * assistente de voz está habilitado (window.TFD_VOZ_HABILITADA, ver
 * voz.js). Nunca opina sobre casos individuais (garantido no prompt de
 * sistema do backend). Quando a IA não sabe responder ou o cidadão pede
 * um atendente, mostra o botão de WhatsApp.
 */
function pegarCookieCSRF() {
  const linha = document.cookie.split("; ").find((l) => l.startsWith("csrftoken="));
  return linha ? decodeURIComponent(linha.split("=")[1]) : "";
}

const ReconhecimentoDeVoz = window.SpeechRecognition || window.webkitSpeechRecognition;

document.addEventListener("alpine:init", function () {
  Alpine.data("assistenteChat", function () {
    return {
      aberto: false,
      mensagens: [],
      pergunta: "",
      carregando: false,
      precisaAtendente: false,
      ouvindo: false,
      microfoneSuportado: !!ReconhecimentoDeVoz,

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

      iniciarEscuta() {
        if (!this.microfoneSuportado || this.ouvindo) return;
        const reconhecimento = new ReconhecimentoDeVoz();
        reconhecimento.lang = "pt-BR";
        reconhecimento.interimResults = false;
        reconhecimento.maxAlternatives = 1;
        this.ouvindo = true;
        reconhecimento.onresult = (evento) => {
          this.pergunta = evento.results[0][0].transcript;
        };
        reconhecimento.onerror = () => { this.ouvindo = false; };
        reconhecimento.onend = () => { this.ouvindo = false; };
        reconhecimento.start();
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
            if (dados.resposta) {
              this.mensagens.push({ autor: "assistente", texto: dados.resposta });
              if (window.TFD_VOZ_HABILITADA && window.TFD_falar) window.TFD_falar(dados.resposta);
            }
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
