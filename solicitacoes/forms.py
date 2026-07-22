import re

from django import forms

from core.validators import validar_cpf
from pacientes.models import Acompanhante

from .models import DocumentoAnexo, Especialidade, LaudoMedico, SolicitacaoTFD, TipoTratamento


class EtapaTratamentoForm(forms.ModelForm):
    nao_sei_destino = forms.BooleanField(
        label="Não sei a cidade — a Secretaria pode escolher o melhor lugar",
        required=False,
    )

    class Meta:
        model = SolicitacaoTFD
        fields = ("especialidade", "tipo_tratamento", "cidade_destino")
        labels = {
            "especialidade": "Qual especialidade médica você precisa?",
            "tipo_tratamento": "Que tipo de atendimento?",
            "cidade_destino": "Em qual cidade você quer ser atendido? (se souber)",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["especialidade"].queryset = Especialidade.objects.filter(ativo=True)
        self.fields["especialidade"].required = True
        self.fields["tipo_tratamento"].queryset = TipoTratamento.objects.filter(ativo=True)
        self.fields["tipo_tratamento"].required = True
        self.fields["cidade_destino"].required = False

    def clean(self):
        dados = super().clean()
        if dados.get("nao_sei_destino"):
            dados["cidade_destino"] = ""
        return dados


class EtapaLaudoForm(forms.ModelForm):
    class Meta:
        model = LaudoMedico
        fields = (
            "arquivo_pdf", "nome_medico_assistente", "crm_medico",
            "unidade_saude_origem", "data_emissao", "cid10",
        )
        labels = {
            "arquivo_pdf": "Foto ou PDF do Laudo Médico de TFD",
            "nome_medico_assistente": "Nome do médico que te acompanha",
            "crm_medico": "CRM do médico (está no laudo)",
            "unidade_saude_origem": "Unidade de saúde onde você se trata",
            "data_emissao": "Data que o laudo foi emitido",
            "cid10": "Código CID (se souber — está no laudo)",
        }
        widgets = {
            "data_emissao": forms.DateInput(attrs={"type": "date"}),
            "arquivo_pdf": forms.ClearableFileInput(
                attrs={"accept": ".pdf,image/*", "capture": "environment"}),
        }

    def __init__(self, *args, solicitacao=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cid10"].required = False
        # se o laudo já foi enviado no rascunho, não obriga reenviar o arquivo
        if self.instance and self.instance.pk and self.instance.arquivo_pdf:
            self.fields["arquivo_pdf"].required = False


class EtapaExamesForm(forms.Form):
    """Upload múltiplo de exames/relatórios (opcional, mas recomendado)."""

    exames = forms.FileField(
        label="Exames, relatórios ou biópsias (pode escolher vários)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,image/*"}),
    )


class EtapaAcompanhanteForm(forms.ModelForm):
    necessita_acompanhante = forms.TypedChoiceField(
        label="Você vai precisar de alguém para te acompanhar na viagem?",
        choices=((True, "Sim"), (False, "Não")),
        coerce=lambda valor: valor in (True, "True", "true", "1"),
        widget=forms.RadioSelect,
    )
    nome_completo = forms.CharField(label="Nome completo do acompanhante", max_length=200, required=False)
    cpf = forms.CharField(label="CPF do acompanhante", required=False,
                          widget=forms.TextInput(attrs={"inputmode": "numeric", "data-mascara": "cpf"}))
    telefone = forms.CharField(label="Telefone do acompanhante", max_length=20, required=False)
    parentesco = forms.CharField(label="É seu/sua o quê? (filho, irmã, vizinho...)", max_length=60, required=False)

    class Meta:
        model = SolicitacaoTFD
        fields = ("necessita_acompanhante", "justificativa_acompanhante")
        labels = {
            "justificativa_acompanhante": "Por que você precisa de acompanhante?",
        }

    def __init__(self, *args, obrigatorio=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.obrigatorio = obrigatorio
        self.fields["justificativa_acompanhante"].required = False
        if obrigatorio:
            self.fields["necessita_acompanhante"].initial = True

    def clean_cpf(self):
        cpf = re.sub(r"\D", "", self.cleaned_data.get("cpf") or "")
        if cpf:
            validar_cpf(cpf)
        return cpf

    def clean(self):
        dados = super().clean()
        if self.obrigatorio and not dados.get("necessita_acompanhante"):
            self.add_error(
                "necessita_acompanhante",
                "Pela lei, você tem direito garantido a um acompanhante "
                "(menores de 18, pessoas com 60 anos ou mais e PCD). Marque 'Sim'.",
            )
        if dados.get("necessita_acompanhante"):
            for campo in ("nome_completo", "cpf", "parentesco"):
                if not dados.get(campo):
                    self.add_error(campo, "Precisamos desta informação do acompanhante.")
        return dados

    def salvar_acompanhante(self, solicitacao):
        if not self.cleaned_data.get("necessita_acompanhante"):
            solicitacao.acompanhantes.all().delete()
            return None
        acompanhante, _ = Acompanhante.objects.update_or_create(
            vinculado_a=solicitacao,
            defaults={
                "nome_completo": self.cleaned_data["nome_completo"],
                "cpf": self.cleaned_data["cpf"],
                "telefone": self.cleaned_data.get("telefone", ""),
                "parentesco": self.cleaned_data["parentesco"],
            },
        )
        return acompanhante
