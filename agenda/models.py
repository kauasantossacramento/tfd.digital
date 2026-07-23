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


class Veiculo(models.Model):
    """Veículo cadastrado da frota usada para as viagens de TFD.

    Permite organizar "quem vai em qual carro, em que dia" — várias
    `Viagem` (uma por paciente) compartilhando o mesmo veículo e data
    formam, na prática, a lista de passageiros daquela corrida.
    """

    placa = models.CharField("Placa", max_length=10, unique=True)
    modelo = models.CharField("Modelo", max_length=100, blank=True)
    capacidade = models.PositiveSmallIntegerField(
        "Capacidade (nº de passageiros)", default=4)
    motorista_padrao = models.CharField("Motorista padrão", max_length=150, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Veículo"
        verbose_name_plural = "Veículos"
        ordering = ("placa",)

    def __str__(self):
        return f"{self.placa} — {self.modelo}" if self.modelo else self.placa


class Viagem(models.Model):
    """Agendamento de viagem de uma solicitação aprovada (seção 2.3).

    Model trazido para agora (antes da Fase 6 completa) só para viabilizar
    os KPIs do painel do paciente ("viagens feitas", "próximo TFD
    confirmado") e, nesta rodada, a organização de passageiros por veículo
    pedida pela Secretaria; a tela completa de agendamento (criar a viagem
    pela primeira vez, associando-a a uma solicitação aprovada) continua
    sendo entregue na Fase 6 — por ora isso é feito pelo Django Admin.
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
    veiculo = models.ForeignKey(
        Veiculo, on_delete=models.SET_NULL, null=True, blank=True, related_name="viagens")
    motorista_nome = models.CharField("Nome do motorista", max_length=150, blank=True)
    status_viagem = models.CharField(
        max_length=10, choices=StatusViagem.choices, default=StatusViagem.AGENDADA)

    class Meta:
        verbose_name = "Viagem"
        verbose_name_plural = "Viagens"
        ordering = ("data_viagem", "horario_saida")

    def __str__(self):
        return f"Viagem {self.data_viagem:%d/%m/%Y} — {self.solicitacao.protocolo}"
