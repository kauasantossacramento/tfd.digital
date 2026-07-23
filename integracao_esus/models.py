from django.db import models


class LogIntegracao(models.Model):
    """Histórico de tentativas de envio ao e-SUS APS (Fase 10).

    Cada solicitação encaminhada gera UMA linha, atualizada a cada
    tentativa — nunca cria uma linha nova por retry, para o histórico de
    tentativas ficar visível num só lugar (critério de aceite do manual).
    """

    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente de envio"
        SUCESSO = "SUCESSO", "Enviado com sucesso"
        FALHA = "FALHA", "Falhou (aguardando nova tentativa)"
        ESGOTADO = "ESGOTADO", "Esgotou as tentativas automáticas"

    solicitacao = models.ForeignKey(
        "solicitacoes.SolicitacaoTFD", on_delete=models.CASCADE, related_name="logs_esus")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    tentativas = models.PositiveSmallIntegerField(default=0)
    payload_enviado = models.JSONField(null=True, blank=True)
    resposta_recebida = models.TextField(blank=True)
    ultimo_erro = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Log de Integração e-SUS"
        verbose_name_plural = "Logs de Integração e-SUS"
        ordering = ("-atualizado_em",)

    def __str__(self):
        return f"{self.solicitacao.protocolo} — {self.get_status_display()} ({self.tentativas}x)"
