import re

from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, TemplateView

from core import ratelimit
from core.encrypted_fields import hash_cpf
from core.validators import validar_cpf

from .forms import CadastroForm, LoginForm, OnboardingForm
from .models import Usuario


def _destino_pos_login(usuario):
    if usuario.is_superuser or usuario.tipo_perfil == "ADMIN_DEV":
        # Admin DEV (KS TEC) sempre cai no Painel Institucional, nunca na
        # home pública — é quem configura a identidade visual da instância.
        return "painel_institucional"
    if usuario.tipo_perfil == "PACIENTE":
        # cadastro_paciente decide sozinho: cadastro completo → painel;
        # incompleto → retoma o wizard de onde parou (seção 3.5).
        return "cadastro_paciente"
    if usuario.tipo_perfil in ("ATENDENTE", "AUDITOR", "GESTOR"):
        return "secretaria_dashboard"
    return "home"


class EntrarView(LoginView):
    template_name = "accounts/entrar.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        from django.urls import reverse
        return reverse(_destino_pos_login(self.request.user))

    def form_valid(self, form):
        ratelimit.limpar_falhas(self.request, form.data.get("username", ""))
        return super().form_valid(form)

    def form_invalid(self, form):
        ratelimit.registrar_falha(self.request, form.data.get("username", ""))
        return super().form_invalid(form)


class CadastroView(CreateView):
    template_name = "accounts/cadastro.html"
    form_class = CadastroForm
    success_url = reverse_lazy("aceite_lgpd")

    def form_valid(self, form):
        resposta = super().form_valid(form)
        login(self.request, self.object)  # já entra logado e cai no aceite LGPD
        return resposta


class ComecarView(View):
    """Ponto único de entrada do cidadão (fluxo "Começar").

    Uma tela só: nome, sobrenome e CPF. Ao sair do campo CPF, o HTMX
    revela — na mesma tela, sem redirecionar para um login separado — a
    senha para quem já tem conta, ou os campos para criar a conta agora.
    """

    template_name = "accounts/comecar.html"

    def get(self, request):
        if request.user.is_authenticated:
            return redirect(_destino_pos_login(request.user))
        return render(request, self.template_name, {"form": OnboardingForm(), "existe": None})

    def post(self, request):
        form = OnboardingForm(request.POST, request=request)
        if form.is_valid():
            usuario = form.identificar_ou_criar()
            login(request, usuario)
            return redirect(_destino_pos_login(usuario))
        return render(request, self.template_name, {
            "form": form, "existe": form.conta_existe,
        })


class VerificarCPFView(View):
    """Endpoint HTMX chamado ao sair do campo CPF (seção "Começar").

    Só decide QUAIS campos mostrar em seguida — a validação e a
    autenticação de verdade acontecem no POST final de `ComecarView`.
    """

    def post(self, request):
        cpf_digitado = request.POST.get("cpf", "")
        cpf = re.sub(r"\D", "", cpf_digitado)
        try:
            validar_cpf(cpf)
        except ValidationError:
            # CPF incompleto (ainda digitando) não é erro — só fica em silêncio.
            # CPF completo (11 dígitos) mas inválido precisa de aviso claro.
            if len(cpf) < 11:
                return HttpResponse("")
            return render(request, "accounts/_onboarding_campos.html", {"existe": "invalido"})
        existe = Usuario.objects.filter(cpf_hash=hash_cpf(cpf)).exists()
        return render(request, "accounts/_onboarding_campos.html", {
            "form": OnboardingForm(), "existe": existe,
        })


class AceiteLGPDView(LoginRequiredMixin, TemplateView):
    """Aceite obrigatório dos Termos de Uso e LGPD no primeiro acesso.

    O middleware `core.middleware.AceiteLGPDMiddleware` garante que nenhuma
    outra tela seja acessível antes do aceite.
    """

    template_name = "accounts/termos.html"

    def get(self, request, *args, **kwargs):
        if request.user.aceite_termos_lgpd_em:
            return redirect(_destino_pos_login(request.user))
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if request.POST.get("aceito") == "sim":
            request.user.aceite_termos_lgpd_em = timezone.now()
            request.user.primeiro_acesso = False
            request.user.save(update_fields=["aceite_termos_lgpd_em", "primeiro_acesso"])
            return redirect(_destino_pos_login(request.user))
        return self.get(request, *args, **kwargs)
