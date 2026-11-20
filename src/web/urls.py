"""Asigna la raíz del sitio a la portada con el espacio de nombres web."""

from django.urls import path

from . import views

app_name = "web"

urlpatterns = [
    path("", views.portada, name="portada"),
]
