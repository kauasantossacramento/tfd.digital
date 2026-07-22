/* TFD.Digital — ajudas de formulário do wizard (seção 3.5)
 * - máscara e validação de CPF em tempo real (client-side; o servidor revalida)
 * - autopreenchimento de endereço por CEP (ViaCEP)
 */
(function () {
  "use strict";

  function somenteDigitos(valor) {
    return (valor || "").replace(/\D/g, "");
  }

  /* ---------------- CPF ---------------- */
  function mascaraCPF(valor) {
    var d = somenteDigitos(valor).slice(0, 11);
    return d
      .replace(/(\d{3})(\d)/, "$1.$2")
      .replace(/(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
      .replace(/\.(\d{3})(\d{1,2})$/, ".$1-$2");
  }

  function cpfValido(valor) {
    var cpf = somenteDigitos(valor);
    if (cpf.length !== 11 || /^(\d)\1{10}$/.test(cpf)) return false;
    for (var pos = 9; pos <= 10; pos++) {
      var soma = 0;
      for (var i = 0; i < pos; i++) soma += parseInt(cpf[i], 10) * (pos + 1 - i);
      var digito = ((soma * 10) % 11) % 10;
      if (digito !== parseInt(cpf[pos], 10)) return false;
    }
    return true;
  }

  document.querySelectorAll('[data-mascara="cpf"]').forEach(function (campo) {
    campo.addEventListener("input", function () {
      campo.value = mascaraCPF(campo.value);
      campo.setCustomValidity("");
    });
    campo.addEventListener("blur", function () {
      if (campo.value && !cpfValido(campo.value)) {
        campo.setCustomValidity("CPF inválido. Confira os números digitados.");
        campo.reportValidity();
      }
    });
  });

  /* ---------------- CEP (ViaCEP) ---------------- */
  var campoCEP = document.querySelector("[data-cep]");
  if (campoCEP) {
    campoCEP.addEventListener("blur", function () {
      var cep = somenteDigitos(campoCEP.value);
      if (cep.length !== 8) return;
      fetch("https://viacep.com.br/ws/" + cep + "/json/")
        .then(function (resposta) { return resposta.json(); })
        .then(function (dados) {
          if (dados.erro) return;
          var preencher = {
            logradouro: dados.logradouro,
            bairro: dados.bairro,
            cidade: dados.localidade,
            uf: dados.uf,
          };
          Object.keys(preencher).forEach(function (nome) {
            var campo = document.querySelector('[name="' + nome + '"]');
            if (campo && preencher[nome]) campo.value = preencher[nome];
          });
          var numero = document.querySelector('[name="numero"]');
          if (numero) numero.focus();
        })
        .catch(function () { /* sem internet: preenchimento manual continua possível */ });
    });
  }
})();
