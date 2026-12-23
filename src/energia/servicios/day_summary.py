"""Resumen de los precios de un día: media, la hora más barata, la más cara y el color de cada hora.

Lo usan la portada («hoy») y el planificador para pintar la tira de 24 horas.
No importa Django ni hace peticiones: recibe los precios ya descargados.
"""

from decimal import Decimal

BARATO, MEDIO, CARO = "barato", "medio", "caro"
HORAS_POR_NIVEL = 8  # 24 horas en tres grupos iguales: 8 baratas, 8 medias y 8 caras.


def resumir_dia(precios):
    """Resume {hora: €/kWh} de un día de 24 horas.

    Cada hora recibe un nivel según su puesto en el día: las 8 más baratas son
    «barato», las 8 más caras «caro» y el resto «medio». Así siempre hay de los
    tres colores, también en días en que todo es caro o todo es barato. Con
    precios iguales, gana la hora más temprana.

    Devuelve {"horas": [{"hora", "precio", "nivel"}, ...] de 0 a 23,
    "media", "mas_barata", "mas_cara"}; las dos últimas son la hora (int).
    Lanza ValueError si no están las 24 horas.
    """
    if set(precios) != set(range(24)):
        raise ValueError("Hacen falta los precios de las 24 horas del día.")

    puesto = {hora: i for i, hora in enumerate(sorted(precios, key=lambda h: (precios[h], h)))}
    horas = []
    for hora in range(24):
        if puesto[hora] < HORAS_POR_NIVEL:
            nivel = BARATO
        elif puesto[hora] >= 24 - HORAS_POR_NIVEL:
            nivel = CARO
        else:
            nivel = MEDIO
        horas.append({"hora": hora, "precio": precios[hora], "nivel": nivel})

    return {
        "horas": horas,
        "media": sum(precios.values(), Decimal("0")) / 24,
        # min y max devuelven el primero que encuentran: con empate, la hora más temprana.
        "mas_barata": min(range(24), key=lambda h: precios[h]),
        "mas_cara": max(range(24), key=lambda h: precios[h]),
    }
