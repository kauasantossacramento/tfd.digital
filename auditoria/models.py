from django.conf import settings
from django.db import models


class LogAcesso(models.Model):
    """Trilha de acesso a dados sensíveis de saúde (regra 4.5 / seção 2.4).

    Registro imutável: criado pelo sistema, nunca editado ou apagado pela
    aplicação. A Fase 9 amplia a cobertura (LGPD completa).
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="acessos_registrados")
    solicitacao = models.ForeignKey(
        "solicitacoes.SolicitacaoTFD", on_delete=models.PROTECT,
        null=True, blank=True, related_name="acessos")
    recurso = models.CharField("O que foi acessado", max_length=120)
    detalhe = models.CharField(max_length=255, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Log de Acesso"
        verbose_name_plural = "Logs de Acesso"
        ordering = ("-criado_em",)

    def __str__(self):
        return f"{self.usuario} → {self.recurso} em {self.criado_em:%d/%m/%Y %H:%M}"


class ConsentimentoLGPD(models.Model):
    """Registro do aceite dos termos (versão, data/hora) — complementa
    `Usuario.aceite_termos_lgpd_em` guardando histórico por versão do termo."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consentimentos")
    versao_termo = models.CharField(max_length=20, default="1.0")
    aceito_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Consentimento LGPD"
        verbose_name_plural = "Consentimentos LGPD"

    def __str__(self):
        return f"{self.usuario} — termo {self.versao_termo}"
