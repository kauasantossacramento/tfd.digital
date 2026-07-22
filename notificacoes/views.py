import json

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views import View

from .models import DispositivoPush


class RegistrarDispositivoPushView(LoginRequiredMixin, View):
    """Recebe o token FCM obtido pelo navegador (`static/js/push.js`) e
    associa ao usuário logado, para que `notificacoes.push` possa notificar
    esse dispositivo em transições futuras."""

    def post(self, request):
        try:
            dados = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"erro": "Corpo inválido."}, status=400)

        token = (dados.get("token") or "").strip()
        if not token:
            return JsonResponse({"erro": "Token ausente."}, status=400)

        DispositivoPush.objects.update_or_create(
            token=token, defaults={"usuario": request.user},
        )
        return JsonResponse({"ok": True})
