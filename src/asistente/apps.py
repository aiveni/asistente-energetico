"""Registra en Django la sección del asistente."""

from django.apps import AppConfig


class ConfiguracionAsistente(AppConfig):
    """Identifica la aplicación que alojará el chat sobre herramientas de energía."""

    name = "asistente"
