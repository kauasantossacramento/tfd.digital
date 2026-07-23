"""Inlina o sprite SVG de ícones de documentos no base.html (seção 3.11).

O sprite mora em static/icons/documentos/sprite.svg (fonte única). Inlinar o
conteúdo no HTML garante que `<use href="#icon-...">` funcione em qualquer
navegador sem requisição extra — importante para conexões ruins.
"""
from functools import lru_cache

from django import template
from django.contrib.staticfiles.finders import find
from django.utils.safestring import mark_safe

register = template.Library()


@lru_cache(maxsize=1)
def _carregar_sprite():
    caminho = find("icons/documentos/sprite.svg")
    if not caminho:
        return ""
    with open(caminho, encoding="utf-8") as arquivo:
        return arquivo.read()


@register.simple_tag
def sprite_icones():
    return mark_safe(_carregar_sprite())


@register.filter
def indice(lista, posicao):
    """Acessa `lista[posicao]` em templates (ex.: parear ícones e nomes de etapas)."""
    try:
        return lista[posicao]
    except (IndexError, TypeError, KeyError):
        return ""


@register.filter
def obter(dicionario, chave):
    """Acessa `dicionario[chave]` em templates (ex.: viagens de um dia no calendário)."""
    try:
        return dicionario.get(chave, [])
    except (AttributeError, TypeError):
        return []
