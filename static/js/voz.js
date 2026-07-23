/* TFD.Digital — leitura por voz (Fase 7 completa, seção 3.9 do manual).
 * Dois modos, escolhidos pelo município em ConfiguracaoInstitucional:
 *  - LITERAL: lê o texto visível da tela, palavra por palavra.
 *  - CONTEXTUAL: procura um elemento [data-instrucao-voz] visível na tela
 *    (roteiro específico daquele passo, ver ia_assistente/prompts.py) e lê
 *    ele em vez do texto literal — explica o que fazer, não só lê o rótulo.
 * Nunca quebra a tela: sem suporte a speechSynthesis, os botões viram no-op.
 */
(function () {
  var SUPORTADO = "speechSynthesis" in window;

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
    return conteudo.innerText.replace(/\s+/g, " ").trim();
  }

  function falar(texto) {
    if (!SUPORTADO || !texto) return;
    window.speechSynthesis.cancel();
    var fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";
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

  document.addEventListener("DOMContentLoaded", function () {
    var botao = document.getElementById("botao-ouvir-pagina");
    if (!botao || !SUPORTADO) return;
    botao.addEventListener("click", ouvirPaginaAtual);
  });
})();
