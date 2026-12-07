"""Presenta el alcance del chat previsto sin realizar llamadas a un modelo."""

from django.shortcuts import render


def chat(request):
    """Explica el futuro asistente y enlaza las herramientas disponibles."""
    return render(request, "asistente/chat.html")
