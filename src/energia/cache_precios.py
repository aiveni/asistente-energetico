"""Guarda los precios de cada día un rato para no pedirlos a REE en cada visita."""

from django.conf import settings
from django.core.cache import cache

from .servicios.consultar_precios import obtener_precios, obtener_precios_rango


def obtener_precios_con_cache(fecha):
    """Devuelve los precios del día: de la caché si ya los tenemos, si no, de REE.

    La vista entrega fecha en formato YYYY-MM-DD. La clave identifica el PVPC
    peninsular, su zona y la versión del formato. La duración se configura en
    PRECIOS_CACHE_TIMEOUT y no se renueva al leer. Cada horario se calcula aparte.

    Los errores se propagan sin guardarse. Los precios parciales se devuelven al
    motor para comprobar la búsqueda, pero no se guardan para futuras peticiones.
    """
    clave = f"pvpc:1001:8741:Europe-Madrid:v1:{fecha}"
    precios = cache.get(clave)
    if precios is not None:
        return precios

    precios = obtener_precios(fecha)
    # El servicio ya valida tipos, fechas y unidades; solo cacheamos días completos.
    if set(precios) == set(range(24)):
        cache.set(clave, precios, timeout=settings.PRECIOS_CACHE_TIMEOUT)

    return precios


def obtener_precios_rango_con_cache(inicio, fin):
    """Devuelve los precios de un rango de fechas, de la caché o de REE.

    Varias personas con la misma factura (mismas fechas) no repiten la
    consulta. Solo se guardan rangos completos: el servicio ya rechaza huecos.
    """
    clave = f"pvpc:1001:8741:rango:v1:{inicio.isoformat()}:{fin.isoformat()}"
    precios = cache.get(clave)
    if precios is None:
        precios = obtener_precios_rango(inicio, fin)
        cache.set(clave, precios, timeout=settings.PRECIOS_CACHE_TIMEOUT)
    return precios
