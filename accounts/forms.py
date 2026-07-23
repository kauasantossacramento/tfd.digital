import re

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.urls import reverse_lazy

from core import ratelimit
from core.encrypted_fields import hash_cpf
from core.validators import validar_cpf

from .models import Usuario


class LoginForm(AuthenticationForm):
    """Login por CPF (ou usuário interno), com bloqueio progressivo de tentativas."""

    username = forms.CharField(
        label="CPF",
        widget=forms.TextInput(attrs={
            "autofocus": True,
            "inputmode": "numeric",
            "autocomplete": "username",
            "placeholder": "Digite seu CPF",
        }),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "CPF ou senha incorretos. Confira e tente de novo.",
        "bloqueado": "Muitas tentativas seguidas. Por segurança, aguarde %(minutos)d minuto(s) e tente novamente.",
    }

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        somente_digitos = re.sub(r"\D", "", username)
        # CPF digitado com máscara vira o username normalizado (11 dígitos)
        if len(somente_digitos) == 11:
            return somente_digitos
        return username

    def clean(self):
        username = self.data.get("username", "")
        minutos = ratelimit.minutos_restantes_bloqueio(self.request, username)
        if minutos:
            raise forms.ValidationError(
                self.error_messages["bloqueado"], code="bloqueado", params={"minutos": minutos},
            )
        return super().clean()


class CadastroForm(UserCreationForm):
    """Criação de conta de acesso do cidadão (perfil PACIENTE).

    Cadastro completo de paciente (endereço, CNS etc.) é o wizard da Fase 2.
    """

    first_name = forms.CharField(label="Nome", max_length=150)
    last_name = forms.CharField(label="Sobrenome", max_length=150)
    cpf = forms.CharField(
        label="CPF",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "000.000.000-00"}),
    )
    email = forms.EmailField(label="E-mail", required=False,
                             help_text="Usado para recuperar sua senha. Se não tiver, deixe em branco.")
    telefone = forms.CharField(label="Telefone (WhatsApp)", max_length=20)

    class Meta:
        model = Usuario
        fields = ("first_name", "last_name", "cpf", "email", "telefone")

    def clean_cpf(self):
        cpf = re.sub(r"\D", "", self.cleaned_data["cpf"])
        validar_cpf(cpf)
        if Usuario.objects.filter(cpf_hash=hash_cpf(cpf)).exists():
            raise forms.ValidationError(
                "Já existe uma conta com este CPF. Use 'Esqueci minha senha' para recuperar o acesso."
            )
        return cpf

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.username = self.cleaned_data["cpf"]  # login é feito pelo CPF
        usuario.tipo_perfil = Usuario.TipoPerfil.PACIENTE
        if commit:
            usuario.save()
        return usuario


class OnboardingForm(forms.Form):
    """Formulário único do fluxo "Começar" — identifica o CPF e, na mesma
    tela, ou pede a senha de quem já tem conta, ou cria a conta na hora.

    Nunca existe uma tela de login separada para o cidadão: o campo CPF
    dispara uma checagem via HTMX (`VerificarCPFView`) que revela os campos
    certos logo abaixo. A validação de verdade, porém, acontece toda aqui —
    o HTML devolvido pelo HTMX é só uma prévia visual.
    """

    nome = forms.CharField(label="Nome", max_length=150, widget=forms.TextInput(
        attrs={"autocomplete": "given-name", "autofocus": True}))
    sobrenome = forms.CharField(label="Sobrenome", max_length=150, widget=forms.TextInput(
        attrs={"autocomplete": "family-name"}))
    cpf = forms.CharField(
        label="CPF",
        widget=forms.TextInput(attrs={
            "inputmode": "numeric",
            "data-mascara": "cpf",
            "placeholder": "000.000.000-00",
            "autocomplete": "off",
            "hx-post": reverse_lazy("verificar_cpf"),
            "hx-trigger": "blur changed, keyup changed delay:700ms",
            "hx-target": "#onboarding-dinamico",
            "hx-swap": "innerHTML",
            "hx-indicator": "#onboarding-carregando",
        }),
    )
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput(attrs={"autocomplete": "off"}))
    confirmar_senha = forms.CharField(
        label="Confirme a senha", required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )
    data_nascimento = forms.DateField(
        label="Data de nascimento", required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    nome_mae = forms.CharField(label="Nome completo da sua mãe", max_length=200, required=False)

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.usuario_existente = None

    def clean_cpf(self):
        cpf = re.sub(r"\D", "", self.cleaned_data["cpf"])
        validar_cpf(cpf)
        return cpf

    def clean(self):
        dados = super().clean()
        cpf = dados.get("cpf")
        if not cpf:
            return dados

        self.usuario_existente = Usuario.objects.filter(cpf_hash=hash_cpf(cpf)).first()
        senha = dados.get("senha")

        if self.usuario_existente:
            minutos = ratelimit.minutos_restantes_bloqueio(self.request, cpf)
            if minutos:
                self.add_error(
                    "senha",
                    f"Muitas tentativas seguidas. Aguarde {minutos} minuto(s) e tente de novo.",
                )
            elif senha and not authenticate(username=cpf, password=senha):
                ratelimit.registrar_falha(self.request, cpf)
                self.add_error("senha", "Senha incorreta. Confira e tente de novo.")
            elif senha:
                ratelimit.limpar_falhas(self.request, cpf)
        else:
            if senha and dados.get("confirmar_senha") != senha:
                self.add_error("confirmar_senha", "As senhas não são iguais.")
            if senha:
                try:
                    validate_password(senha)
                except ValidationError as erro:
                    self.add_error("senha", erro.messages[0])
            if not dados.get("data_nascimento"):
                self.add_error("data_nascimento", "Precisamos da sua data de nascimento.")
            if not dados.get("nome_mae"):
                self.add_error("nome_mae", "Precisamos do nome completo da sua mãe.")
        return dados

    @property
    def conta_existe(self):
        return self.usuario_existente is not None

    def identificar_ou_criar(self):
        """Autentica quem já tem conta, ou cria a conta e o rascunho da
        Etapa 1 do wizard de cadastro (seção 3.5) na hora."""
        cpf = self.cleaned_data["cpf"]
        if self.usuario_existente:
            return self.usuario_existente

        # imports tardios: evitam ciclo accounts↔pacientes/agenda
        from agenda.services import vincular_passageiro_por_cpf
        from pacientes.models import Paciente

        usuario = Usuario.objects.create_user(
            username=cpf, cpf=cpf,
            first_name=self.cleaned_data["nome"], last_name=self.cleaned_data["sobrenome"],
            password=self.cleaned_data["senha"], tipo_perfil=Usuario.TipoPerfil.PACIENTE,
        )
        nome_completo = f"{self.cleaned_data['nome']} {self.cleaned_data['sobrenome']}".strip()
        paciente = Paciente.objects.create(
            usuario=usuario,
            cpf=cpf,
            rascunho_wizard_step=2,
            rascunho_wizard_dados={
                "nome_completo": nome_completo,
                "cpf": cpf,
                "data_nascimento": self.cleaned_data["data_nascimento"].isoformat(),
                "nome_mae": self.cleaned_data["nome_mae"],
            },
        )
        # Se a Secretaria já tinha reservado um assento manual para este
        # CPF numa viagem, associa agora que a conta acabou de ser criada.
        vincular_passageiro_por_cpf(cpf, paciente)
        return usuario
