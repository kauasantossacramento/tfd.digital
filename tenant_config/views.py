from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views import View

from auditoria.models import LogAcesso

from .forms import ConfiguracaoInstitucionalForm
from .models import ConfiguracaoInstitucional


class ManifestView(View):
    """
    `manifest.json` do PWA gerado dinamicamente por município (seção 3.12).

    Nome, cores e ícones vêm de ConfiguracaoInstitucional — instalar o app da
    Prefeitura X mostra o nome e o ícone da Prefeitura X, sem deploy.
    """

    def get(self, request):
        config = ConfiguracaoInstitucional.obter()
        icone = config.logo.url if config.logo else "/static/img/icons/icon-512.png"
        manifest = {
            "name": f"{config.nome_programa} — {config.nome_municipio}",
            "short_name": config.nome_programa,
            "description": config.texto_ajuda_home,
            "lang": "pt-BR",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "theme_color": config.cor_primaria,
            "background_color": "#FFFFFF",
            "icons": [
                {"src": icone, "sizes": "192x192", "type": "image/png"},
                {"src": icone, "sizes": "512x512", "type": "image/png"},
                {"src": icone, "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            ],
        }
        return JsonResponse(manifest, content_type="application/manifest+json")


class PainelInstitucionalView(LoginRequiredMixin, View):
    """Painel do Desenvolvedor (Fase 8 do manual, adiantado a pedido do
    cliente): edita `ConfiguracaoInstitucional` sem tocar em código.

    - Admin DEV / superuser: edita tudo (identidade visual completa).
    - Gestor: edita só o conjunto "capa" da home (banner, título, texto de
      ajuda) — extensão pontual da RBAC da seção 5, decidida pelo cliente.
    """

    template_name = "tenant_config/painel_institucional.html"

    def _somente_capa(self, usuario):
        if usuario.is_superuser or usuario.tipo_perfil == "ADMIN_DEV":
            return False
        if usuario.tipo_perfil == "GESTOR":
            return True
        raise PermissionDenied

    def get(self, request):
        somente_capa = self._somente_capa(request.user)
        config = ConfiguracaoInstitucional.obter()
        form = ConfiguracaoInstitucionalForm(instance=config, somente_capa=somente_capa)
        return render(request, self.template_name, {"form": form, "somente_capa": somente_capa})

    def post(self, request):
        somente_capa = self._somente_capa(request.user)
        config = ConfiguracaoInstitucional.obter()
        form = ConfiguracaoInstitucionalForm(
            request.POST, request.FILES, instance=config, somente_capa=somente_capa)
        # Suporta ser chamado a partir de um modal em outra tela (ex.: o
        # widget "Editar capa" do dashboard da Secretaria) — volta para lá
        # em vez do Painel do Desenvolvedor, que é exclusivo do Admin DEV.
        destino = request.POST.get("next") or "painel_institucional"
        if form.is_valid():
            form.save()
            LogAcesso.objects.create(
                usuario=request.user, recurso="CONFIGURACAO_INSTITUCIONAL",
                detalhe=f"Campos alterados: {', '.join(form.changed_data)}",
            )
            messages.success(request, "Alterações salvas.")
            return redirect(destino)
        if request.POST.get("next"):
            # veio de um modal em outra tela — sem essa página para
            # re-renderizar o form com erro, só avisa e volta.
            messages.error(request, "Não foi possível salvar — confira os campos e tente de novo.")
            return redirect(destino)
        return render(request, self.template_name, {"form": form, "somente_capa": somente_capa})
