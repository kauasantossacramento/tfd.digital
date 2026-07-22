"""Bloqueio progressivo de tentativas de login (seção 2.4 do manual).

Guarda contadores no cache por IP+identificador. Após LIMITE_TENTATIVAS
falhas, bloqueia por um tempo que dobra a cada falha extra.
"""
import math

from django.core.cache import cache

LIMITE_TENTATIVAS = 5
JANELA_SEGUNDOS = 60 * 15
BLOQUEIO_BASE_SEGUNDOS = 60 * 2
BLOQUEIO_MAXIMO_SEGUNDOS = 60 * 60


def _chave(request, username):
    ip = request.META.get("REMOTE_ADDR", "?") if request else "?"
    return f"login-falhas:{ip}:{(username or '').strip().lower()}"


def registrar_falha(request, username):
    chave = _chave(request, username)
    falhas = cache.get(chave, 0) + 1
    cache.set(chave, falhas, JANELA_SEGUNDOS)
    return falhas


def limpar_falhas(request, username):
    cache.delete(_chave(request, username))


def minutos_restantes_bloqueio(request, username):
    """Retorna minutos de espera se bloqueado, senão 0."""
    falhas = cache.get(_chave(request, username), 0)
    if falhas < LIMITE_TENTATIVAS:
        return 0
    excedente = falhas - LIMITE_TENTATIVAS
    segundos = min(BLOQUEIO_BASE_SEGUNDOS * (2 ** excedente), BLOQUEIO_MAXIMO_SEGUNDOS)
    return math.ceil(segundos / 60)
