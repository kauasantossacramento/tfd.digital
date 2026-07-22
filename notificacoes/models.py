from django.conf import settings
from django.db import models


class Notificacao(models.Model):
    """Notificação in-app ao paciente. Envio por e-mail/SMS/WhatsApp na Fase 6."""

    class Canal(models.TextChoices):
        IN_APP = "IN_APP", "No sistema"
        EMAIL = "EMAIL", "E-mail"
        SMS = "SMS", "SMS"
        WHATSAPP = "WHATSAPP", "WhatsApp"

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificacoes")
    solicitacao = models.ForeignKey(
        "solicitacoes.SolicitacaoTFD", on_delete=models.CASCADE,
        null=True, blank=True, related_name="notificacoes")
    titulo = models.CharField("Título", max_length=200)
    mensagem = models.TextField("Mensagem")
    lida = models.BooleanField(default=False)
    canal = models.CharField(max_length=10, choices=Canal.choices, default=Canal.IN_APP)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-criado_em",)
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"

    def __str__(self):
        return f"{self.titulo} → {self.destinatario}"


class DispositivoPush(models.Model):
    """Token de registro do Firebase Cloud Messaging (FCM) de um dispositivo.

    Um usuário pode ter vários dispositivos (celular + computador, por
    exemplo); cada um guarda seu próprio token. O envio de verdade mora em
    `notificacoes/push.py`, guardado por `settings.FIREBASE_CREDENTIALS_PATH`
    — sem isso configurado, o sistema simplesmente não tenta enviar push.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dispositivos_push")
    token = models.CharField(max_length=255, unique=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Dispositivo (push)"
        verbose_name_plural = "Dispositivos (push)"

    def __str__(self):
        return f"Dispositivo de {self.usuario} (…{self.token[-8:]})"
