"""Uso del chat: cuánto cuesta cada respuesta y cuántas preguntas quedan hoy."""

from decimal import Decimal

from django.utils import timezone

from .models import UsoChat

# Tope por usuario y día (decisión de Aitor, 23-12-2026). Se cuenta en la base
# de datos: empezar una conversación nueva o volver a entrar no lo reinicia.
MAXIMO_PREGUNTAS_DIA = 20

# Dólares por millón de tokens, según la página del modelo en OpenAI
# (comprobado el 23-12-2026). La entrada en caché sale más barata; no se tiene
# en cuenta para que el coste apuntado nunca se quede por debajo del real.
PRECIOS_POR_MILLON = {
    "gpt-4o-mini": {"entrada": Decimal("0.15"), "salida": Decimal("0.60")},
}
MILLON = Decimal(1_000_000)


def calcular_coste(modelo, tokens_entrada, tokens_salida):
    """Coste en dólares de unos tokens de entrada y de salida con el precio del modelo.

    Lanza ValueError si el modelo no tiene precio: mejor fallar que apuntar 0 $.
    """
    if modelo not in PRECIOS_POR_MILLON:
        raise ValueError(f"No hay precio para el modelo {modelo}.")
    precios = PRECIOS_POR_MILLON[modelo]
    return (tokens_entrada * precios["entrada"] + tokens_salida * precios["salida"]) / MILLON


def preguntas_de_hoy(usuario):
    """Cuántas preguntas ha hecho hoy el usuario, en hora de Madrid."""
    # Con USE_TZ, __date usa la zona de TIME_ZONE (Europe/Madrid).
    return UsoChat.objects.filter(usuario=usuario, creado__date=timezone.localdate()).count()


def preguntas_restantes(usuario):
    """Las que le quedan hoy; nunca negativo."""
    return max(MAXIMO_PREGUNTAS_DIA - preguntas_de_hoy(usuario), 0)


def registrar_uso(usuario, modelo, resultado):
    """Apunta una pregunta respondida a partir de lo que devuelve responder_pregunta.

    resultado["uso"] es {"peticiones", "tokens_entrada", "tokens_salida"} y
    resultado["llamada"] dice qué herramienta se usó (o None).
    """
    uso = resultado["uso"]
    llamada = resultado["llamada"]
    return UsoChat.objects.create(
        usuario=usuario,
        modelo=modelo,
        peticiones=uso["peticiones"],
        tokens_entrada=uso["tokens_entrada"],
        tokens_salida=uso["tokens_salida"],
        coste_usd=calcular_coste(modelo, uso["tokens_entrada"], uso["tokens_salida"]),
        herramienta=llamada["nombre"] if llamada else "",
    )
