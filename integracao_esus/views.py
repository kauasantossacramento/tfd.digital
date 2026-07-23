from django.db.models import Count
from django.views.generic import ListView

from core.mixins import RoleRequiredMixin

from .models import LogIntegracao


class PainelSaudeEsusView(RoleRequiredMixin, ListView):
    """Painel de saúde da integração e-SUS (Fase 10) — visível só ao
    Admin DEV: quantos envios estão pendentes/com sucesso/falhando, e o
    histórico de tentativas de cada um."""

    perfis_permitidos = ("ADMIN_DEV",)
    template_name = "integracao_esus/painel_saude.html"
    context_object_name = "logs"
    paginate_by = 30

    def get_queryset(self):
        return LogIntegracao.objects.select_related("solicitacao").order_by("-atualizado_em")

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contagens = {
            item["status"]: item["total"]
            for item in LogIntegracao.objects.values("status").annotate(total=Count("id"))
        }
        contexto["contagens"] = {
            status.value: contagens.get(status.value, 0) for status in LogIntegracao.Status
        }
        return contexto
