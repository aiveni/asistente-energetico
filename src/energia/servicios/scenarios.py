"""Responde a «¿y si muevo consumo de una hora a otra, cuánto ahorro?»."""

from datetime import datetime, timezone
from decimal import Decimal, DecimalException

from .costs import estimar_coste_energia


def comparar_desplazamiento(consumos, precios, origen, destino, energia_kwh):
    """Calcula cuánto ahorras (o pierdes) si mueves unos kWh de una hora a otra.

    Ejemplo: poner la lavadora a las 3:00 en vez de a las 20:00.

    Args:
        consumos: Lista no vacía, validada por leer_consumos_csv.
        precios: Mismos precios para ambos casos, por instante UTC y como
            Decimal en €/kWh, según el contrato de estimar_coste_energia.
        origen: Inicio datetime con desplazamiento de la hora de la que se resta.
        destino: Inicio datetime con desplazamiento de la hora a la que se suma.
        energia_kwh: Decimal finito y positivo, hasta el consumo del origen.

    Returns:
        Diccionario con coste_actual_eur, coste_simulado_eur y ahorro_eur como
        Decimal sin redondear a céntimos. Un ahorro positivo significa menor
        coste; uno negativo significa mayor coste. Incluye consumos_simulados,
        energia_desplazada_kwh, origen y destino normalizados como en la entrada.
        Conserva el orden y la energía total, sin modificar consumos ni precios.

    Raises:
        ValueError: Si faltan datos, cantidad u horas no son válidas, falta algún
            precio o la precisión/rango decimal no permite conservar la energía.

    Supone que el usuario puede desplazar esa energía; no identifica aparatos
    ni comprueba límites de potencia. Ambas horas deben existir en el archivo.
    No descarga datos ni recomienda el cambio automáticamente.
    """
    if not consumos:
        raise ValueError("No hay consumos para comparar.")
    if not isinstance(energia_kwh, Decimal) or not energia_kwh.is_finite() or energia_kwh <= 0:
        raise ValueError("La energía a mover debe ser un Decimal finito y positivo en kWh.")
    for instante in (origen, destino):
        if not isinstance(instante, datetime) or instante.utcoffset() is None:
            raise ValueError("Las horas de origen y destino deben incluir desplazamiento horario.")
    try:
        origen_utc = origen.astimezone(timezone.utc)
        destino_utc = destino.astimezone(timezone.utc)
    except OverflowError as error:
        raise ValueError("Las horas están fuera del rango admitido.") from error
    if origen_utc == destino_utc:
        raise ValueError("Las horas de origen y destino deben ser distintas.")

    posiciones = {
        registro["fecha_hora"].astimezone(timezone.utc): indice
        for indice, registro in enumerate(consumos)
    }
    if origen_utc not in posiciones or destino_utc not in posiciones:
        raise ValueError("Las dos horas deben estar incluidas en el archivo de consumos.")
    indice_origen = posiciones[origen_utc]
    indice_destino = posiciones[destino_utc]
    energia_origen = consumos[indice_origen]["consumo_kwh"]
    energia_destino = consumos[indice_destino]["consumo_kwh"]
    if energia_kwh > energia_origen:
        raise ValueError("La energía a mover supera el consumo disponible en la hora de origen.")

    try:
        nuevo_origen = energia_origen - energia_kwh
        nuevo_destino = energia_destino + energia_kwh
        if energia_origen - nuevo_origen != energia_kwh or nuevo_destino - energia_destino != energia_kwh:
            raise ValueError("La precisión decimal no permite mover esa energía sin alterarla.")
        simulados = [dict(registro) for registro in consumos]
        simulados[indice_origen]["consumo_kwh"] = nuevo_origen
        simulados[indice_destino]["consumo_kwh"] = nuevo_destino
        total_actual = sum((registro["consumo_kwh"] for registro in consumos), Decimal("0"))
        total_simulado = sum((registro["consumo_kwh"] for registro in simulados), Decimal("0"))
        if total_actual != total_simulado:
            raise ValueError("La precisión decimal no permite conservar la energía total.")

        coste_actual = estimar_coste_energia(consumos, precios)["coste_total_eur"]
        coste_simulado = estimar_coste_energia(simulados, precios)["coste_total_eur"]
        ahorro = coste_actual - coste_simulado
    except DecimalException as error:
        raise ValueError("El escenario excede el rango decimal admitido.") from error

    return {
        "coste_actual_eur": coste_actual,
        "coste_simulado_eur": coste_simulado,
        "ahorro_eur": ahorro,
        "consumos_simulados": simulados,
        "energia_desplazada_kwh": energia_kwh,
        "origen": consumos[indice_origen]["fecha_hora"],
        "destino": consumos[indice_destino]["fecha_hora"],
    }
