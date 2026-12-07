"""Registra el modelo de usuario y las rutas de acceso en Django."""

from django.apps import AppConfig


class ConfiguracionCuentas(AppConfig):
    """Identifica la aplicación encargada de las cuentas de usuario."""

    name = "cuentas"
