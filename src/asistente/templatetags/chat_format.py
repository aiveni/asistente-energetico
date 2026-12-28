"""Formato de las respuestas del chat: negritas y enlaces del Markdown del modelo."""

import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

# Se aplican sobre el texto ya escapado: el modelo no puede colar HTML.
_NEGRITA = re.compile(r"\*\*([^*\n]+)\*\*")
_ENLACE = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")


def _enlace(coincidencia):
    """Convierte [texto](url) en un enlace que se abre aparte."""
    texto, url = coincidencia.groups()
    return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{texto}</a>'


@register.filter
def formato_chat(texto):
    """Escapa la respuesta y solo deja pasar **negrita** y enlaces http(s).

    gpt-4o-mini escribe en Markdown; sin esto se veían los asteriscos y
    «[enlace](https://…)» tal cual.
    """
    seguro = escape(texto)
    seguro = _NEGRITA.sub(r"<strong>\1</strong>", seguro)
    seguro = _ENLACE.sub(_enlace, seguro)
    return mark_safe(seguro)
