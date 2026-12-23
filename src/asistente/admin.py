"""Permite ver en el administrador cuánto se usa y cuánto cuesta el chat."""

from django.contrib import admin

from .models import UsoChat


@admin.register(UsoChat)
class AdministracionUsoChat(admin.ModelAdmin):
    """Solo lectura: las filas las crea el chat y son el registro del gasto."""

    list_display = ("creado", "usuario", "herramienta", "peticiones", "tokens_entrada",
                    "tokens_salida", "coste_usd")
    list_filter = ("herramienta", "modelo")
    date_hierarchy = "creado"

    def has_add_permission(self, request):
        """Nadie añade usos a mano."""
        return False

    def has_change_permission(self, request, obj=None):
        """Nadie cambia un uso ya apuntado."""
        return False
