"""Junta tus consumos con los precios de esos días para saber cuánto te costaron."""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from .cache_precios import obtener_precios_con_cache
from .servicios.costs import estimar_coste_energia


class CambioHoraNoAdmitido(ValueError):
    """Error para los días de cambio de hora (23 o 25 horas), que aún no calculamos."""


def estimar_coste_pvpc(consumos):
    """Busca los precios de cada día de tu archivo y calcula lo que te costó.

    Reutiliza una consulta por día local de Madrid y convierte sus horas a
    instantes UTC para el servicio de cálculo. Los errores HTTP y de datos se
    propagan para mostrarlos sin perder el resumen de consumo. No guarda datos
    del usuario; la caché conserva únicamente precios públicos.

    Raises:
        CambioHoraNoAdmitido: Si alguna fecha tiene 23 o 25 horas; se comprueba
            antes de consultar, porque el adaptador diario aún no las admite.
        ValueError: Si faltan precios para cualquier intervalo o no son válidos.
        httpx.HTTPError: Si falla la consulta HTTP que realiza la capa de precios.
    """
    zona = ZoneInfo("Europe/Madrid")
    fechas = sorted({registro["fecha_hora"].date() for registro in consumos})
    for fecha in fechas:
        inicio = datetime.combine(fecha, time.min, tzinfo=zona)
        fin = datetime.combine(fecha, time.max, tzinfo=zona)
        if inicio.utcoffset() != fin.utcoffset():
            raise CambioHoraNoAdmitido("El conector de precios no admite días con cambio de hora.")

    precios_por_fecha = {
        fecha: obtener_precios_con_cache(fecha.isoformat()) for fecha in fechas
    }
    precios_utc = {}
    for registro in consumos:
        inicio = registro["fecha_hora"]
        precios_del_dia = precios_por_fecha[inicio.date()]
        if inicio.hour not in precios_del_dia:
            raise ValueError("Faltan precios para las horas del archivo.")
        precios_utc[inicio.astimezone(timezone.utc)] = precios_del_dia[inicio.hour]

    estimacion = estimar_coste_energia(consumos, precios_utc)
    # Para citar a Red Eléctrica con su fecha: la actualización más reciente de esos días.
    actualizaciones = [p.actualizado for p in precios_por_fecha.values()
                       if getattr(p, "actualizado", None) is not None]
    estimacion["precios_actualizados"] = max(actualizaciones, default=None)
    return estimacion
