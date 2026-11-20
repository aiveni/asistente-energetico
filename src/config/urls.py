"""Conecta administración, portada y herramientas de energía con sus apps."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("web.urls")),
    path("", include("energia.urls")),
]
