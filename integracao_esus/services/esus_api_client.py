"""Cliente isolado da API do e-SUS APS (Fase 10).

Mesmo padrão *lazy/no-op* já usado para Gemini e Firebase neste projeto:
sem `settings.ESUS_API_URL` configurado, o envio simplesmente não
acontece — nenhum município é obrigado a ligar essa integração. Import
de `requests` é tardio, de propósito, para instâncias sem a integração
nunca dependerem dela na prática.

Isolado em módulo próprio (nunca chamado direto de `views.py`/`tasks.py`
sem passar por `integracao_esus.services.enviar_solicitacao`) para poder
trocar de provedor/protocolo no futuro sem mexer em quem chama.
"""
from django.conf import settings


class EsusNaoConfigurado(Exception):
    """Município não configurou ESUS_API_URL/ESUS_API_TOKEN."""


class EsusIndisponivel(Exception):
    """Erro de rede/timeout/HTTP — candidato a nova tentativa com backoff."""


def enviar_payload(payload: dict) -> dict:
    """Envia o payload LEDI APS ao e-SUS. Retorna a resposta decodificada
    em JSON. Levanta `EsusNaoConfigurado` (não tenta de novo — é uma
    configuração ausente, não uma falha transitória) ou `EsusIndisponivel`
    (rede/timeout/erro HTTP — a tarefa Celery decide sobre reagendar)."""
    if not settings.ESUS_API_URL or not settings.ESUS_API_TOKEN:
        raise EsusNaoConfigurado(
            "ESUS_API_URL/ESUS_API_TOKEN não configurados para esta instância.")

    import requests

    try:
        resposta = requests.post(
            settings.ESUS_API_URL,
            json=payload,
            headers={"Authorization": f"Bearer {settings.ESUS_API_TOKEN}"},
            timeout=15,
        )
        resposta.raise_for_status()
        return resposta.json()
    except requests.RequestException as erro:
        raise EsusIndisponivel(str(erro)) from erro
