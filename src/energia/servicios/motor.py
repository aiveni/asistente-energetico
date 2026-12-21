"""El corazón del planificador: busca las horas seguidas más baratas.

Calcula la franja de 1 a 8 horas consecutivas más barata para un aparato de
una potencia dada, y la compara con la hora que elijas, sin depender de Django
ni de internet. El ejemplo se ejecuta solo al lanzar este archivo directamente.

Desde la raíz: uv run --directory src python -m energia.servicios.motor.
"""

from decimal import Decimal

precios = {
    18: Decimal("0.20"),
    19: Decimal("0.12"),
    20: Decimal("0.08"),
    21: Decimal("0.15"),
}


DURACION_MINIMA = 1
DURACION_MAXIMA = 8
POTENCIA_POR_DEFECTO = Decimal("1")
POTENCIA_MAXIMA = Decimal("10")


def _validar_aparato(duracion, potencia):
    """Comprueba la duración en horas enteras y la potencia en kW; devuelve la potencia como Decimal."""
    if isinstance(duracion, bool) or not isinstance(duracion, int):
        raise ValueError("La duración debe ser un número entero de horas.")
    if not DURACION_MINIMA <= duracion <= DURACION_MAXIMA:
        raise ValueError(f"La duración debe estar entre {DURACION_MINIMA} y {DURACION_MAXIMA} horas.")
    if isinstance(potencia, bool) or not isinstance(potencia, (int, Decimal)):
        raise ValueError("La potencia debe ser un número exacto (Decimal) en kW.")
    potencia = Decimal(potencia)
    if not 0 < potencia <= POTENCIA_MAXIMA:
        raise ValueError(f"La potencia debe ser mayor que 0 y como máximo {POTENCIA_MAXIMA} kW.")
    return potencia


def coste_franja(tarifas, inicio, duracion=2, potencia=POTENCIA_POR_DEFECTO):
    """Calcula lo que cuesta usar un aparato durante una franja concreta.

    Args:
        tarifas: Diccionario de horas enteras a precios Decimal en €/kWh.
        inicio: Hora entera en la que empieza la franja.
        duracion: Horas seguidas que funciona el aparato, de 1 a 8.
        potencia: Potencia constante del aparato en kW (Decimal o entero).

    Returns:
        Coste en euros (Decimal): potencia × suma de los precios de la franja,
        porque kW × horas = kWh. Sin otros conceptos de factura.

    Raises:
        ValueError: Si la duración o la potencia no son válidas, la franja se
            sale del día o falta el precio de alguna de sus horas.
    """
    potencia = _validar_aparato(duracion, potencia)
    if not 0 <= inicio <= 24 - duracion:
        raise ValueError("La franja debe empezar y terminar dentro del mismo día.")
    suma = Decimal("0")
    for hora in range(inicio, inicio + duracion):
        if hora not in tarifas:
            raise ValueError(f"Falta el precio de la hora {hora}:00.")
        suma += tarifas[hora]
    return potencia * suma


def buscar_mejor_franja(tarifas, inicio, fin, duracion=2, potencia=POTENCIA_POR_DEFECTO):
    """Busca las horas seguidas más baratas dentro del horario que te viene bien.

    Una ventana de `duracion` horas avanza hora a hora (18-20, 19-21...) y se
    queda con la que cuesta menos.

    Args:
        tarifas: Diccionario de horas de inicio enteras a precios Decimal en
            euros/kWh. La clave 18 representa el tramo de 18:00 a 19:00.
        inicio: Hora entera de inicio del horario permitido, incluida.
        fin: Hora entera del límite final, excluida, como máximo 24.
        duracion: Horas seguidas que necesita el aparato, de 1 a 8 (2 por defecto).
        potencia: Potencia del aparato en kW (1 por defecto).

    Returns:
        Tupla (hora_de_inicio, coste_en_euros). El coste supone la potencia
        constante durante toda la franja, sin otros conceptos de factura.
        Si varias franjas empatan, se devuelve la que empieza antes.

    Raises:
        ValueError: Si el horario no cumple 0 <= inicio < fin <= 24, no cabe
            la duración, la duración o la potencia no son válidas o falta
            algún precio del horario.

    El cálculo se limita a horas enteras de un mismo día; no cruza medianoche
    ni representa cambios de hora. La franja termina `duracion` horas tras su inicio.
    """
    _validar_aparato(duracion, potencia)

    if not 0 <= inicio < fin <= 24:
        raise ValueError("El horario debe estar entre 0 y 24, dentro del mismo día.")

    if fin - inicio < duracion:
        raise ValueError(f"El horario debe permitir al menos {duracion} horas consecutivas.")

    for hora in range(inicio, fin):
        if hora not in tarifas:
            raise ValueError(f"Falta el precio de la hora {hora}:00.")

    mejor_inicio = None
    menor_coste = None
    for hora in range(inicio, fin - duracion + 1):
        coste = coste_franja(tarifas, hora, duracion, potencia)
        if menor_coste is None or coste < menor_coste:
            menor_coste = coste
            mejor_inicio = hora

    return mejor_inicio, menor_coste


def comparar_con_hora(tarifas, inicio, fin, hora_elegida, duracion=2, potencia=POTENCIA_POR_DEFECTO):
    """Compara la hora que eliges con la más barata del mismo horario.

    Args:
        tarifas, inicio, fin, duracion, potencia: como en buscar_mejor_franja.
        hora_elegida: Hora entera en la que pensabas empezar. Su franja tiene
            que caber dentro del horario.

    Returns:
        Diccionario con "mejor_inicio", "coste_mejor", "hora_elegida",
        "coste_elegida" y "ahorro" (coste_elegida - coste_mejor, nunca negativo).

    Raises:
        ValueError: Las mismas que buscar_mejor_franja, o si la franja de la
            hora elegida no cabe en el horario.
    """
    mejor_inicio, coste_mejor = buscar_mejor_franja(tarifas, inicio, fin, duracion, potencia)
    if not inicio <= hora_elegida <= fin - duracion:
        raise ValueError("La hora elegida debe dejar terminar el aparato dentro del horario.")
    coste_elegida = coste_franja(tarifas, hora_elegida, duracion, potencia)
    return {
        "mejor_inicio": mejor_inicio,
        "coste_mejor": coste_mejor,
        "hora_elegida": hora_elegida,
        "coste_elegida": coste_elegida,
        "ahorro": coste_elegida - coste_mejor,
    }


if __name__ == "__main__":
    hora_elegida, coste_elegido = buscar_mejor_franja(
        precios,
        inicio=18,
        fin=22,
    )

    print(
        f"Mejor franja: {hora_elegida}:00–{hora_elegida + 2}:00. "
        f"Coste: {coste_elegido} euros"
    )
