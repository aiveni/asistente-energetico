"""Las herramientas que la IA puede pedir: horas baratas, apuntes (RAG) y revisar la factura.

Aquí se describe cada herramienta a la IA y se ejecuta con código ya probado.
"""

import math
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, DecimalException
from functools import lru_cache

import httpx
from django.utils import timezone
from openai import APIError

from energia.cache_precios import obtener_precios_con_cache, obtener_precios_rango_con_cache
from energia.forms import DIAS_MAXIMOS_FACTURA, DIAS_MINIMOS_FACTURA
from energia.servicios.bill import PERIODOS, TARIFAS, analizar_factura
from energia.servicios.motor import buscar_mejor_franja, comparar_con_hora

from .fragments import cargar_fragmentos_con_embeddings
from .rag import MODELO_EMBEDDINGS, UMBRAL_SIMILITUD, buscar_fragmentos_hibrida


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
                             "description": (
                                 "Hora concreta a la que el usuario dice que pensaba empezar "
                                 "(«iba a ponerla a las 20»), para comparar con la mejor. El "
                                 "horario en que puede usarlo («de 18 a 22», «entre las 18 y "
                                 "las 22») va en inicio y fin, no aquí. null si no dice una "
                                 "hora pensada."
                             )},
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
        "libre, impuestos, contador, bono social, CUPS, cambio de compañía, a quién "
        "llamar en un corte o avería, y autoconsumo. Devuelve los fragmentos que "
        "responden, con su fuente y enlace, o sin_resultados si no hay nada: úsala "
        "también cuando creas que no estará. No la uses para buscar horas baratas "
        "(para eso está buscar_franja_barata) ni para temas que no sean la luz."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "pregunta": {
                "type": "string",
                "description": (
                    "La duda del usuario en una frase completa en español, que se "
                    "entienda sin la conversación. Nombra el concepto que crees que la "
                    "responde, con las palabras de los apuntes (por ejemplo, «me cobran "
                    "aunque tengo placas» → autoconsumo y compensación de excedentes; "
                    "«¿y el fin de semana?» tras hablar de horarios → «¿Qué periodo es "
                    "el fin de semana: punta, llano o valle?»). No añadas relleno como "
                    "«en la factura de luz»: aleja la búsqueda del tema."
                ),
            },
        },
        "required": ["pregunta"],
        "additionalProperties": False,
    },
}


# Herramienta de la factura: la ejecuta energia.servicios.bill.analizar_factura,
# la misma función que usa /factura/.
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
HERRAMIENTAS = [HERRAMIENTA_PLANIFICADOR, HERRAMIENTA_APUNTES, HERRAMIENTA_FACTURA]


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

    fragmentos = buscar_fragmentos_hibrida(cliente, argumentos["pregunta"], fragmentos_con_vectores, k=3)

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


CAMPOS_FACTURA = {"kwh_punta", "kwh_llano", "kwh_valle", "tarifa", "fecha_inicio", "fecha_fin",
                  "precio_punta", "precio_llano", "precio_valle", "porcentaje"}
CENTIMO = Decimal("0.01")


class _ArgumentoInvalido(ValueError):
    """Un argumento de la factura no sirve; el mensaje se le pasa a la IA."""


def _numero_no_negativo(valor, nombre):
    """Convierte un número del JSON en Decimal: sin booleanos, NaN, infinitos ni negativos."""
    # bool hereda de int; isfinite descarta NaN e infinito, que JSON no trae pero Python sí admite.
    if not isinstance(valor, (int, float)) or isinstance(valor, bool) or not math.isfinite(valor):
        raise _ArgumentoInvalido(f"{nombre} debe ser un número.")
    if valor < 0:
        raise _ArgumentoInvalido(f"{nombre} no puede ser negativo.")
    return Decimal(str(valor))


def _fecha(valor, nombre):
    """Lee una fecha YYYY-MM-DD exacta (sin horas ni formatos raros)."""
    try:
        fecha = date.fromisoformat(valor) if isinstance(valor, str) else None
    except ValueError:
        fecha = None
    if fecha is None or fecha.isoformat() != valor:
        raise _ArgumentoInvalido(f"{nombre} debe ser una fecha YYYY-MM-DD.")
    return fecha


