from django.db import models


class UnidadeReferencia(models.Model):
    """Unidade de saúde de destino do TFD (hospital/clínica de referência)."""

    nome = models.CharField("Nome", max_length=200)
    cidade = models.CharField("Cidade", max_length=120)
    endereco = models.CharField("Endereço", max_length=255, blank=True)
    telefone = models.CharField("Telefone", max_length=20, blank=True)

    class Meta:
        verbose_name = "Unidade de Referência"
        verbose_name_plural = "Unidades de Referência"

    def __str__(self):
        return f"{self.nome} — {self.cidade}"


class Viagem(models.Model):
    """Agendamento de viagem de uma solicitação aprovada (seção 2.3).

    Model trazido para agora (antes da Fase 6 completa) só para viabilizar
    os KPIs do painel do paciente ("viagens feitas", "próximo TFD
    confirmado"); a tela de agendamento da Secretaria continua sendo
    entregue na Fase 6.
    """

    class StatusViagem(models.TextChoices):
        AGENDADA = "AGENDADA", "Agendada"
        REALIZADA = "REALIZADA", "Realizada"
        REMARCADA = "REMARCADA", "Remarcada"
        CANCELADA = "CANCELADA", "Cancelada"

    solicitacao = models.OneToOneField(
        "solicitacoes.SolicitacaoTFD", on_delete=models.CASCADE, related_name="viagem")
    data_viagem = models.DateField("Data da viagem")
    horario_saida = models.TimeField("Horário de saída")
    local_embarque = models.CharField("Local de embarque", max_length=255)
    veiculo = models.CharField("Veículo", max_length=100, blank=True)
    motorista_nome = models.CharField("Nome do motorista", max_length=150, blank=True)
    status_viagem = models.CharField(
        max_length=10, choices=StatusViagem.choices, default=StatusViagem.AGENDADA)

    class Meta:
        verbose_name = "Viagem"
        verbose_name_plural = "Viagens"
        ordering = ("data_viagem", "horario_saida")

    def __str__(self):
        return f"Viagem {self.data_viagem:%d/%m/%Y} — {self.solicitacao.protocolo}"
