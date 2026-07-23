from django.urls import path

from .views_paciente import MeusDadosView, PainelPacienteView, ReenviarDocumentoView
from .views_secretaria import (
    AcaoSolicitacaoView,
    AnaliseSolicitacaoView,
    FilaTrabalhoView,
    HistoricoViagensView,
    RelatorioManifestoPDFView,
    ValidarDocumentoView,
    ViagensPorVeiculoView,
)

urlpatterns = [
    path("painel/", PainelPacienteView.as_view(), name="painel_paciente"),
    path("painel/meus-dados/", MeusDadosView.as_view(), name="meus_dados"),
    path("documento/<int:pk>/reenviar/", ReenviarDocumentoView.as_view(), name="reenviar_documento"),
    path("secretaria/", FilaTrabalhoView.as_view(), name="secretaria_fila"),
    path("secretaria/solicitacao/<int:pk>/", AnaliseSolicitacaoView.as_view(), name="secretaria_analise"),
    path("secretaria/solicitacao/<int:pk>/acao/<str:acao>/", AcaoSolicitacaoView.as_view(), name="secretaria_acao"),
    path("secretaria/documento/<int:pk>/validar/", ValidarDocumentoView.as_view(), name="secretaria_validar_documento"),
    path("secretaria/viagens-por-veiculo/", ViagensPorVeiculoView.as_view(), name="secretaria_viagens_veiculo"),
    path("secretaria/viagens-por-veiculo/<int:veiculo_id>/manifesto.pdf", RelatorioManifestoPDFView.as_view(), name="secretaria_manifesto_pdf"),
    path("secretaria/historico-viagens/", HistoricoViagensView.as_view(), name="secretaria_historico_viagens"),
]
