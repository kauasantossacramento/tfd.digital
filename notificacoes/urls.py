from django.urls import path

from .views import RegistrarDispositivoPushView

urlpatterns = [
    path("notificacoes/registrar-dispositivo/", RegistrarDispositivoPushView.as_view(), name="registrar_dispositivo_push"),
]