def _leer_factura(argumentos):
    """Comprueba los argumentos de revisar_factura y los devuelve ya convertidos.

    El esquema strict garantiza tipos, pero no que encajen entre sí: un PVPC
    con fechas null, unos precios por periodos a medias o unas fechas futuras.
    Las reglas de las fechas son las del formulario web. Lanza
    _ArgumentoInvalido con un mensaje que la IA puede trasladar al usuario.
    """
    if not isinstance(argumentos, dict) or set(argumentos) != CAMPOS_FACTURA:
        raise _ArgumentoInvalido("Faltan datos o sobran: usa exactamente los campos del esquema.")

    kwh = {p: _numero_no_negativo(argumentos[f"kwh_{p}"], f"kwh_{p}") for p in PERIODOS}
    if sum(kwh.values()) <= 0:
        raise _ArgumentoInvalido("Hace falta al menos un consumo mayor que cero.")

    tarifa = argumentos["tarifa"]
    if tarifa not in TARIFAS:
        raise _ArgumentoInvalido(f"La tarifa debe ser una de: {', '.join(TARIFAS)}.")

    porcentaje = argumentos["porcentaje"]
    if type(porcentaje) is not int or porcentaje not in (10, 20, 30):
        raise _ArgumentoInvalido("El porcentaje debe ser 10, 20 o 30.")

    datos = {"kwh": kwh, "tarifa": tarifa, "porcentaje": Decimal(porcentaje),
             "fecha_inicio": None, "fecha_fin": None, "precios_periodo": None}

    if tarifa == "pvpc":
        if argumentos["fecha_inicio"] is None or argumentos["fecha_fin"] is None:
            raise _ArgumentoInvalido("Con PVPC hacen falta las fechas de inicio y fin de la factura.")
        inicio = _fecha(argumentos["fecha_inicio"], "fecha_inicio")
        fin = _fecha(argumentos["fecha_fin"], "fecha_fin")
        dias = (fin - inicio).days + 1
        if fin < inicio:
            raise _ArgumentoInvalido("La fecha de fin tiene que ser posterior a la de inicio.")
        if fin >= timezone.localdate():
            raise _ArgumentoInvalido("Las fechas deben ser ya pasadas: la factura es de días anteriores.")
        if not DIAS_MINIMOS_FACTURA <= dias <= DIAS_MAXIMOS_FACTURA:
            raise _ArgumentoInvalido(
                f"Las fechas deben cubrir de {DIAS_MINIMOS_FACTURA} a {DIAS_MAXIMOS_FACTURA} días.")
        datos["fecha_inicio"], datos["fecha_fin"] = inicio, fin

    elif tarifa == "periodos":
        if any(argumentos[f"precio_{p}"] is None for p in PERIODOS):
            raise _ArgumentoInvalido("Con precios por periodos hacen falta los tres precios en €/kWh.")
        datos["precios_periodo"] = {
            p: _numero_no_negativo(argumentos[f"precio_{p}"], f"precio_{p}") for p in PERIODOS}

    # Con unico o no_se, fechas y precios no se usan: si el modelo los manda, se ignoran.
    return datos


def _euros(valor):
    """Redondea a céntimos para la IA, como hace la página web."""
    return str(valor.quantize(CENTIMO, rounding=ROUND_HALF_UP))


def _ejecutar_factura(argumentos):
    """Valida, consulta los precios si es PVPC y llama a analizar_factura.

    Devuelve las cifras como texto con unidades en la clave. Sin precios
    (unico o no_se) los costes y el ahorro van a None, nunca a «0».
    """
    try:
        datos = _leer_factura(argumentos)
    except _ArgumentoInvalido as error:
        return _error("argumentos_invalidos", str(error))

    tarifa = datos["tarifa"]
    try:
        precios_horarios = None
        if tarifa == "pvpc":
            precios_horarios = obtener_precios_rango_con_cache(datos["fecha_inicio"], datos["fecha_fin"])
        analisis = analizar_factura(datos["kwh"], tarifa, datos["porcentaje"],
                                    precios_periodo=datos["precios_periodo"],
                                    precios_horarios=precios_horarios)
    except httpx.HTTPError:
        return _error("consulta_fallida", "No hemos podido consultar los precios. Inténtalo más tarde.")
    except (ValueError, DecimalException):
        return _error("precios_no_disponibles", "No hay precios completos para esas fechas. Prueba con otras.")

    con_precios = analisis["precios"] is not None
    periodos = {}
    for nombre, periodo in analisis["reparto"]["periodos"].items():
        periodos[nombre] = {
            "kwh": str(periodo["kwh"]),
            "porcentaje_consumo": str(periodo["porcentaje"].quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
            "precio_eur_kwh": str(periodo["precio"].quantize(Decimal("0.000001"))) if con_precios else None,
            "coste_eur": _euros(periodo["coste"]) if con_precios else None,
        }

    ahorro = None
    if con_precios:
        a = analisis["ahorro"]
        ahorro = {"porcentaje_movido": int(datos["porcentaje"]), "kwh_movidos": str(a["kwh_movidos"]),
                  "coste_antes_eur": _euros(a["coste_antes"]), "coste_despues_eur": _euros(a["coste_despues"]),
                  "ahorro_eur": _euros(a["ahorro"])}

    fuentes = {
        "pvpc": "Red Eléctrica (REData), PVPC peninsular: media de cada periodo entre las fechas",
        "periodos": "Precios escritos por el usuario, de su factura",
    }
    avisos = {
        "unico": "Con precio único todas las horas cuestan lo mismo: mover consumo no ahorra.",
        "no_se": "Sin saber la tarifa no hay euros: solo el reparto del consumo.",
    }
    return {"estado": "ok", "resultado": {
        "tarifa": tarifa,
        "fecha_inicio": datos["fecha_inicio"].isoformat() if datos["fecha_inicio"] else None,
        "fecha_fin": datos["fecha_fin"].isoformat() if datos["fecha_fin"] else None,
        "periodos": periodos,
        "kwh_total": str(analisis["reparto"]["kwh_total"]),
        "coste_energia_eur": _euros(analisis["reparto"]["coste_total"]) if con_precios else None,
        "ahorro": ahorro,
        "fuente": fuentes.get(tarifa),
        "aviso": avisos.get(tarifa),
        "alcance": "Solo energía: no incluye potencia, impuestos ni alquiler del contador.",
    }}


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
    if nombre == HERRAMIENTA_FACTURA["name"]:
        return _ejecutar_factura(argumentos)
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
