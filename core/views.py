from django.conf import settings
from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "home.html"


class OfflineView(TemplateView):
    """Tela exibida pelo Service Worker quando não há conexão (seção 3.12)."""

    template_name = "offline.html"


class ServiceWorkerView(TemplateView):
    """
    Serve o sw.js na raiz do site (escopo do Service Worker exige isso).
    Renderizado como template para permitir versionamento de cache no deploy.
    """

    template_name = "sw.js"
    content_type = "application/javascript"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["versao_cache"] = settings.APP_VERSION
        return contexto
