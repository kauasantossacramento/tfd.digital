from django.shortcuts import redirect
from django.urls import reverse


class AceiteLGPDMiddleware:
    """Bloqueia navegação de usuário autenticado que ainda não aceitou os
    termos LGPD (seção 2.4) — o aceite não pode ser pulado."""

    PREFIXOS_LIVRES = ("/static/", "/media/", "/admin/")
    NOMES_LIVRES = ("aceite_lgpd", "sair", "service_worker", "pwa_manifest", "offline")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if (
            usuario is not None
            and usuario.is_authenticated
            and not usuario.is_superuser
            and usuario.aceite_termos_lgpd_em is None
            and not request.path.startswith(self.PREFIXOS_LIVRES)
            and request.path not in [reverse(nome) for nome in self.NOMES_LIVRES]
        ):
            return redirect("aceite_lgpd")
        return self.get_response(request)
