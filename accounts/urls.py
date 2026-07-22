from django.contrib.auth import views as auth_views
from django.urls import path

from .views import AceiteLGPDView, CadastroView, ComecarView, EntrarView, VerificarCPFView

urlpatterns = [
    path("comecar/", ComecarView.as_view(), name="comecar"),
    path("comecar/verificar-cpf/", VerificarCPFView.as_view(), name="verificar_cpf"),
    path("entrar/", EntrarView.as_view(), name="entrar"),
    path("sair/", auth_views.LogoutView.as_view(), name="sair"),
    path("cadastro/", CadastroView.as_view(), name="cadastro"),
    path("termos/", AceiteLGPDView.as_view(), name="aceite_lgpd"),

    path("recuperar-senha/", auth_views.PasswordResetView.as_view(
        template_name="accounts/senha_recuperar.html",
        email_template_name="emails/senha_recuperar_email.txt",
        subject_template_name="emails/senha_recuperar_assunto.txt",
        success_url="/recuperar-senha/enviado/",
    ), name="recuperar_senha"),
    path("recuperar-senha/enviado/", auth_views.PasswordResetDoneView.as_view(
        template_name="accounts/senha_recuperar_enviado.html",
    ), name="password_reset_done"),
    path("recuperar-senha/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="accounts/senha_nova.html",
        success_url="/recuperar-senha/concluido/",
    ), name="password_reset_confirm"),
    path("recuperar-senha/concluido/", auth_views.PasswordResetCompleteView.as_view(
        template_name="accounts/senha_nova_concluido.html",
    ), name="password_reset_complete"),
]
