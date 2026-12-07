"""Presentación de fechas con desplazamiento, incluso durante horas repetidas."""

from datetime import datetime

from django import template


register = template.Library()


@register.filter
def fecha_hora_local(valor):
    """Formatea el datetime ya normalizado a Madrid sin perder su desplazamiento."""
    if not isinstance(valor, datetime):
        return ""
    return valor.strftime("%d/%m/%Y %H:%M %z")
