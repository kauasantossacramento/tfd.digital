from django.urls import path

from .views import CadastroConcluidoView, RetomadaCadastroView, WizardEtapaView

urlpatterns = [
    path("cadastro-paciente/", RetomadaCadastroView.as_view(), name="cadastro_paciente"),
    path("cadastro-paciente/etapa/<int:etapa>/", WizardEtapaView.as_view(), name="wizard_etapa"),
    path("cadastro-paciente/concluido/", CadastroConcluidoView.as_view(), name="cadastro_concluido"),
]
