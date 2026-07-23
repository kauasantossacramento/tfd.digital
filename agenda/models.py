from django.conf import settings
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


class Motorista(models.Model):
    """Motorista da frota — associado a cada viagem individualmente, nunca
    fixo por veículo (o mesmo motorista pode dirigir carros diferentes em
    viagens diferentes no mesmo dia)."""

    nome = models.CharField("Nome completo", max_length=150)
    telefone = models.CharField("Telefone", max_length=20, blank=True)
    cnh = models.CharField("CNH", max_length=20, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Motorista"
        verbose_name_plural = "Motoristas"
        ordering = ("nome",)

    def __str__(self):
        return self.nome


class Veiculo(models.Model):
    """Veículo cadastrado da frota usada para as viagens de TFD."""

    placa = models.CharField("Placa", max_length=10, unique=True)
    modelo = models.CharField("Modelo", max_length=100, blank=True)
    capacidade = models.PositiveSmallIntegerField(
        "Capacidade (nº de passageiros)", default=4)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Veículo"
        verbose_name_plural = "Veículos"
        ordering = ("placa",)

    def __str__(self):
        return f"{self.placa} — {self.modelo}" if self.modelo else self.placa


class Itinerario(models.Model):
    """Rota nomeada e reaproveitável (seção "Secretaria: itinerários").

    Serve só como modelo/atalho ao criar uma viagem — os campos de partida
    e paradas de cada viagem continuam editáveis por viagem ("preenchidos
    no ato"), só vêm pré-preenchidos daqui quando um itinerário é escolhido.
    """

    nome = models.CharField("Nome do itinerário", max_length=150)
    ponto_partida_padrao = models.CharField("Ponto de partida padrão", max_length=255, blank=True)
    paradas_padrao = models.TextField("Paradas padrão (uma por linha)", blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Itinerário"
        verbose_name_plural = "Itinerários"
        ordering = ("nome",)

    def __str__(self):
        return self.nome


class SerieViagemRecorrente(models.Model):
    """Uma viagem que se repete num dia da semana fixo — gera as
    `ViagemProgramada` (ocorrências) automaticamente (ver `agenda.services`).

    Editar a série muda só as ocorrências futuras ainda não geradas;
    "Aplicar a todas as futuras" (ação explícita) propaga para as já
    geradas que não tenham sido personalizadas individualmente.
    """

    class DiaSemana(models.IntegerChoices):
        SEGUNDA = 0, "Segunda-feira"
        TERCA = 1, "Terça-feira"
        QUARTA = 2, "Quarta-feira"
        QUINTA = 3, "Quinta-feira"
        SEXTA = 4, "Sexta-feira"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    nome = models.CharField("Nome da série", max_length=150)
    itinerario = models.ForeignKey(
        Itinerario, on_delete=models.SET_NULL, null=True, blank=True, related_name="series")
    veiculo = models.ForeignKey(Veiculo, on_delete=models.PROTECT, related_name="series_recorrentes")
    motorista = models.ForeignKey(Motorista, on_delete=models.PROTECT, related_name="series_recorrentes")
    dia_semana = models.IntegerField("Dia da semana", choices=DiaSemana.choices)
    horario_saida = models.TimeField("Horário de saída")
    local_embarque = models.CharField("Local de embarque", max_length=255)
    previsao_retorno = models.TimeField("Previsão de retorno", null=True, blank=True)
    data_inicio = models.DateField("Início da recorrência")
    data_fim = models.DateField("Fim da recorrência (opcional)", null=True, blank=True)
    ativo = models.BooleanField(default=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Série de Viagem Recorrente"
        verbose_name_plural = "Séries de Viagem Recorrente"
        ordering = ("nome",)

    def __str__(self):
        return f"{self.nome} ({self.get_dia_semana_display()})"


class ViagemProgramada(models.Model):
    """Uma viagem de verdade: um veículo + um motorista saindo numa
    data/horário, levando vários pacientes (seus assentos ficam em
    `PassageiroViagem`). As vagas nunca ficam num campo solto — são
    sempre calculadas a partir da capacidade do veículo."""

    class Status(models.TextChoices):
        AGENDADA = "AGENDADA", "Agendada"
        REALIZADA = "REALIZADA", "Realizada"
        CANCELADA = "CANCELADA", "Cancelada"

    veiculo = models.ForeignKey(Veiculo, on_delete=models.PROTECT, related_name="viagens_programadas")
    motorista = models.ForeignKey(Motorista, on_delete=models.PROTECT, related_name="viagens_programadas")
    data = models.DateField("Data da viagem")
    horario_saida = models.TimeField("Horário de saída")
    local_embarque = models.CharField("Local de embarque", max_length=255)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.AGENDADA)

    itinerario = models.ForeignKey(
        Itinerario, on_delete=models.SET_NULL, null=True, blank=True, related_name="viagens")
    paradas = models.TextField("Paradas (uma por linha)", blank=True)
    previsao_retorno = models.TimeField("Previsão de retorno", null=True, blank=True)

    serie = models.ForeignKey(
        SerieViagemRecorrente, on_delete=models.SET_NULL, null=True, blank=True, related_name="ocorrencias")
    personalizada = models.BooleanField(
        default=False,
        help_text="Marca automaticamente quando esta ocorrência é editada individualmente — "
                  "impede que uma propagação da série sobrescreva a mudança.",
    )
    lembrete_enviado = models.BooleanField(
        default=False,
        help_text="Marca quando o lembrete D-1 já foi enviado — evita notificar duas vezes "
                  "se a tarefa diária rodar mais de uma vez no mesmo dia.",
    )

    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Viagem Programada"
        verbose_name_plural = "Viagens Programadas"
        ordering = ("data", "horario_saida")

    def __str__(self):
        return f"{self.data:%d/%m/%Y} {self.horario_saida:%H:%M} — {self.veiculo.placa}"

    @property
    def vagas_ocupadas(self):
        return self.passageiros.count()

    @property
    def vagas_disponiveis(self):
        return max(self.veiculo.capacidade - self.vagas_ocupadas, 0)

    @property
    def lotada(self):
        return self.vagas_disponiveis <= 0

    @property
    def lista_paradas(self):
        return [linha.strip() for linha in self.paradas.splitlines() if linha.strip()]


class RecorrenciaTransporte(models.Model):
    """Um paciente que precisa viajar toda semana pela mesma série — é
    adicionado automaticamente a cada nova ocorrência gerada dessa série
    (respeitando vagas; ver `agenda.services.gerar_ocorrencias_recorrentes`)."""

    paciente = models.ForeignKey(
        "pacientes.Paciente", on_delete=models.CASCADE, related_name="recorrencias_transporte")
    serie = models.ForeignKey(
        SerieViagemRecorrente, on_delete=models.CASCADE, related_name="pacientes_recorrentes")
    ativo = models.BooleanField(default=True)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Recorrência de Transporte"
        verbose_name_plural = "Recorrências de Transporte"
        unique_together = ("paciente", "serie")

    def __str__(self):
        return f"{self.paciente.nome_completo} — {self.serie.nome}"


class PassageiroViagem(models.Model):
    """Um assento reservado numa `ViagemProgramada`.

    Vem de uma `SolicitacaoTFD` aprovada (`solicitacao` preenchido) ou de
    um cadastro manual da Secretaria — alguém que foi até o balcão pedir
    uma vaga sem ainda ter (ou sem o atendente ter buscado) uma
    solicitação no sistema (`nome_manual`/`cpf_manual`). Quando existe
    conta correspondente àquele CPF — na hora ou futuramente, ao criar a
    conta — `paciente` é preenchido (ver `agenda.services`).
    """

    viagem_programada = models.ForeignKey(
        ViagemProgramada, on_delete=models.CASCADE, related_name="passageiros")
    solicitacao = models.OneToOneField(
        "solicitacoes.SolicitacaoTFD", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="passageiro_viagem")
    paciente = models.ForeignKey(
        "pacientes.Paciente", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="passagens_viagem")
    nome_manual = models.CharField("Nome (cadastro manual)", max_length=200, blank=True)
    cpf_manual = models.CharField("CPF (cadastro manual)", max_length=11, blank=True)
    telefone_manual = models.CharField("Telefone (cadastro manual)", max_length=20, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Passageiro da Viagem"
        verbose_name_plural = "Passageiros da Viagem"
        ordering = ("criado_em",)

    def __str__(self):
        return self.nome_exibicao

    @property
    def nome_exibicao(self):
        if self.solicitacao_id:
            return self.solicitacao.paciente.nome_completo
        if self.paciente_id:
            return self.paciente.nome_completo
        return self.nome_manual or "Passageiro"

    @property
    def cpf_exibicao(self):
        if self.solicitacao_id:
            return self.solicitacao.paciente.cpf
        if self.paciente_id:
            return self.paciente.cpf
        return self.cpf_manual

    @property
    def telefone_exibicao(self):
        if self.solicitacao_id:
            return self.solicitacao.paciente.telefone_contato
        if self.paciente_id:
            return self.paciente.telefone_contato
        return self.telefone_manual
