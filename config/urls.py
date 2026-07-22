from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.views import HomeView, OfflineView, ServiceWorkerView
from tenant_config.views import ManifestView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", HomeView.as_view(), name="home"),
    path("", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("", include("pacientes.urls")),
    path("", include("solicitacoes.urls")),
    path("manifest.json", ManifestView.as_view(), name="pwa_manifest"),
    path("sw.js", ServiceWorkerView.as_view(), name="service_worker"),
    path("offline/", OfflineView.as_view(), name="offline"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
