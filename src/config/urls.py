"""Conecta administración, portada, energía y asistente con sus apps."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("web.urls")),
    path("", include("energia.urls")),
    path("", include("asistente.urls")),
]
