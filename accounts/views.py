from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, TemplateView

from core import ratelimit

from .forms import CadastroForm, LoginForm


def _destino_pos_login(usuario):
    if usuario.tipo_perfil == "PACIENTE":
        return "painel_paciente"
    if usuario.tipo_perfil in ("ATENDENTE", "AUDITOR", "GESTOR"):
        return "secretaria_fila"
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
