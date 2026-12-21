"""Las herramientas que la IA puede pedir: horas baratas y buscar en los apuntes (RAG).

Aquí se describe cada herramienta a la IA y se ejecuta con código ya probado.
"""

from datetime import date
from decimal import DecimalException
from functools import lru_cache

import httpx
from openai import APIError

from energia.cache_precios import obtener_precios_con_cache
from energia.servicios.motor import buscar_mejor_franja

from .fragments import cargar_fragmentos_con_embeddings
from .rag import MODELO_EMBEDDINGS, UMBRAL_SIMILITUD, buscar_fragmentos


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


HERRAMIENTA_APUNTES = {
    "name": "buscar_en_apuntes",
    "description": (
        "Busca en apuntes con fuentes oficiales (BOE, CNMC) sobre la factura de luz "
        "en España: términos de potencia y energía, periodos, peajes, PVPC y mercado "
        "libre, impuestos, contador, bono social, CUPS, cambio de compañía y "
        "autoconsumo. Devuelve los fragmentos que responden, con su fuente y enlace. "
        "No la uses para buscar horas baratas (para eso está buscar_franja_barata) "
        "ni para temas que no sean la luz."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "pregunta": {
                "type": "string",
                "description": "La duda del usuario, en una frase completa en español.",
            },
        },
        "required": ["pregunta"],
        "additionalProperties": False,
    },
}

# Las que se ofrecen a la IA en cada pregunta.
HERRAMIENTAS = [HERRAMIENTA_PLANIFICADOR, HERRAMIENTA_APUNTES]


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


def buscar_en_apuntes(cliente, argumentos, fragmentos_con_vectores):
    """Busca en los apuntes los trozos que responden a la pregunta de la IA.

    argumentos es lo que pidió la IA: {"pregunta": "..."}. Devuelve un
    diccionario para la IA, sin puntuaciones ni ids internos:
      - {"estado": "ok", "fragmentos": [{"titulo", "texto", "fuente", "url"}, ...]}
        con los trozos que llegan a UMBRAL_SIMILITUD;
      - {"estado": "sin_resultados", "mensaje": "..."} si ninguno llega;
      - _error("argumentos_invalidos", ...) si la pregunta no es un texto válido.
    """
    if not isinstance(argumentos, dict) or set(argumentos) != {"pregunta"}:
        return _error("argumentos_invalidos", "Los argumentos deben ser un diccionario con la clave 'pregunta'.")
    if not isinstance(argumentos["pregunta"], str) or not argumentos["pregunta"].strip():
        return _error("argumentos_invalidos", "La pregunta debe ser un texto no vacío.")

    fragmentos = buscar_fragmentos(cliente, argumentos["pregunta"], fragmentos_con_vectores, k=3)

    fragmentos = [(f, puntuacion) for f, puntuacion in fragmentos if puntuacion >= UMBRAL_SIMILITUD]

    if not fragmentos:
        return {"estado": "sin_resultados", "mensaje": "No se encontraron fragmentos relevantes para la pregunta."}

    resultado = {
        "estado": "ok",
        "fragmentos": [{
                "titulo": f["titulo"],
                "texto": f["texto"],
                "fuente": f["fuente"],
                "url": f["url"]
            } for f, _ in fragmentos
        ]
    }
    return resultado


@lru_cache(maxsize=1)
def _apuntes():
    """Carga los fragmentos con sus vectores una sola vez por proceso.

    Si falla (no hay embeddings), no se guarda en caché y se reintenta en la
    siguiente pregunta. Tras ejecutar crear_embeddings, reinicia el servidor.
    """
    return cargar_fragmentos_con_embeddings(MODELO_EMBEDDINGS)


def _ejecutar_apuntes(cliente, argumentos):
    """Prepara los apuntes y llama a buscar_en_apuntes, traduciendo los fallos para la IA."""
    if cliente is None:
        return _error("apuntes_no_disponibles", "La búsqueda en los apuntes no está disponible aquí.")
    try:
        apuntes = _apuntes()
    except (ValueError, OSError):
        return _error("apuntes_no_disponibles", "Los apuntes aún no están preparados. Inténtalo más tarde.")
    try:
        return buscar_en_apuntes(cliente, argumentos, apuntes)
    except APIError:
        return _error("consulta_fallida", "No hemos podido consultar los apuntes. Inténtalo más tarde.")


def ejecutar_herramienta(nombre, argumentos, cliente=None):
    """Ejecuta la herramienta que ha pedido la IA y le devuelve el resultado.

    Recibe el nombre, un diccionario ya decodificado de JSON y el cliente de
    OpenAI (los apuntes lo necesitan para el embedding de la pregunta).
    Comprueba los argumentos en el servidor aunque exista un esquema. No
    utiliza eval ni busca funciones por nombres arbitrarios. Los cálculos
    proceden del motor probado y los Decimal se devuelven como texto con unidades.

    Importar este módulo no consulta la red ni carga los apuntes.
    """
    if nombre == HERRAMIENTA_APUNTES["name"]:
        return _ejecutar_apuntes(cliente, argumentos)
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
