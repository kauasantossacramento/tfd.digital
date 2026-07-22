import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from core import ratelimit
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
        if Usuario.objects.filter(cpf=cpf).exists():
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
