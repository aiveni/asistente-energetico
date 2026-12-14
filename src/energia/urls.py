"""Agrupa las rutas de energía bajo un espacio de nombres propio."""

from django.urls import path

from . import views

app_name = "energia"

urlpatterns = [
    path("planificador/", views.planificador, name="planificador"),
    path("consumos/", views.consumos, name="consumos"),
    path("factura/", views.factura, name="factura"),
]
