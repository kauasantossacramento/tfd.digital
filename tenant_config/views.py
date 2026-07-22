from django.http import JsonResponse
from django.views import View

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
