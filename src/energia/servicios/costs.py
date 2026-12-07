"""Estimación del coste de la energía a partir de consumos y precios por intervalo."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, DecimalException


def estimar_coste_energia(consumos, precios):
    """Multiplica la energía de cada hora por su precio y suma el coste.

    Args:
        consumos: Lista no vacía, previamente validada por leer_consumos_csv.
        precios: Diccionario de instantes de inicio datetime en UTC a precios
            Decimal finitos en euros/kWh. Se admiten precios cero y negativos.
            Puede incluir intervalos adicionales al periodo de consumos.

    Returns:
        Diccionario con coste_total_eur como Decimal y detalle por intervalo:
        fecha_hora en Madrid, consumo_kwh, precio_eur_kwh y coste_eur.
        Conserva el orden y no modifica las entradas. No redondea a céntimos.

    Raises:
        ValueError: Si no hay consumos, los precios no cumplen el contrato,
            falta el precio de un intervalo o el cálculo excede el rango decimal.

    El resultado representa solo consumo por precio aportado, no una factura
    completa. No descarga precios ni añade impuestos u otros conceptos.
    El llamante deberá identificar la fuente y el alcance de esos precios.
    """
    if not consumos:
        raise ValueError("No hay consumos para estimar el coste.")
    if not isinstance(precios, dict):
        raise ValueError("Los precios deben recibirse como un diccionario por intervalo UTC.")

    for instante, precio in precios.items():
        if not isinstance(instante, datetime) or instante.utcoffset() != timedelta(0):
            raise ValueError("Los precios deben identificarse con fechas y horas en UTC.")
        if not isinstance(precio, Decimal) or not precio.is_finite():
            raise ValueError("Los precios deben ser Decimal finitos en euros/kWh.")

    detalle = []
    total = Decimal("0")
    for registro in consumos:
        fecha_hora = registro["fecha_hora"]
        instante = fecha_hora.astimezone(timezone.utc)
        if instante not in precios:
            raise ValueError(f"Falta el precio del intervalo que empieza en {fecha_hora.isoformat()}.")

        energia = registro["consumo_kwh"]
        precio = precios[instante]
        try:
            coste = energia * precio
            total += coste
        except DecimalException as error:
            raise ValueError("El cálculo del coste excede el rango decimal admitido.") from error

        detalle.append({
            "fecha_hora": fecha_hora,
            "consumo_kwh": energia,
            "precio_eur_kwh": precio,
            "coste_eur": coste,
        })

    return {"coste_total_eur": total, "detalle": detalle}
