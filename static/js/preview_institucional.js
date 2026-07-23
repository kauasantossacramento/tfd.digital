/* TFD.Digital — prévia em tempo real no Painel do Desenvolvedor (Fase 8).
 * Cores: aplicadas direto nas variáveis CSS da página (o mesmo tema usado
 * em todo o sistema), então o Admin DEV vê o efeito de verdade antes de
 * salvar. Imagens (logo/brasão/banner): uma miniatura aparece assim que o
 * arquivo é escolhido, via URL.createObjectURL — nada é enviado ao
 * servidor até o formulário ser de fato submetido.
 */
document.addEventListener("DOMContentLoaded", function () {
  var corPrimaria = document.querySelector('input[name="cor_primaria"]');
  var corSecundaria = document.querySelector('input[name="cor_secundaria"]');

  if (corPrimaria) {
    corPrimaria.addEventListener("input", function (evento) {
      document.documentElement.style.setProperty("--tenant-cor-primaria", evento.target.value);
    });
  }
  if (corSecundaria) {
    corSecundaria.addEventListener("input", function (evento) {
      document.documentElement.style.setProperty("--tenant-cor-secundaria", evento.target.value);
    });
  }

  ["logo_sistema", "brasao", "banner_capa", "logo"].forEach(function (nomeCampo) {
    var input = document.querySelector('input[name="' + nomeCampo + '"]');
    if (!input) return;
    var preview = document.createElement("img");
    preview.className = "preview-institucional__imagem";
    preview.alt = "Prévia de " + nomeCampo;
    preview.hidden = true;
    input.insertAdjacentElement("afterend", preview);
    input.addEventListener("change", function () {
      if (input.files && input.files[0]) {
        preview.src = URL.createObjectURL(input.files[0]);
        preview.hidden = false;
      }
    });
  });
});
