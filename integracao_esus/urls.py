from django.urls import path

from .views import PainelSaudeEsusView

urlpatterns = [
    path("painel-dev/esus/", PainelSaudeEsusView.as_view(), name="painel_saude_esus"),
]
