"""Presenta las páginas generales sin consultar precios ni realizar cálculos."""

from django.shortcuts import render


def portada(request):
    """Explica las herramientas disponibles y enlaza al planificador."""
    return render(request, "web/home.html")
