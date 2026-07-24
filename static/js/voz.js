/* TFD.Digital — leitura por voz (Fase 7 completa, seção 3.9 do manual).
 * Dois modos de CONTEÚDO, escolhidos pelo município em ConfiguracaoInstitucional:
 *  - LITERAL: lê o texto visível da tela, palavra por palavra.
 *  - CONTEXTUAL: procura um elemento [data-instrucao-voz] visível na tela
 *    (roteiro específico daquele passo, ver ia_assistente/prompts.py) e lê
 *    ele em vez do texto literal — explica o que fazer, não só lê o rótulo.
 *
 * Separado disso, cada pessoa liga/desliga o "modo de voz" para si mesma
 * (feedback do cliente: a leitura não pode ser só um botão de "ouvir uma
 * vez" — precisa virar um modo persistente que a pessoa escolhe manter
 * ligado). A preferência é salva no navegador (localStorage), independente
 * de login, e some — o botão continua existindo (ver base.html), mas com o
 * modo desligado ele só lê sob clique; com o modo ligado, cada página nova
 * carregada já é lida sozinha, sem precisar clicar de novo.
 *
 * Nunca quebra a tela: sem suporte a speechSynthesis, os botões viram no-op.
 */
(function () {
  var SUPORTADO = "speechSynthesis" in window;
  var CHAVE_MODO_ATIVO = "tfd-voz-ativa";

  if (SUPORTADO) {
    // Chrome carrega a lista de vozes de forma assíncrona — chamar uma vez
    // cedo "esquenta" a lista para as chamadas de falar() já saírem certas.
    window.speechSynthesis.getVoices();
    window.speechSynthesis.addEventListener("voiceschanged", function () {
      window.speechSynthesis.getVoices();
    });
  }

  function elementoVisivel(el) {
    return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  }

  function instrucaoContextualVisivel() {
    var candidatos = document.querySelectorAll("[data-instrucao-voz]");
    for (var i = 0; i < candidatos.length; i++) {
      if (elementoVisivel(candidatos[i])) {
        return candidatos[i].getAttribute("data-instrucao-voz");
      }
    }
    return "";
  }

  function textoLiteralDaPagina() {
    var conteudo = document.getElementById("conteudo");
    if (!conteudo) return "";
    // Lê bloco por bloco (título, parágrafo, item de lista...) em vez do
    // innerText inteiro — assim cada seção vira uma "frase" própria, com
    // pausa no fim, ao invés de tudo virar um texto corrido sem respiro.
    var blocos = conteudo.querySelectorAll("h1, h2, h3, h4, p, li, blockquote, figcaption, td, th, label");
    var partes = [];
    blocos.forEach(function (bloco) {
      if (!elementoVisivel(bloco)) return;
      var texto = bloco.innerText.trim().replace(/\s+/g, " ");
      if (texto) partes.push(/[.!?:;]$/.test(texto) ? texto : texto + ".");
    });
    if (partes.length === 0) {
      return conteudo.innerText.replace(/\s+/g, " ").trim();
    }
    return partes.join(" ");
  }

  function vozPortuguesaPreferida() {
    var vozes = window.speechSynthesis.getVoices() || [];
    return (
      vozes.find(function (v) { return v.lang === "pt-BR"; }) ||
      vozes.find(function (v) { return v.lang && v.lang.indexOf("pt") === 0; }) ||
      null
    );
  }

  function falar(texto) {
    if (!SUPORTADO || !texto) return;
    window.speechSynthesis.cancel();
    var fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";
    fala.rate = 1.2;
    // sem uma voz pt-BR explícita, alguns navegadores caem para uma voz em
    // outro idioma "lendo" o texto foneticamente errado (acentos somem,
    // leitura fica embaralhada) — escolher a voz certa corrige isso.
    var voz = vozPortuguesaPreferida();
    if (voz) fala.voice = voz;
    window.speechSynthesis.speak(fala);
  }
  window.TFD_falar = falar;

  function ouvirPaginaAtual() {
    if (window.TFD_VOZ_MODO === "CONTEXTUAL") {
      var instrucao = instrucaoContextualVisivel();
      if (instrucao) {
        falar(instrucao);
        return;
      }
    }
    falar(textoLiteralDaPagina());
  }

  function modoAtivo() {
    return localStorage.getItem(CHAVE_MODO_ATIVO) === "1";
  }
  window.TFD_vozModoAtivo = modoAtivo;

  function atualizarBotao(botao, ativo) {
    botao.setAttribute("aria-pressed", ativo ? "true" : "false");
    botao.classList.toggle("header__ouvir--ativo", ativo);
    botao.setAttribute("aria-label", ativo ? "Desativar modo de voz" : "Ativar modo de voz");
    botao.title = ativo
      ? "Modo de voz ativado — cada página é lida automaticamente"
      : "Modo de voz — lê as páginas em voz alta";
  }

  document.addEventListener("DOMContentLoaded", function () {
    var botao = document.getElementById("botao-ouvir-pagina");
    if (!botao || !SUPORTADO) return;

    var ativo = modoAtivo();
    atualizarBotao(botao, ativo);
    if (ativo) {
      // pequeno atraso para o conteúdo da página terminar de renderizar
      window.setTimeout(ouvirPaginaAtual, 400);
    }

    botao.addEventListener("click", function () {
      ativo = !ativo;
      localStorage.setItem(CHAVE_MODO_ATIVO, ativo ? "1" : "0");
      atualizarBotao(botao, ativo);
      if (ativo) {
        ouvirPaginaAtual();
      } else {
        window.speechSynthesis.cancel();
      }
    });
  });
})();
