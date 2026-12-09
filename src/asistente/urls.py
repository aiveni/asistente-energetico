"""Agrupa las rutas del asistente bajo su espacio de nombres."""

from django.urls import path

from . import views

app_name = "asistente"

urlpatterns = [
    path("asistente/", views.chat, name="chat"),
    path("asistente/stream/", views.chat_stream, name="chat_stream"),
    path("asistente/panel/", views.panel, name="panel"),
]
