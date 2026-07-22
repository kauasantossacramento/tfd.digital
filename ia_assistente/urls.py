from django.urls import path

from .views import AssistenteChatView

urlpatterns = [
    path("assistente/perguntar/", AssistenteChatView.as_view(), name="assistente_perguntar"),
]
