from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class TipoTratamento(models.Model):
    nome = models.CharField("Nome", max_length=120)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Tipo de Tratamento"
        verbose_name_plural = "Tipos de Tratamento"
        ordering = ("nome",)

    def __str__(self):
        return self.nome


class Especialidade(models.Model):
    nome = models.CharField("Nome", max_length=120)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Especialidade"
        verbose_name_plural = "Especialidades"
        ordering = ("nome",)

    def __str__(self):
        return self.nome


class SolicitacaoTFD(models.Model):
    """Entidade central do sistema (seção 2.3).

    IMPORTANTE: `status` nunca é alterado diretamente — toda transição passa
    por `solicitacoes.services` (máquina de estados validada, seção 2.3).
    """

    class Status(models.TextChoices):
        RASCUNHO = "RASCUNHO", "Rascunho"
        AGUARDANDO_ANALISE = "AGUARDANDO_ANALISE", "Aguardando análise"
        EM_ANALISE = "EM_ANALISE", "Em análise"
        DOCUMENTACAO_PENDENTE = "DOCUMENTACAO_PENDENTE", "Documentação pendente"
        APROVADO = "APROVADO", "Aprovado"
        AGENDADO = "AGENDADO", "Agendado"
        CONCLUIDO = "CONCLUIDO", "Concluído"
        NEGADO = "NEGADO", "Negado"
        CANCELADO = "CANCELADO", "Cancelado"

    # Tradução amigável obrigatória nas telas do paciente (princípio 3.1.2)
    STATUS_PACIENTE = {
        Status.RASCUNHO: "Você ainda não enviou este pedido.",
        Status.AGUARDANDO_ANALISE: "Seu pedido chegou à Secretaria e está na fila para análise.",
        Status.EM_ANALISE: "Seu pedido está sendo avaliado pela equipe médica.",
        Status.DOCUMENTACAO_PENDENTE: "Falta um documento. Veja o que precisa reenviar.",
        Status.APROVADO: "Seu pedido foi aprovado! Agora a Secretaria vai agendar sua viagem.",
        Status.AGENDADO: "Sua viagem está marcada. Veja a data e o local de saída.",
        Status.CONCLUIDO: "Este atendimento foi concluído.",
        Status.NEGADO: "Seu pedido não pôde ser aprovado. Veja o motivo.",
        Status.CANCELADO: "Este pedido foi cancelado.",
    }

    protocolo = models.CharField(max_length=20, unique=True, blank=True)
    paciente = models.ForeignKey(
        "pacientes.Paciente", on_delete=models.PROTECT, related_name="solicitacoes")
    especialidade = models.ForeignKey(
        Especialidade, on_delete=models.PROTECT, null=True, blank=True)
    tipo_tratamento = models.ForeignKey(
        TipoTratamento, on_delete=models.PROTECT, null=True, blank=True)
    cidade_origem = models.CharField(max_length=120, blank=True)
    cidade_destino = models.CharField(
        max_length=120, blank=True,
        help_text="Vazio = paciente não sabe; a secretaria define.")
    unidade_referencia = models.ForeignKey(
        "agenda.UnidadeReferencia", on_delete=models.SET_NULL, null=True, blank=True)
    necessita_acompanhante = models.BooleanField(default=False)
    justificativa_acompanhante = models.TextField(blank=True)
    status = models.CharField(
        max_length=25, choices=Status.choices, default=Status.RASCUNHO, db_index=True)
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_ultima_atualizacao = models.DateTimeField(auto_now=True)
    responsavel_analise = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="solicitacoes_em_analise")
    motivo_negativa = models.TextField(blank=True)
    pendencia_descricao = models.TextField(blank=True)
    observacoes_internas = models.TextField(blank=True)  # nunca exibir ao paciente

    rascunho_etapa = models.PositiveSmallIntegerField(default=1)  # wizard (seção 3.6)

    class Meta:
        verbose_name = "Solicitação de TFD"
        verbose_name_plural = "Solicitações de TFD"
        ordering = ("-data_criacao",)

    def __str__(self):
        return self.protocolo or f"Rascunho #{self.pk}"

    @property
    def status_amigavel(self):
        return self.STATUS_PACIENTE.get(self.status, self.get_status_display())

    def save(self, *args, **kwargs):
        if not self.protocolo:
            self.protocolo = self._gerar_protocolo()
        super().save(*args, **kwargs)

    @classmethod
    def _gerar_protocolo(cls):
        """Protocolo único sequencial por ano: TFD-2026-000123."""
        ano = timezone.now().year
        prefixo = f"TFD-{ano}-"
        with transaction.atomic():
            ultimo = (
                cls.objects.select_for_update()
                .filter(protocolo__startswith=prefixo)
                .order_by("-protocolo")
                .values_list("protocolo", flat=True)
                .first()
            )
            sequencia = int(ultimo.rsplit("-", 1)[-1]) + 1 if ultimo else 1
        return f"{prefixo}{sequencia:06d}"


