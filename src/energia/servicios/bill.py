"""Cuentas de la factura: qué gastas en cada periodo y cuánto ahorrarías moviendo consumo.

Solo trata la energía (kWh). La potencia, los impuestos y el alquiler del
contador no cambian por usar la luz a otra hora, así que no entran aquí.
Todas las cifras son Decimal: es dinero.
"""

from decimal import Decimal

from .periods import LLANO, PUNTA, VALLE, periodo_2_0td

PERIODOS = (PUNTA, LLANO, VALLE)


def precios_medios_por_periodo(precios):
    """Convierte [(instante, €/kWh), ...] en el precio medio de punta, llano y valle.

    La factura solo dice cuántos kWh gastaste en cada periodo, no a qué hora
    exacta; por eso la media de cada periodo es la mejor estimación posible.
    Lanza ValueError si algún periodo no tiene horas (un rango demasiado corto,
    por ejemplo solo un fin de semana).
    """
    grupos = {periodo: [] for periodo in PERIODOS}
    for instante, precio in precios:
        grupos[periodo_2_0td(instante)].append(precio)

    medios = {}
    for periodo, valores in grupos.items():
        if not valores:
            raise ValueError(f"Las fechas no incluyen ninguna hora de {periodo}.")
        medios[periodo] = sum(valores, Decimal("0")) / len(valores)
    return medios


def repartir_consumo(kwh, precios_medios):
    """Dice qué parte de tu consumo va a cada periodo y cuánto te cuesta.

    kwh y precios_medios son diccionarios {"punta": ..., "llano": ..., "valle": ...}
    en kWh y €/kWh. Devuelve, por periodo, los kWh, el precio, el porcentaje del
    total y el coste (kWh × precio medio), más los totales.
    """
    kwh_total = sum((kwh[periodo] for periodo in PERIODOS), Decimal("0"))
    if kwh_total <= 0:
        raise ValueError("El consumo total tiene que ser mayor que cero.")

    periodos = {}
    for periodo in PERIODOS:
        periodos[periodo] = {
            "kwh": kwh[periodo],
            "precio": precios_medios[periodo],
            "porcentaje": kwh[periodo] * 100 / kwh_total,
            "coste": kwh[periodo] * precios_medios[periodo],
        }

    return {
        "periodos": periodos,
        "kwh_total": kwh_total,
        "coste_total": sum((p["coste"] for p in periodos.values()), Decimal("0")),
    }


def calcular_ahorro(kwh_punta, porcentaje, precio_punta, precio_valle):
    """Cuánto ahorras si mueves un porcentaje de tu consumo de punta a valle.

    Recibe Decimal: kWh de punta, porcentaje (0–100) y precios en €/kWh.
    Devuelve {"kwh_movidos", "coste_antes", "coste_despues", "ahorro"}.
    """
    if not 0 <= porcentaje <= 100:
        raise ValueError("El porcentaje tiene que estar entre 0 y 100.")

    kwh_movidos = kwh_punta * porcentaje / 100
    coste_antes = kwh_punta * precio_punta
    # Lo que se queda en punta sigue a precio de punta; lo movido pasa a precio de valle.
    coste_despues = (kwh_punta - kwh_movidos) * precio_punta + kwh_movidos * precio_valle

    return {
        "kwh_movidos": kwh_movidos,
        "coste_antes": coste_antes,
        "coste_despues": coste_despues,
        # Si valle saliera más caro que punta, el ahorro es negativo y no se esconde.
        "ahorro": coste_antes - coste_despues,
    }
