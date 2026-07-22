import json
import re

from django.conf import settings

from .models import ConfiguracaoInstitucional


def configuracao_institucional(request):
    """Disponibiliza a identidade do município em todos os templates como `config`."""
    config = ConfiguracaoInstitucional.obter()
    return {"config": config, "whatsapp_secretaria_link": _link_whatsapp(config.telefone_secretaria)}


def _link_whatsapp(telefone):
    """Monta o link wa.me a partir do telefone da Secretaria (seção do
    widget de IA — botão de encaminhar para atendente humano)."""
    digitos = re.sub(r"\D", "", telefone or "")
    if not digitos:
        return ""
    if not digitos.startswith("55"):
        digitos = "55" + digitos
    return f"https://wa.me/{digitos}"


def firebase_web_config(request):
    """Expõe a config Web do Firebase (não-secreta) só quando configurada.

    `firebase_configurado` controla se o botão "Ativar notificações" some
    ou aparece no painel — sem exigir alteração de código por município.
    """
    configurado = bool(settings.FIREBASE_WEB_CONFIG.get("apiKey")) and bool(settings.FIREBASE_VAPID_KEY)
    return {
        "firebase_configurado": configurado,
        "firebase_web_config_json": json.dumps(settings.FIREBASE_WEB_CONFIG),
        "firebase_vapid_key": settings.FIREBASE_VAPID_KEY,
    }
