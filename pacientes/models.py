from datetime import date

from django.conf import settings
from django.db import models

from core.encrypted_fields import EncryptedCharField, EncryptedCPFField, hash_cpf
from core.validators import validar_cns, validar_cpf

IDADE_IDOSO = 60


class Paciente(models.Model):
    """Cadastro completo do cidadão, preenchido pelo wizard de 5 etapas (seção 3.5)."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="paciente")
    nome_completo = models.CharField("Nome completo", max_length=200, blank=True)
    data_nascimento = models.DateField("Data de nascimento", null=True, blank=True)
    # CPF/CNS/RG cifrados em repouso (Fase 9, seção 2.4) — ver
    # core/encrypted_fields.py. cpf_hash existe só para localizar o
    # registro por igualdade (agenda.services.adicionar_passageiro_manual
    # etc.), nunca reversível.
    cpf = EncryptedCPFField("CPF", blank=True, validators=[validar_cpf])
    cpf_hash = models.CharField(max_length=64, null=True, blank=True, db_index=True, editable=False)
    nome_mae = models.CharField("Nome da mãe", max_length=200, blank=True)
    cartao_sus = EncryptedCharField("Cartão SUS (CNS)", blank=True, validators=[validar_cns])
    rg = EncryptedCharField("RG", blank=True)
    orgao_emissor = models.CharField("Órgão emissor", max_length=20, blank=True)

    cep = models.CharField("CEP", max_length=9, blank=True)
    logradouro = models.CharField("Rua/Avenida", max_length=200, blank=True)
    numero = models.CharField("Número", max_length=20, blank=True)
    bairro = models.CharField("Bairro", max_length=120, blank=True)
    cidade = models.CharField("Cidade", max_length=120, blank=True)
    uf = models.CharField("UF", max_length=2, blank=True)

    telefone_contato = models.CharField("Telefone principal", max_length=20, blank=True)
    telefone_alternativo = models.CharField("Telefone alternativo", max_length=20, blank=True)

    eh_pcd = models.BooleanField("Pessoa com deficiência", default=False)
    responsavel_legal = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="pacientes_sob_responsabilidade",
        verbose_name="Responsável legal",
    )

    # uploads da Etapa 4 (arquivos não cabem no rascunho JSON, ver wizard.py)
    documento_identidade = models.FileField(
        "RG/CNH ou Certidão", upload_to="pacientes/identidade/", blank=True, null=True)
    comprovante_residencia = models.FileField(
        "Comprovante de residência", upload_to="pacientes/residencia/", blank=True, null=True)

    cadastro_completo = models.BooleanField(default=False)
    rascunho_wizard_step = models.PositiveSmallIntegerField(default=1)
    rascunho_wizard_dados = models.JSONField(default=dict, blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Paciente"
        verbose_name_plural = "Pacientes"

    def __str__(self):
        return self.nome_completo or f"Paciente #{self.pk}"

    def save(self, *args, **kwargs):
        self.cpf_hash = hash_cpf(self.cpf) if self.cpf else None
        super().save(*args, **kwargs)

    @property
    def idade(self):
        if not self.data_nascimento:
            return None
        hoje = date.today()
        return hoje.year - self.data_nascimento.year - (
            (hoje.month, hoje.day) < (self.data_nascimento.month, self.data_nascimento.day)
        )

    @property
    def eh_idoso(self):
        idade = self.idade
        return idade is not None and idade >= IDADE_IDOSO

    @property
    def eh_menor(self):
        idade = self.idade
        return idade is not None and idade < 18

    @property
    def acompanhante_obrigatorio(self):
        """Regra 4.2 do manual: idoso 60+, PCD ou menor de 18 → direito garantido."""
        return self.eh_idoso or self.eh_pcd or self.eh_menor


class Acompanhante(models.Model):
    """Acompanhante vinculado a uma solicitação de TFD (seção 2.3)."""

    nome_completo = models.CharField("Nome completo", max_length=200)
    cpf = EncryptedCPFField("CPF", validators=[validar_cpf])
    rg = EncryptedCharField("RG", blank=True)
    telefone = models.CharField("Telefone", max_length=20, blank=True)
    parentesco = models.CharField("Parentesco", max_length=60)
    vinculado_a = models.ForeignKey(
        "solicitacoes.SolicitacaoTFD", on_delete=models.CASCADE,
        related_name="acompanhantes",
    )

    class Meta:
        verbose_name = "Acompanhante"
        verbose_name_plural = "Acompanhantes"

    def __str__(self):
        return f"{self.nome_completo} ({self.parentesco})"
