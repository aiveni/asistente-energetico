"""Formulario de la pregunta del chat."""

from django import forms

from .chat import MAXIMO_CARACTERES_PREGUNTA


class FormularioPregunta(forms.Form):
    """La caja de texto donde escribes la pregunta (máximo 4.000 caracteres)."""

    pregunta = forms.CharField(
        label="Tu pregunta",
        max_length=MAXIMO_CARACTERES_PREGUNTA,
        strip=True,
        widget=forms.Textarea(attrs={
            "rows": 3,
            "placeholder": "Ej.: ¿Qué dos horas son más baratas mañana entre las 18 y las 22?",
        }),
        error_messages={
            "required": "Escribe una pregunta antes de enviarla.",
            "max_length": "La pregunta es demasiado larga; usa como máximo 4.000 caracteres.",
        },
    )
