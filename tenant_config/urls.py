from django.urls import path

from .views import PainelInstitucionalView

urlpatterns = [
    path("painel-dev/", PainelInstitucionalView.as_view(), name="painel_institucional"),
]
