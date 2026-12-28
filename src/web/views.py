"""Páginas generales: la portada enseña los precios de hoy y lleva a cada herramienta."""

from decimal import DecimalException

import httpx
from django.shortcuts import render
from django.utils import timezone

from energia.cache_precios import obtener_precios_con_cache
from energia.servicios.day_summary import resumir_dia
from energia.servicios.motor import buscar_mejor_franja

# La portada responde a la pregunta más común: dos horas seguidas (una lavadora).
DURACION_PORTADA = 2


def _hora(hora):
    """Escribe una hora entera como «03:00»; 24 es el final del día («24:00»)."""
    return f"{hora:02d}:00"


def _precios_de_hoy():
    """Resumen de hoy para la portada, o None si no hay precios que enseñar.

    Si Red Eléctrica no responde o el día tiene cambio de hora (23 o 25 horas),
    la portada se muestra igual, sin este bloque: nunca con cifras a medias.
    """
    ahora = timezone.localtime()
    try:
        precios = obtener_precios_con_cache(ahora.date().isoformat())
        resumen = resumir_dia(precios)
        inicio, _ = buscar_mejor_franja(precios, 0, 24, DURACION_PORTADA)
    except (httpx.HTTPError, ValueError, DecimalException):
        return None

    fin = inicio + DURACION_PORTADA
    horas = [{**h, "texto": _hora(h["hora"]), "ahora": h["hora"] == ahora.hour,
              "marcada": inicio <= h["hora"] < fin} for h in resumen["horas"]]
    return {
        "fecha": ahora.date(),
        "horas": horas,
        "media": resumen["media"],
        "ahora": horas[ahora.hour],
        "mas_barata": horas[resumen["mas_barata"]],
        "mas_cara": horas[resumen["mas_cara"]],
        "franja": {"inicio": _hora(inicio), "fin": _hora(fin), "duracion": DURACION_PORTADA},
        # Cuándo publicó REE estos precios; None si no lo dijo.
        "actualizado": getattr(precios, "actualizado", None),
    }


def portada(request):
    """Enseña cuándo es más barata la luz hoy y lleva a horas baratas, factura o chat."""
    return render(request, "web/home.html", {"hoy": _precios_de_hoy()})
