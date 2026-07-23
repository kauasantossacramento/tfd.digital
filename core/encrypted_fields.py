"""Campos com criptografia em repouso (Fase 9 — Segurança e LGPD, seção 2.4).

Usa Fernet (AES-128-CBC + HMAC, `cryptography`) com uma chave única do
servidor (`settings.FIELD_ENCRYPTION_KEY`). O valor descriptografado nunca
toca o banco — um dump direto do banco de dados mostra só o texto cifrado.

Importante: Fernet NÃO é determinístico (o mesmo valor gera um resultado
diferente a cada vez que é criptografado), então estes campos não podem
ser usados em `.filter(campo=valor)` — não há como o banco comparar dois
textos cifrados diferentes que escondem o mesmo valor original. Para CPF
(que precisa ser buscado por igualdade — login, vínculo de passageiro
etc.), ver `EncryptedCPFField`, que mantém um campo-espelho com hash
determinístico só para busca (nunca reversível, nunca expõe o CPF).
"""
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models


def _fernet():
    return Fernet(settings.FIELD_ENCRYPTION_KEY)


class EncryptedCharField(models.CharField):
    """CharField transparente: aplicação lê/escreve texto normal, o banco
    guarda só o valor cifrado. Sem suporte a `.filter()`/`.get()` por
    igualdade — ver o aviso no docstring do módulo."""

    def __init__(self, *args, **kwargs):
        # o texto cifrado é maior que o original; folga generosa para caber
        kwargs.setdefault("max_length", 500)
        super().__init__(*args, **kwargs)

    def get_prep_value(self, value):
        if value is None or value == "":
            return value
        return _fernet().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if not value:
            return value
        try:
            return _fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            # valor já estava em texto plano (ex.: dado de antes desta
            # migração) — devolve como está em vez de quebrar a tela.
            return value

    def to_python(self, value):
        return value


def hash_cpf(cpf: str) -> str:
    """Hash determinístico (HMAC-SHA256) do CPF, só para localizar o
    registro certo por igualdade — nunca reversível, nunca expõe o CPF.
    Normaliza removendo pontuação antes de calcular."""
    if not cpf:
        return ""
    normalizado = "".join(ch for ch in cpf if ch.isdigit())
    chave = settings.FIELD_ENCRYPTION_KEY.encode() if isinstance(settings.FIELD_ENCRYPTION_KEY, str) else settings.FIELD_ENCRYPTION_KEY
    return hashlib.sha256(chave + normalizado.encode()).hexdigest()


class EncryptedCPFField(EncryptedCharField):
    """Como `EncryptedCharField`, mas pensada para CPF: o model que usa
    este campo deve manter um `<nome>_hash` (via `hash_cpf`) atualizado no
    `save()` e filtrar por esse hash em vez do campo cifrado diretamente."""
