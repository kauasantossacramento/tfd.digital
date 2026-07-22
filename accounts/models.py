from django.contrib.auth.models import AbstractUser
from django.db import models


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

    cpf = models.CharField("CPF", max_length=14, unique=True, null=True, blank=True)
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
