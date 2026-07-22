from django.views.generic import TemplateView

from core.mixins import RoleRequiredMixin

PERFIS_SECRETARIA = ("ATENDENTE", "AUDITOR", "GESTOR", "ADMIN_DEV")


class FilaTrabalhoView(RoleRequiredMixin, TemplateView):
    """Backoffice da secretaria — fila real de solicitações chega na Fase 5."""

    template_name = "dashboard/secretaria_fila.html"
    perfis_permitidos = PERFIS_SECRETARIA
