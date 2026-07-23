from django.contrib.auth.models import AbstractUser
from django.db import models

from core.encrypted_fields import EncryptedCPFField, hash_cpf


class Usuario(AbstractUser):
    """
    Usuário do sistema (todos os perfis).

    Criado já na Fase 0 porque AUTH_USER_MODEL precisa existir antes da
    primeira migração; telas de login/cadastro chegam na Fase 1.
    """

    class TipoPerfil(models.TextChoices):
        PACIENTE = "PACIENTE", "Paciente"
        ATENDENTE = "ATENDENTE", "Atendente TFD"
        AUDITOR = "AUDITOR", "Médico Auditor"
        GESTOR = "GESTOR", "Gestor da Secretaria"
        MOTORISTA = "MOTORISTA", "Motorista"
        ADMIN_DEV = "ADMIN_DEV", "Administrador DEV (KS TEC)"

    # CPF fica cifrado em repouso (Fase 9) — o banco nunca guarda o número
    # em texto plano. Como a criptografia não é determinística, buscas por
    # igualdade (verificação de conta existente etc.) usam `cpf_hash`
    # (HMAC-SHA256, nunca reversível) em vez do campo `cpf` diretamente —
    # ver `core/encrypted_fields.py::hash_cpf`.
    cpf = EncryptedCPFField("CPF", null=True, blank=True)
    cpf_hash = models.CharField(max_length=64, null=True, blank=True, unique=True, editable=False)
    telefone = models.CharField("Telefone", max_length=20, blank=True)
    tipo_perfil = models.CharField(
        "Tipo de perfil", max_length=20,
        choices=TipoPerfil.choices, default=TipoPerfil.PACIENTE,
    )
    primeiro_acesso = models.BooleanField("Primeiro acesso", default=True)
    aceite_termos_lgpd_em = models.DateTimeField("Aceite dos termos LGPD em", null=True, blank=True)

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"

    def __str__(self):
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        self.cpf_hash = hash_cpf(self.cpf) if self.cpf else None
        super().save(*args, **kwargs)
