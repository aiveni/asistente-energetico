"""Conecta administración, acceso de usuarios y las secciones públicas."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuentas/", include("cuentas.urls")),
    path("", include("web.urls")),
    path("", include("energia.urls")),
    path("", include("asistente.urls")),
]
