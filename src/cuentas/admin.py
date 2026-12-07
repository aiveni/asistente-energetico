"""Permite administrar el usuario propio con las herramientas de Django."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class AdministracionUsuario(UserAdmin):
    """Reutiliza la gestión de usuarios, grupos y permisos del administrador."""
