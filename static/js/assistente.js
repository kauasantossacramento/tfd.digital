/* TFD.Digital — widget do assistente de IA (seção 3.9 do manual, Fase 7).
 * Chat com texto e voz: pergunta por texto ou por microfone (Web Speech
 * Recognition), com dois jeitos de gravar, como em apps de mensagem:
 *  - Segurar e soltar: solta = encerra a gravação e já envia (estilo
 *    WhatsApp). Distinguido de um toque pela duração do clique/toque.
 *  - Toque rápido (sem segurar): começa a gravar sozinho e só encerra
 *    quando o reconhecimento de voz detectar uma pausa longa (silêncio),
 *    ou quando a pessoa tocar de novo no botão para encerrar na hora.
 * Ao encerrar de qualquer um dos dois jeitos, a pergunta já é enviada
 * sozinha, sem precisar clicar em outro botão.
 *
 * Resposta em texto sempre; falada em voz alta quando o município
 * permite a função (window.TFD_VOZ_HABILITADA) E (a pessoa ativou o modo
 * de voz no botão do header — ver voz.js, window.TFD_vozModoAtivo — OU a
 * própria pergunta foi feita por voz: quem fala com o assistente espera
 * ouvir a resposta de volta, mesmo que o modo de voz da página esteja
 * desligado). Nunca opina sobre casos individuais (garantido no prompt de
 * sistema do backend). Quando a IA não sabe responder ou o cidadão pede
 * um atendente, mostra o WhatsApp.
 */
function pegarCookieCSRF() {
  const linha = document.cookie.split("; ").find((l) => l.startsWith("csrftoken="));
  return linha ? decodeURIComponent(linha.split("=")[1]) : "";
}

const ReconhecimentoDeVoz = window.SpeechRecognition || window.webkitSpeechRecognition;
const LIMIAR_SEGURAR_MS = 350;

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

      perguntaPorVoz: false,
      _reconhecimentoAtual: null,
      _pressaoIniciadaEm: 0,

      enviar() {
        const texto = this.pergunta.trim();
        if (!texto || this.carregando) return;
        const porVoz = this.perguntaPorVoz;
        this.perguntaPorVoz = false;
        this.mensagens.push({ autor: "usuario", texto: texto });
        this.pergunta = "";
        this._perguntarAoServidor({ pergunta: texto }, porVoz);
      },

      pedirAtendente() {
        this.precisaAtendente = true;
      },

      pressionarMicrofone() {
        if (!this.microfoneSuportado) return;
        if (this.ouvindo) {
          // já estava gravando (modo toque-e-solta) — este toque encerra e envia agora
          this._pressaoIniciadaEm = 0;
          if (this._reconhecimentoAtual) this._reconhecimentoAtual.stop();
          return;
        }
        this._pressaoIniciadaEm = Date.now();
        this._iniciarGravacao();
      },

      soltarMicrofone() {
        if (!this._pressaoIniciadaEm) return;
        const segurou = Date.now() - this._pressaoIniciadaEm >= LIMIAR_SEGURAR_MS;
        this._pressaoIniciadaEm = 0;
        if (segurou && this._reconhecimentoAtual) {
          // estilo WhatsApp: segurou e soltou — encerra e envia na hora
          this._reconhecimentoAtual.stop();
        }
        // toque rápido: continua gravando sozinho até detectar silêncio
        // longo ou até a pessoa tocar de novo (ver pressionarMicrofone)
      },

      _iniciarGravacao() {
        const reconhecimento = new ReconhecimentoDeVoz();
        reconhecimento.lang = "pt-BR";
        reconhecimento.interimResults = false;
        reconhecimento.maxAlternatives = 1;
        this.ouvindo = true;
        this._reconhecimentoAtual = reconhecimento;
        reconhecimento.onresult = (evento) => {
          this.pergunta = evento.results[0][0].transcript;
          this.perguntaPorVoz = true;
          this.enviar();
        };
        reconhecimento.onerror = (evento) => {
          this.ouvindo = false;
          this._reconhecimentoAtual = null;
          if (evento.error === "no-speech" || evento.error === "aborted") return;
          const mensagem = evento.error === "not-allowed" || evento.error === "service-not-allowed"
            ? "Não consegui usar o microfone. Seu navegador pode exigir uma conexão segura (https) para isso, ou o acesso ao microfone precisa ser permitido nas configurações do site."
            : "Não consegui ouvir agora. Tente de novo ou digite sua pergunta.";
          this.mensagens.push({ autor: "assistente", texto: mensagem });
        };
        reconhecimento.onend = () => {
          this.ouvindo = false;
          this._reconhecimentoAtual = null;
        };
        reconhecimento.start();
      },

      _perguntarAoServidor(corpo, porVoz) {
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
              const modoVozLigado = window.TFD_vozModoAtivo && window.TFD_vozModoAtivo();
              if (window.TFD_VOZ_HABILITADA && window.TFD_falar && (modoVozLigado || porVoz)) {
                window.TFD_falar(dados.resposta);
              }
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
