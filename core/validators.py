"""Validadores de documentos brasileiros, reutilizados em todos os apps."""
import re

from django.core.exceptions import ValidationError


def validar_cpf(valor):
    """Valida CPF pelos dígitos verificadores. Aceita com ou sem máscara."""
    cpf = re.sub(r"\D", "", valor or "")
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        raise ValidationError("CPF inválido. Confira os números digitados.")
    for posicao in (9, 10):
        soma = sum(int(cpf[i]) * ((posicao + 1) - i) for i in range(posicao))
        digito = (soma * 10) % 11 % 10
        if digito != int(cpf[posicao]):
            raise ValidationError("CPF inválido. Confira os números digitados.")


def validar_cns(valor):
    """Valida o Cartão Nacional de Saúde (15 dígitos, algoritmo oficial)."""
    cns = re.sub(r"\D", "", valor or "")
    if len(cns) != 15:
        raise ValidationError("O Cartão SUS deve ter 15 números.")
    soma = sum(int(cns[i]) * (15 - i) for i in range(15))
    if soma % 11 != 0:
        raise ValidationError("Número do Cartão SUS inválido. Confira os números digitados.")


def validar_cep(valor):
    cep = re.sub(r"\D", "", valor or "")
    if len(cep) != 8:
        raise ValidationError("CEP inválido. Use o formato 00000-000.")
