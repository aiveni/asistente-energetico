"""Filtros de plantilla para enseñar fechas y horas de forma legible."""

from datetime import datetime

from django import template


register = template.Library()


@register.filter
def fecha_hora_local(valor):
    """Escribe la fecha como 15/11/2026 20:00 +0100 (el +0100 distingue horas repetidas)."""
    if not isinstance(valor, datetime):
        return ""
    return valor.strftime("%d/%m/%Y %H:%M %z")