def _validar_upload(arquivo):
    from django.core.exceptions import ValidationError
    extensao = (arquivo.name.rsplit(".", 1)[-1] or "").lower()
    if extensao not in ("pdf", "jpg", "jpeg", "png"):
        raise ValidationError("Envie um arquivo PDF ou uma foto (JPG/PNG).")
    limite_mb = getattr(settings, "UPLOAD_TAMANHO_MAXIMO_MB", 10)
    if arquivo.size > limite_mb * 1024 * 1024:
        raise ValidationError(f"O arquivo é muito grande. O limite é {limite_mb} MB.")


class LaudoMedico(models.Model):
    solicitacao = models.OneToOneField(
        SolicitacaoTFD, on_delete=models.CASCADE, related_name="laudo")
    arquivo_pdf = models.FileField(
        "Arquivo do laudo", upload_to="laudos/", validators=[_validar_upload])
    nome_medico_assistente = models.CharField("Médico assistente", max_length=200)
    crm_medico = models.CharField("CRM", max_length=20)
    unidade_saude_origem = models.CharField("Unidade de saúde de origem", max_length=200)
    cid10 = models.CharField("CID-10", max_length=10, blank=True)
    justificativa_tecnica = models.TextField("Justificativa técnica", blank=True)
    data_emissao = models.DateField("Data de emissão")

    class Meta:
        verbose_name = "Laudo Médico"
        verbose_name_plural = "Laudos Médicos"

    def __str__(self):
        return f"Laudo — {self.solicitacao}"


class DocumentoAnexo(models.Model):
    class Tipo(models.TextChoices):
        CNS = "CNS", "Cartão SUS"
        RG = "RG", "Identidade"
        CPF = "CPF", "CPF"
        COMPROVANTE_RESIDENCIA = "COMPROVANTE_RESIDENCIA", "Comprovante de residência"
        EXAME = "EXAME", "Exame"
        LAUDO = "LAUDO", "Laudo"
        OUTRO = "OUTRO", "Outro"

    class StatusValidacao(models.TextChoices):
        PENDENTE = "PENDENTE", "Aguardando validação"
        VALIDO = "VALIDO", "Válido"
        REJEITADO = "REJEITADO", "Rejeitado"

    solicitacao = models.ForeignKey(
        SolicitacaoTFD, on_delete=models.CASCADE, related_name="documentos")
    tipo_documento = models.CharField(max_length=30, choices=Tipo.choices)
    arquivo = models.FileField(upload_to="documentos/", validators=[_validar_upload])
    enviado_em = models.DateTimeField(auto_now_add=True)
    status_validacao = models.CharField(
        max_length=10, choices=StatusValidacao.choices, default=StatusValidacao.PENDENTE)
    motivo_rejeicao = models.TextField(blank=True)

    class Meta:
        verbose_name = "Documento Anexo"
        verbose_name_plural = "Documentos Anexos"
        ordering = ("-enviado_em",)

    def __str__(self):
        return f"{self.get_tipo_documento_display()} — {self.solicitacao}"


class HistoricoSolicitacao(models.Model):
    """Timeline auditável, somente leitura para o paciente (seção 2.3)."""

    solicitacao = models.ForeignKey(
        SolicitacaoTFD, on_delete=models.CASCADE, related_name="historico")
    status_anterior = models.CharField(max_length=25, blank=True)
    status_novo = models.CharField(max_length=25)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    descricao = models.TextField()  # linguagem simples, voltada ao paciente
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Histórico da Solicitação"
        verbose_name_plural = "Histórico das Solicitações"
        ordering = ("criado_em",)

    def __str__(self):
        return f"{self.solicitacao} — {self.status_anterior} → {self.status_novo}"
