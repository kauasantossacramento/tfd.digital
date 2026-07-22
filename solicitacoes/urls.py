from django.urls import path

from .views import NovaSolicitacaoView, SolicitacaoDetalheView, SolicitacaoEtapaView

urlpatterns = [
    path("solicitacao/nova/", NovaSolicitacaoView.as_view(), name="solicitacao_nova"),
    path("solicitacao/<int:pk>/etapa/<int:etapa>/", SolicitacaoEtapaView.as_view(), name="solicitacao_etapa"),
    path("solicitacao/<int:pk>/", SolicitacaoDetalheView.as_view(), name="solicitacao_detalhe"),
]
