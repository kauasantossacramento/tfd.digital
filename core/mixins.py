"""Mixins de controle de acesso (RBAC) — usados a partir da Fase 1."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class RoleRequiredMixin(LoginRequiredMixin):
    """
    Restringe a view a determinados perfis (`Usuario.tipo_perfil`).

    Uso: `class FilaView(RoleRequiredMixin, ListView): perfis_permitidos = ("ATENDENTE", "GESTOR")`
    """

    perfis_permitidos: tuple = ()

    def dispatch(self, request, *args, **kwargs):
        # Admin DEV (KS TEC) acessa todas as telas, inclusive as de perfis
        # internos da Secretaria — nunca é bloqueado por RBAC.
        if request.user.is_authenticated and self.perfis_permitidos and not request.user.is_superuser:
            if request.user.tipo_perfil not in self.perfis_permitidos:
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
