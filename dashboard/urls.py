from django.urls import path

from .views_secretaria import FilaTrabalhoView

urlpatterns = [
    path("secretaria/", FilaTrabalhoView.as_view(), name="secretaria_fila"),
]
