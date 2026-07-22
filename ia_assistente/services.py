"""Cliente do assistente de IA (seção 3.9 do manual — MVP da Fase 7).

Usa o `google-genai` (SDK atual; o pacote antigo `google-generativeai` foi
descontinuado pela Google). Chave lida só no backend
(`settings.GEMINI_API_KEY`), nunca exposta ao frontend.

Sem chave configurada, `perguntar` devolve a mensagem padrão de fallback
com o marcador de atendente — o widget nunca quebra, só direciona ao
WhatsApp da Secretaria.
"""
import logging

from django.conf import settings

from .prompts import MARCADOR_ATENDENTE, MENSAGEM_SEM_IA_CONFIGURADA, SYSTEM_PROMPT

logger = logging.getLogger("ia_assistente")


def perguntar(pergunta: str, config_institucional) -> dict:
    """Retorna {"resposta": str, "precisa_atendente": bool}."""
    if not settings.GEMINI_API_KEY:
        return _resposta(MENSAGEM_SEM_IA_CONFIGURADA)

    try:
        from google import genai
        from google.genai import types

        cliente = genai.Client(api_key=settings.GEMINI_API_KEY)
        instrucao = SYSTEM_PROMPT.format(
            nome_programa=config_institucional.nome_programa,
            nome_municipio=config_institucional.nome_municipio,
        )
        resposta = cliente.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=pergunta,
            config=types.GenerateContentConfig(system_instruction=instrucao),
        )
        texto = (resposta.text or "").strip()
        if not texto:
            return _resposta(MENSAGEM_SEM_IA_CONFIGURADA)
        return _resposta(texto)
    except Exception:
        logger.exception("Falha ao consultar o assistente de IA.")
        return _resposta(MENSAGEM_SEM_IA_CONFIGURADA)


def _resposta(texto: str) -> dict:
    precisa_atendente = MARCADOR_ATENDENTE in texto
    texto_limpo = texto.replace(MARCADOR_ATENDENTE, "").strip()
    return {"resposta": texto_limpo, "precisa_atendente": precisa_atendente}
