import json

from django.http import JsonResponse
from django.views import View

from tenant_config.models import ConfiguracaoInstitucional

from . import services


class AssistenteChatView(View):
    """Endpoint do widget de IA (seção 3.9). Aberto a anônimos e
    autenticados — o assistente fica disponível em 100% das telas."""

    def post(self, request):
        try:
            dados = json.loads(request.body or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"erro": "Corpo inválido."}, status=400)

        pergunta = (dados.get("pergunta") or "").strip()
        if not pergunta:
            return JsonResponse({"erro": "Digite uma pergunta."}, status=400)
        if dados.get("pedir_atendente"):
            return JsonResponse({"resposta": "", "precisa_atendente": True})

        config = ConfiguracaoInstitucional.obter()
        resultado = services.perguntar(pergunta, config)
        return JsonResponse(resultado)
