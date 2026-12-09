"""Dice si una hora es punta, llano o valle en la tarifa doméstica 2.0TD.

Los periodos de energía de la 2.0TD (península) son:

- Punta (P1): de lunes a viernes, de 10 a 14 y de 18 a 22.
- Llano (P2): de lunes a viernes, de 8 a 10, de 14 a 18 y de 22 a 24.
- Valle (P3): de 0 a 8 todos los días, y sábados, domingos y festivos
  nacionales de fecha fija durante todo el día.

Son los periodos de la ENERGÍA (kWh). La potencia (kW) tiene solo dos periodos
y no se calcula aquí. Canarias, Ceuta y Melilla tienen otro horario y quedan
fuera, como el resto del proyecto.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

ZONA_PENINSULAR = ZoneInfo("Europe/Madrid")

PUNTA = "punta"
LLANO = "llano"
VALLE = "valle"

# Festivos nacionales de fecha fija (mes, día). Son los únicos que cuentan como
# valle para la tarifa: no entran los autonómicos, los locales ni los que cambian
# de fecha cada año, como el Viernes Santo.
FESTIVOS_NACIONALES = frozenset({
    (1, 1),    # Año Nuevo
    (1, 6),    # Reyes
    (5, 1),    # Fiesta del Trabajo
    (8, 15),   # Asunción
    (10, 12),  # Fiesta Nacional
    (11, 1),   # Todos los Santos
    (12, 6),   # Constitución
    (12, 8),   # Inmaculada
    (12, 25),  # Navidad
})

# Periodo de cada hora de un día laborable; la hora es el inicio del intervalo
# (la 18 es de 18:00 a 19:00).
_PERIODO_LABORABLE = (
    [VALLE] * 8      # 0–8
    + [LLANO] * 2    # 8–10
    + [PUNTA] * 4    # 10–14
    + [LLANO] * 4    # 14–18
    + [PUNTA] * 4    # 18–22
    + [LLANO] * 2    # 22–24
)


def es_dia_valle(fecha):
    """Dice si un día entero es valle: sábado, domingo o festivo nacional."""
    return fecha.weekday() >= 5 or (fecha.month, fecha.day) in FESTIVOS_NACIONALES


def periodo_2_0td(fecha_hora):
    """Dice si una hora es punta, llano o valle para la energía de la 2.0TD.

    Args:
        fecha_hora: datetime con zona horaria; es el inicio de la hora. Se pasa
            a la hora de Madrid antes de decidir, así que vale también en UTC.

    Returns:
        "punta", "llano" o "valle".

    Raises:
        ValueError: Si la fecha no tiene zona horaria: sin ella no se sabe qué
            hora local es.
    """
    if not isinstance(fecha_hora, datetime) or fecha_hora.utcoffset() is None:
        raise ValueError("La fecha y hora debe incluir zona horaria.")

    local = fecha_hora.astimezone(ZONA_PENINSULAR)
    if es_dia_valle(local.date()):
        return VALLE
    return _PERIODO_LABORABLE[local.hour]
