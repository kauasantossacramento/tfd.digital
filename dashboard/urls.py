from django.urls import path

from .views_paciente import MeusDadosView, PainelPacienteView, ReenviarDocumentoView
from .views_secretaria import (
    AcaoSolicitacaoView,
    AdicionarPassageiroView,
    AdicionarRecorrenciaView,
    AnaliseSolicitacaoView,
    AplicarSerieFuturasView,
    CalendarioViagensView,
    CriarViagemProgramadaView,
    DetalheSerieRecorrenteView,
    DetalheViagemProgramadaView,
    EditarMotoristaView,
    EditarVeiculoView,
    EditarViagemProgramadaView,
    FilaTrabalhoView,
    HistoricoViagensView,
    ItinerariosView,
    MotoristasView,
    PendentesAnaliseView,
    RelatorioManifestoPDFView,
    RemoverPassageiroView,
    RemoverRecorrenciaView,
    SecretariaDashboardView,
    SeriesRecorrentesView,
    ValidarDocumentoView,
    VeiculosView,
)

urlpatterns = [
    path("painel/", PainelPacienteView.as_view(), name="painel_paciente"),
    path("painel/meus-dados/", MeusDadosView.as_view(), name="meus_dados"),
    path("documento/<int:pk>/reenviar/", ReenviarDocumentoView.as_view(), name="reenviar_documento"),

    path("secretaria/", SecretariaDashboardView.as_view(), name="secretaria_dashboard"),
    path("secretaria/fila/", FilaTrabalhoView.as_view(), name="secretaria_fila"),
    path("secretaria/pendentes/", PendentesAnaliseView.as_view(), name="secretaria_pendentes"),
    path("secretaria/solicitacao/<int:pk>/", AnaliseSolicitacaoView.as_view(), name="secretaria_analise"),
    path("secretaria/solicitacao/<int:pk>/acao/<str:acao>/", AcaoSolicitacaoView.as_view(), name="secretaria_acao"),
    path("secretaria/documento/<int:pk>/validar/", ValidarDocumentoView.as_view(), name="secretaria_validar_documento"),

    path("secretaria/veiculos/", VeiculosView.as_view(), name="secretaria_veiculos"),
    path("secretaria/veiculos/<int:pk>/", EditarVeiculoView.as_view(), name="secretaria_editar_veiculo"),
    path("secretaria/motoristas/", MotoristasView.as_view(), name="secretaria_motoristas"),
    path("secretaria/motoristas/<int:pk>/", EditarMotoristaView.as_view(), name="secretaria_editar_motorista"),
    path("secretaria/itinerarios/", ItinerariosView.as_view(), name="secretaria_itinerarios"),

    path("secretaria/calendario/", CalendarioViagensView.as_view(), name="secretaria_calendario"),
    path("secretaria/viagens/nova/", CriarViagemProgramadaView.as_view(), name="secretaria_criar_viagem"),
    path("secretaria/viagens/<int:pk>/", DetalheViagemProgramadaView.as_view(), name="secretaria_detalhe_viagem"),
    path("secretaria/viagens/<int:pk>/editar/", EditarViagemProgramadaView.as_view(), name="secretaria_editar_viagem"),
    path("secretaria/viagens/<int:pk>/adicionar-passageiro/", AdicionarPassageiroView.as_view(), name="secretaria_adicionar_passageiro"),
    path("secretaria/viagens/<int:pk>/passageiro/<int:passageiro_id>/remover/", RemoverPassageiroView.as_view(), name="secretaria_remover_passageiro"),
    path("secretaria/viagens/<int:pk>/manifesto.pdf", RelatorioManifestoPDFView.as_view(), name="secretaria_manifesto_pdf"),
    path("secretaria/historico-viagens/", HistoricoViagensView.as_view(), name="secretaria_historico_viagens"),

    path("secretaria/series/", SeriesRecorrentesView.as_view(), name="secretaria_series"),
    path("secretaria/series/<int:pk>/", DetalheSerieRecorrenteView.as_view(), name="secretaria_detalhe_serie"),
    path("secretaria/series/<int:pk>/aplicar-futuras/", AplicarSerieFuturasView.as_view(), name="secretaria_aplicar_serie_futuras"),
    path("secretaria/series/<int:pk>/recorrencia/adicionar/", AdicionarRecorrenciaView.as_view(), name="secretaria_adicionar_recorrencia"),
    path("secretaria/series/<int:pk>/recorrencia/<int:recorrencia_id>/remover/", RemoverRecorrenciaView.as_view(), name="secretaria_remover_recorrencia"),
]
