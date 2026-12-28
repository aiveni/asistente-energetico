"""Pide a Red Eléctrica (REE) los precios de la luz de un día o de un rango de días.

El PVPC es la tarifa regulada: cada hora tiene un precio distinto.

Importar este módulo no consulta la API. El ejemplo se ejecuta únicamente
al lanzar el archivo directamente.

Desde la raíz: uv run --directory src python -m energia.servicios.consultar_precios.
"""

import calendar
from datetime import date, timedelta

import httpx

from .adaptador_precios import (
    PreciosDia,
    PreciosRango,
    convertir_precios,
    convertir_precios_rango,
    leer_actualizacion,
)
from .motor import buscar_mejor_franja

URL = "https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real"



def _ultimo_dia_del_bloque(inicio):
    """Último día que cabe en una petición a REData que empieza en inicio.

    REData dice «Límite a nivel horario: 744» (31 días), pero en la práctica
    rechaza también rangos más cortos que llegan a un mes de calendario: del
    1-feb al 1-mar (29 días) da error 400. Comprobado el 28-12-2026: el bloque
    termina el día antes de que pase un mes, y si el mes siguiente es más corto,
    se ajusta a su último día. Así una factura de noviembre es una petición.
    """
    anio, mes = (inicio.year + 1, 1) if inicio.month == 12 else (inicio.year, inicio.month + 1)
    dia = min(inicio.day, calendar.monthrange(anio, mes)[1])
    return date(anio, mes, dia) - timedelta(days=1)


def obtener_precios(fecha):
    """Descarga los precios de la luz de un día y los devuelve como {hora: €/kWh}.

    Recibe la fecha en formato YYYY-MM-DD. Propaga los errores de conexión,
    de estado HTTP y de validación para que quien la llame pueda tratarlos.
    El resultado es un PreciosDia: lleva también cuándo los actualizó REE.
    """
    registros, actualizado = _pedir_serie_pvpc(f"{fecha}T00:00", f"{fecha}T23:59")
    # El motor recibe {hora_de_inicio: precio_en_euros_por_kWh}.
    return PreciosDia(convertir_precios(registros, fecha_esperada=fecha), actualizado)


def obtener_precios_rango(inicio, fin):
    """Devuelve [(instante, €/kWh), ...] de todas las horas entre dos fechas.

    inicio y fin son objetos date, ambos incluidos, en hora de Madrid. Sirve
    para una factura de 30 o 60 días: pide los días por bloques en vez de uno
    a uno, y admite los días de cambio de hora (23 o 25 horas) porque cada
    precio va con su instante y no con un número de hora del 0 al 23.
    """
    if fin < inicio:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")

    precios = []
    actualizaciones = []
    bloque_inicio = inicio
    while bloque_inicio <= fin:
        bloque_fin = min(_ultimo_dia_del_bloque(bloque_inicio), fin)
        registros, actualizado = _pedir_serie_pvpc(
            f"{bloque_inicio.isoformat()}T00:00", f"{bloque_fin.isoformat()}T23:59"
        )
        precios += convertir_precios_rango(registros, bloque_inicio, bloque_fin)
        if actualizado is not None:
            actualizaciones.append(actualizado)
        bloque_inicio = bloque_fin + timedelta(days=1)

    # Con varios bloques, la fecha que vale es la del más reciente.
    return PreciosRango(precios, max(actualizaciones, default=None))


def _pedir_serie_pvpc(desde, hasta):
    """Hace la petición a REData y devuelve (registros, actualizado) de la serie PVPC.

    desde y hasta son textos YYYY-MM-DDTHH:MM en hora de Madrid. Exige un
    objeto JSON con una lista included y una serie PVPC identificable; los
    atributos necesarios se validan antes de utilizarlos. actualizado es el
    «last-update» de la serie en hora de Madrid, o None si no viene.
    """
    parametros = {
        "start_date": desde,
        "end_date": hasta,
        "time_trunc": "hour",
        "geo_trunc": "electric_system",
        "geo_limit": "peninsular",
        "geo_ids": "8741",
    }

    respuesta = httpx.get(URL, params=parametros, timeout=20)
    # No intentamos calcular si la API devuelve un error HTTP.
    respuesta.raise_for_status()
    datos = respuesta.json()

    if not isinstance(datos, dict):
        raise ValueError("La respuesta de REData debe ser un objeto JSON.")

    series = datos.get("included")
    if not isinstance(series, list):
        raise ValueError("La respuesta de REData debe contener una lista de series.")

    # Identificamos el PVPC por su ID, sin depender del orden de las series.
    for serie in series:
        if not isinstance(serie, dict):
            raise ValueError("Cada serie de REData debe ser un objeto JSON.")

        identificador = serie.get("id")
        if (
            isinstance(identificador, bool)
            or not isinstance(identificador, (str, int))
            or identificador == ""
        ):
            raise ValueError("Cada serie debe contener un identificador válido.")

        if str(identificador) == "1001":
            atributos = serie.get("attributes")
            if not isinstance(atributos, dict):
                raise ValueError("La serie PVPC debe contener un objeto de atributos.")

            # El adaptador comprueba que values sea una lista no vacía de registros.
            return atributos.get("values"), leer_actualizacion(atributos.get("last-update"))

    raise ValueError("La respuesta no contiene la serie PVPC.")


if __name__ == "__main__":
    # Usamos el día ya revisado para reproducir el ejemplo.
    fecha = "2026-11-15"
    precios_reales = obtener_precios(fecha)

    # Reutilizamos el cálculo probado; la consulta no decide qué franja es mejor.
    hora_elegida, coste_elegido = buscar_mejor_franja(
        precios_reales,
        inicio=18,
        fin=22,
    )

    print(
        f"Fecha: {fecha}. "
        f"Mejor franja: {hora_elegida}:00–{hora_elegida + 2}:00. "
        f"Coste energético a 1 kW: {coste_elegido} euros"
    )
