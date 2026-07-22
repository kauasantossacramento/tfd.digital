from django.urls import path

from .views_paciente import MeusDadosView, PainelPacienteView, ReenviarDocumentoView
from .views_secretaria import FilaTrabalhoView

urlpatterns = [
    path("painel/", PainelPacienteView.as_view(), name="painel_paciente"),
    path("painel/meus-dados/", MeusDadosView.as_view(), name="meus_dados"),
    path("documento/<int:pk>/reenviar/", ReenviarDocumentoView.as_view(), name="reenviar_documento"),
    path("secretaria/", FilaTrabalhoView.as_view(), name="secretaria_fila"),
]
