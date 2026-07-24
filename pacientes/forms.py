import re

from django import forms

from core.validators import validar_cep, validar_cns, validar_cpf

from .models import Paciente

UFS = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
]

EXTENSOES_ACEITAS = ("pdf", "jpg", "jpeg", "png")
TAMANHO_MAXIMO_MB = 10


def _validar_arquivo(arquivo):
    extensao = (arquivo.name.rsplit(".", 1)[-1] or "").lower()
    if extensao not in EXTENSOES_ACEITAS:
        raise forms.ValidationError("Envie um arquivo PDF ou uma foto (JPG/PNG).")
    if arquivo.size > TAMANHO_MAXIMO_MB * 1024 * 1024:
        raise forms.ValidationError(f"O arquivo é muito grande. O limite é {TAMANHO_MAXIMO_MB} MB.")


class EtapaIdentificacaoForm(forms.Form):
    titulo = "Quem é você"
    nome_completo = forms.CharField(label="Nome completo", max_length=200)
    cpf = forms.CharField(
        label="CPF",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "data-mascara": "cpf"}),
    )
    data_nascimento = forms.DateField(
        label="Data de nascimento",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    nome_mae = forms.CharField(label="Nome completo da sua mãe", max_length=200)

    def clean_cpf(self):
        cpf = re.sub(r"\D", "", self.cleaned_data["cpf"])
        validar_cpf(cpf)
        return cpf

    def clean_data_nascimento(self):
        return self.cleaned_data["data_nascimento"].isoformat()


class EtapaContatoForm(forms.Form):
    titulo = "Onde você mora"
    cep = forms.CharField(
        label="CEP",
        initial="45400-000",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "data-cep": "1",
                                      "placeholder": "00000-000"}),
        help_text="Digite o CEP e o endereço será preenchido sozinho.",
    )
    logradouro = forms.CharField(label="Rua/Avenida", max_length=200)
    numero = forms.CharField(label="Número", max_length=20)
    bairro = forms.CharField(label="Bairro", max_length=120)
    cidade = forms.CharField(label="Cidade", max_length=120)
    uf = forms.ChoiceField(label="Estado (UF)", choices=[(uf, uf) for uf in UFS])
    telefone_contato = forms.CharField(
        label="Telefone principal (WhatsApp)", max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "tel"}),
    )
    telefone_alternativo = forms.CharField(
        label="Outro telefone (de um parente ou vizinho)", max_length=20, required=False,
        widget=forms.TextInput(attrs={"inputmode": "tel"}),
        help_text="Se não conseguirmos falar com você, ligamos para este número.",
    )

    def clean_cep(self):
        cep = re.sub(r"\D", "", self.cleaned_data["cep"])
        validar_cep(cep)
        return cep


class EtapaSUSForm(forms.Form):
    titulo = "Seus dados do SUS"
    cartao_sus = forms.CharField(
        label="Número do Cartão SUS (CNS)",
        required=False,
        widget=forms.TextInput(attrs={"inputmode": "numeric",
                                      "placeholder": "15 números"}),
        help_text="Não sabe o número agora? Pode deixar em branco e enviar depois — isso não trava o resto do seu cadastro.",
    )
    eh_pcd = forms.BooleanField(
        label="Sou pessoa com deficiência (PCD)", required=False,
        help_text="Se sim, você tem direito garantido a acompanhante nas viagens.",
    )

    def clean_cartao_sus(self):
        cns = re.sub(r"\D", "", self.cleaned_data["cartao_sus"])
        if not cns:
            return ""
        validar_cns(cns)
        return cns


class EtapaDocumentosForm(forms.Form):
    titulo = "Seus documentos"
    documento_identidade = forms.FileField(
        label="RG, CNH ou Certidão de Nascimento",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,image/*", "capture": "environment"}),
        help_text="Pode ser uma foto do documento, bem iluminada e sem cortes.",
    )
    comprovante_residencia = forms.FileField(
        label="Comprovante de residência (conta de luz, água...)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,image/*", "capture": "environment"}),
    )

    def __init__(self, *args, paciente: Paciente = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.paciente = paciente

    def clean_documento_identidade(self):
        arquivo = self.cleaned_data.get("documento_identidade")
        if arquivo:
            _validar_arquivo(arquivo)
        elif not (self.paciente and self.paciente.documento_identidade):
            raise forms.ValidationError("Precisamos de uma foto ou PDF do seu documento.")
        return arquivo

    def clean_comprovante_residencia(self):
        arquivo = self.cleaned_data.get("comprovante_residencia")
        if arquivo:
            _validar_arquivo(arquivo)
        elif not (self.paciente and self.paciente.comprovante_residencia):
            raise forms.ValidationError("Precisamos do seu comprovante de residência.")
        return arquivo
