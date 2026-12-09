"""Las herramientas que la IA puede pedir: por ahora, buscar las dos horas más baratas.

Aquí se describe la herramienta a la IA y se ejecuta con el planificador ya probado.
"""

from datetime import date
from decimal import DecimalException

import httpx

from energia.cache_precios import obtener_precios_con_cache
from energia.servicios.motor import buscar_mejor_franja


HERRAMIENTA_PLANIFICADOR = {
    "name": "buscar_franja_barata",
    "description": (
        "Busca las dos horas consecutivas más baratas en una fecha y un horario "
        "de Madrid, con PVPC peninsular. Solo admite dos horas enteras dentro "
        "de un mismo día; no otras duraciones ni horarios que crucen medianoche. "
        "El coste de referencia supone 1 kW constante, no el consumo real de un aparato."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "fecha": {
                "type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                "description": "Fecha concreta en Europe/Madrid, con formato YYYY-MM-DD.",
            },
            "inicio": {"type": "integer", "minimum": 0, "maximum": 22,
                       "description": "Hora desde la que se puede empezar, incluida."},
            "fin": {"type": "integer", "minimum": 2, "maximum": 24,
                    "description": "Hora antes de la que se debe terminar; 24 es medianoche."},
        },
        "required": ["fecha", "inicio", "fin"],
        "additionalProperties": False,
    },
}


def _argumentos_validos(argumentos):
    """Comprueba que la IA ha pedido la herramienta con datos correctos antes de usarlos."""
    if not isinstance(argumentos, dict) or set(argumentos) != {"fecha", "inicio", "fin"}:
        return False
    fecha = argumentos["fecha"]
    inicio, fin = argumentos["inicio"], argumentos["fin"]
    if not isinstance(fecha, str) or len(fecha) != 10:
        return False
    try:
        if date.fromisoformat(fecha).isoformat() != fecha:
            return False
    except ValueError:
        return False
    # bool hereda de int, pero un booleano no es una hora válida del contrato.
    if type(inicio) is not int or type(fin) is not int:
        return False
    return 0 <= inicio < fin <= 24 and fin - inicio >= 2


def _error(codigo, mensaje):
    """Prepara un error para la IA, sin cifras ni detalles internos."""
    return {"estado": "error", "codigo": codigo, "mensaje": mensaje}


def ejecutar_herramienta(nombre, argumentos):
    """Ejecuta la herramienta que ha pedido la IA y le devuelve el resultado.

    Recibe el nombre y un diccionario ya decodificado de JSON. Comprueba los
    argumentos en el servidor aunque exista un esquema para el futuro modelo.
    No utiliza eval ni busca funciones por nombres arbitrarios. Los cálculos
    proceden del motor probado y los Decimal se devuelven como texto con unidades.

    Importar este módulo no consulta la red. Esta primera versión no llama a
    ningún modelo ni recibe consumos privados: solo fecha y horario.
    """
    if nombre != HERRAMIENTA_PLANIFICADOR["name"]:
        return _error("herramienta_no_disponible", "Esa herramienta no está disponible.")
    if not _argumentos_validos(argumentos):
        return _error(
            "argumentos_invalidos",
            "Indica una fecha YYYY-MM-DD y horas enteras entre 0 y 24, "
            "con al menos dos horas disponibles dentro del mismo día.",
        )

    try:
        precios = obtener_precios_con_cache(argumentos["fecha"])
        hora, coste = buscar_mejor_franja(precios, argumentos["inicio"], argumentos["fin"])
    except httpx.HTTPError:
        return _error("consulta_fallida", "No hemos podido consultar los precios. Inténtalo más tarde.")
    except (ValueError, DecimalException, OverflowError):
        return _error(
            "precios_no_disponibles",
            "No hay precios utilizables para esa fecha y horario. "
            "Esta versión tampoco admite días con cambio de hora.",
        )

    return {"estado": "ok", "resultado": {
        "fecha": argumentos["fecha"],
        "zona_horaria": "Europe/Madrid",
        "inicio": hora, "fin": hora + 2, "duracion_horas": 2,
        "potencia_referencia_kw": "1", "energia_referencia_kwh": "2",
        "coste_referencia_eur": str(coste),
        "precios_eur_kwh": [str(precios[hora]), str(precios[hora + 1])],
        "modelo_precio": "PVPC peninsular", "fuente": "Red Eléctrica (REData)",
        "alcance": "Coste de la energía para 1 kW constante durante dos horas; no es una factura completa.",
    }}
