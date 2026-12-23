"""Las herramientas que la IA puede pedir: horas baratas y buscar en los apuntes (RAG).

Aquí se describe cada herramienta a la IA y se ejecuta con código ya probado.
"""

from datetime import date
from decimal import Decimal, DecimalException
from functools import lru_cache

import httpx
from openai import APIError

from energia.cache_precios import obtener_precios_con_cache
from energia.servicios.motor import buscar_mejor_franja, comparar_con_hora

from .fragments import cargar_fragmentos_con_embeddings
from .rag import MODELO_EMBEDDINGS, UMBRAL_SIMILITUD, buscar_fragmentos


HERRAMIENTA_PLANIFICADOR = {
    "name": "buscar_franja_barata",
    "description": (
        "Busca de 1 a 8 horas seguidas más baratas para un aparato de una potencia "
        "dada, en una fecha y un horario de Madrid, con PVPC peninsular. Si el "
        "usuario dice a qué hora pensaba ponerlo, compara esa hora con la mejor. "
        "Solo horas enteras dentro de un mismo día, sin cruzar medianoche. "
        "Si el usuario no dice la duración o la potencia, usa 2 horas y 1 kW y "
        "dile que son supuestos; no inventes la potencia de un aparato."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "fecha": {
                "type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                "description": "Fecha concreta en Europe/Madrid, con formato YYYY-MM-DD.",
            },
            "inicio": {"type": "integer", "minimum": 0, "maximum": 23,
                       "description": "Hora desde la que se puede empezar, incluida."},
            "fin": {"type": "integer", "minimum": 1, "maximum": 24,
                    "description": "Hora antes de la que se debe terminar; 24 es medianoche."},
            "duracion": {"type": "integer", "minimum": 1, "maximum": 8,
                         "description": "Duración en horas de la franja que se busca."},
            "potencia_kw": {"type": "number", "exclusiveMinimum": 0, "maximum": 10,
                            "description": "Potencia en kW que se quiere usar durante la franja."},
            "hora_elegida": {"type": ["integer", "null"], "minimum": 0, "maximum": 23,
                             "description": "Hora a la que el usuario pensaba empezar, para comparar; null si no la dice."},
        },
        "required": ["fecha", "inicio", "fin", "duracion", "potencia_kw", "hora_elegida"],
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


# Herramienta de la factura: la ejecuta energia.servicios.bill.analizar_factura,
# la misma función que usa /factura/. Aún no está en HERRAMIENTAS: falta el ejecutor.
HERRAMIENTA_FACTURA = {
    "name": "revisar_factura",
    "description": (
        "Revisa la parte de energía de una factura de luz doméstica en España "
        "(peaje 2.0TD): con los kWh de punta, llano y valle dice qué parte del "
        "consumo va a cada periodo, cuánto cuesta la energía de cada uno y cuánto "
        "se ahorraría moviendo un 10, 20 o 30 % del consumo de punta a valle. No "
        "incluye potencia, impuestos ni alquiler del contador: no es el total de "
        "la factura. Si el usuario no dice su tarifa, pregúntasela antes de usarla; "
        "si responde que no la sabe, usa no_se y solo tendrás el reparto, sin euros. "
        "Si no dice qué porcentaje movería, usa 20 y dile que es un supuesto. Con "
        "PVPC hacen falta las fechas de la factura y con precios por periodos, los "
        "tres precios en €/kWh; si faltan, pregúntalos y no los inventes. Para "
        "dudas sobre qué significa algo de la factura usa buscar_en_apuntes."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "kwh_punta": {"type": "number", "minimum": 0, "description": "kWh consumidos en periodo punta."},
            "kwh_llano": {"type": "number", "minimum": 0, "description": "kWh consumidos en periodo llano."},
            "kwh_valle": {"type": "number", "minimum": 0, "description": "kWh consumidos en periodo valle."},
            "tarifa": {"type": "string", "enum": ["pvpc", "periodos", "unico", "no_se"], "description": (
                "pvpc: tarifa regulada; periodos: mercado libre con un precio para punta, "
                "llano y valle; unico: un solo precio o tarifa plana; no_se: no la sabe.")},
            "fecha_inicio": {"type": ["string", "null"], "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "description": "Primer día de la factura, YYYY-MM-DD. Solo con pvpc; null en las demás tarifas."},
            "fecha_fin": {"type": ["string", "null"], "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "description": "Último día de la factura, YYYY-MM-DD. Solo con pvpc; null en las demás tarifas."},
            "precio_punta": {"type": ["number", "null"], "minimum": 0, "description": "€/kWh de punta que pone la factura. Solo con periodos; null en las demás tarifas."},
            "precio_llano": {"type": ["number", "null"], "minimum": 0, "description": "€/kWh de llano que pone la factura. Solo con periodos; null en las demás tarifas."},
            "precio_valle": {"type": ["number", "null"], "minimum": 0, "description": "€/kWh de valle que pone la factura. Solo con periodos; null en las demás tarifas."},
            "porcentaje": {"type": "integer", "enum": [10, 20, 30], "description": "Parte del consumo de punta que el usuario movería a valle, en %; 20 si no lo dice."},
        },
        "required": ["kwh_punta", "kwh_llano", "kwh_valle", "tarifa", "fecha_inicio", "fecha_fin", "precio_punta", "precio_llano", "precio_valle", "porcentaje"],
        "additionalProperties": False,
    },
}

# Las que se ofrecen a la IA en cada pregunta.
HERRAMIENTAS = [HERRAMIENTA_PLANIFICADOR, HERRAMIENTA_APUNTES]


def _argumentos_validos(argumentos):
    """Comprueba que la IA ha pedido la herramienta con datos correctos antes de usarlos."""
    if not isinstance(argumentos, dict) or set(argumentos) != {"fecha", "inicio", "fin", "duracion", "potencia_kw", "hora_elegida"}:
        return False
    fecha = argumentos["fecha"]
    inicio, fin = argumentos["inicio"], argumentos["fin"]
    duracion = argumentos["duracion"]
    potencia_kw = argumentos["potencia_kw"]
    hora_elegida = argumentos["hora_elegida"]
    if duracion is None or not isinstance(duracion, int) or isinstance(duracion, bool):
        return False
    if duracion < 1 or duracion > 8:
        return False
    if not isinstance(potencia_kw, (int, float)) or isinstance(potencia_kw, bool):
        return False
    # Escrito «si no está dentro» para que NaN, que no cumple ninguna comparación, quede fuera.
    if not 0 < potencia_kw <= 10:
        return False
    if hora_elegida is not None:
        if type(hora_elegida) is not int or hora_elegida < 0 or hora_elegida > 23:
            return False
        if hora_elegida < inicio or hora_elegida + duracion > fin:
            return False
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
    return inicio >= 0 and inicio <= 23 and fin >= 1 and fin <= 24 and fin - inicio >= duracion


def _error(codigo, mensaje):
    """Prepara un error para la IA, sin cifras ni detalles internos."""
    return {"estado": "error", "codigo": codigo, "mensaje": mensaje}


def buscar_en_apuntes(cliente, argumentos, fragmentos_con_vectores):
    """Busca en los apuntes los trozos que responden a la pregunta de la IA.

    argumentos es lo que pidió la IA: {"pregunta": "..."}. Devuelve un
    diccionario para la IA, sin puntuaciones ni ids internos:
      - {"estado": "ok", "fragmentos": [{"titulo", "texto", "fuente", "url", "revisado"}, ...]}
        con los trozos que llegan a UMBRAL_SIMILITUD; "revisado" es la fecha
        AAAA-MM-DD en que se comprobó la fuente, para que la IA pueda citarla;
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
                "url": f["url"],
                "revisado": f["revisado"],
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
            "Indica una fecha YYYY-MM-DD, horas enteras entre 0 y 24 dentro del mismo día, "
            "una duración de 1 a 8 horas que quepa en el horario, una potencia mayor que 0 "
            "y de hasta 10 kW, y una hora elegida dentro del horario o null.",
        )

    try:
        duracion = argumentos["duracion"]
        # str() primero: Decimal(0.1) arrastraría el error binario del float.
        potencia = Decimal(str(argumentos["potencia_kw"]))
        hora_elegida = argumentos["hora_elegida"]
        precios = obtener_precios_con_cache(argumentos["fecha"])
        if hora_elegida is None:
            hora, coste = buscar_mejor_franja(
                precios, argumentos["inicio"], argumentos["fin"], duracion, potencia)
            comparacion = None
        else:
            datos = comparar_con_hora(
                precios, argumentos["inicio"], argumentos["fin"], hora_elegida, duracion, potencia)
            hora, coste = datos["mejor_inicio"], datos["coste_mejor"]
            comparacion = {
                "hora_elegida": hora_elegida,
                "coste_elegida_eur": str(datos["coste_elegida"]),
                "ahorro_eur": str(datos["ahorro"]),
            }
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
        "inicio": hora, "fin": hora + duracion, "duracion_horas": duracion,
        "potencia_kw": str(potencia), "energia_kwh": str(potencia * duracion),
        "coste_eur": str(coste),
        "precios_eur_kwh": [str(precios[h]) for h in range(hora, hora + duracion)],
        "comparacion": comparacion,
        "modelo_precio": "PVPC peninsular", "fuente": "Red Eléctrica (REData)",
        "alcance": (f"Coste de la energía de un aparato de {potencia} kW durante "
                    f"{duracion} h; no es una factura completa."),
    }}
