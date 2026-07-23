from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.views import HomeView, OfflineView, ServiceWorkerView
from tenant_config.views import ManifestView

urlpatterns = [
    path("admin/", admin.site.urls),
    # Scraped pelo Prometheus central da KS TEC (Fase 11) — latência,
    # contagem de requisições, códigos de status. Nunca exposto ao público
    # em produção (bloqueado no Nginx, ver nginx/tfd.conf).
    path("", include("django_prometheus.urls")),
    path("", HomeView.as_view(), name="home"),
    path("", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("", include("pacientes.urls")),
    path("", include("solicitacoes.urls")),
    path("", include("notificacoes.urls")),
    path("", include("ia_assistente.urls")),
    path("", include("tenant_config.urls")),
    path("", include("integracao_esus.urls")),
    path("manifest.json", ManifestView.as_view(), name="pwa_manifest"),
    path("sw.js", ServiceWorkerView.as_view(), name="service_worker"),
    path("firebase-messaging-sw.js", ServiceWorkerView.as_view(
        template_name="firebase-messaging-sw.js"), name="firebase_sw"),
    path("offline/", OfflineView.as_view(), name="offline"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
