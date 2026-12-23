"""Chat del asistente: página informativa sin sesión y conversación con sesión."""

import json
import os

from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from openai import APIError, APIStatusError, OpenAI

from .chat import MODELO, ErrorChat, actualizar_historial, responder_pregunta, responder_pregunta_en_stream
from .errores import MENSAJE_CONEXION, explicar_error_http
from .forms import FormularioPregunta
from .uso import MAXIMO_PREGUNTAS_DIA, preguntas_restantes, registrar_uso

CLAVE_HISTORIAL = "asistente_historial"
MENSAJE_LIMITE = (f"Has llegado al máximo de {MAXIMO_PREGUNTAS_DIA} preguntas de hoy. "
                  "Vuelve mañana.")


class ErrorConfiguracion(Exception):
    """Error: falta la clave de OpenAI en el .env."""


def _configuracion():
    """Lee la clave del .env justo cuando hace falta; el modelo es siempre MODELO."""
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    if not clave:
        # Lo lee cualquier visitante: sin nombres de variables ni archivos del servidor.
        raise ErrorConfiguracion(
            "El asistente todavía no está configurado. Mientras tanto puedes usar "
            "Horas baratas y Mi factura."
        )
    return clave, MODELO


def _cliente(clave):
    """Crea un cliente sin reintentos: un fallo se explica, no se repite pagando."""
    return OpenAI(api_key=clave, timeout=30.0, max_retries=0)


def _consultar_modelo(pregunta, historial):
    """Pregunta a la IA con la memoria actual y espera la respuesta entera."""
    clave, modelo = _configuracion()
    with _cliente(clave) as cliente:
        return responder_pregunta(pregunta, cliente, modelo, historial)


def _sin_preguntas(usuario):
    """True si el usuario ya ha gastado las preguntas de hoy."""
    return preguntas_restantes(usuario) == 0


def _explicar_fallo(fallo):
    """Traduce un fallo del chat a un mensaje que el usuario entienda."""
    if isinstance(fallo, APIStatusError):
        return explicar_error_http(fallo)
    if isinstance(fallo, APIError):
        return MENSAJE_CONEXION
    return str(fallo)


def _guardar_turno(request, historial, pregunta, resultado, modelo):
    """Apunta el turno en la memoria (sesión) y su uso en la base de datos.

    El uso no lleva textos: solo tokens y coste, y cuenta para el tope diario.
    """
    request.session[CLAVE_HISTORIAL] = actualizar_historial(historial, pregunta, resultado["respuesta"])
    registrar_uso(request.user, modelo, resultado)


@require_http_methods(["GET", "POST"])
def chat(request):
    """Muestra la información pública o, con sesión iniciada, la conversación.

    La memoria vive en la sesión de Django: solo preguntas y respuestas de texto.
    Tras una respuesta correcta se redirige (POST/redirect/GET) para que recargar
    la página no repita una consulta de pago. Es también el camino sin JavaScript.
    """
    if not request.user.is_authenticated:
        if request.method == "POST":
            return redirect_to_login(request.path)
        return render(request, "asistente/chat.html")

    historial = request.session.get(CLAVE_HISTORIAL, [])
    formulario = FormularioPregunta()
    error = None

    if request.method == "POST" and "reiniciar" in request.POST:
        # Borra la conversación, no el tope: el uso de hoy sigue en la base de datos.
        request.session.pop(CLAVE_HISTORIAL, None)
        return redirect("asistente:chat")

    if request.method == "POST":
        formulario = FormularioPregunta(request.POST)
        if _sin_preguntas(request.user):
            error = MENSAJE_LIMITE
        elif formulario.is_valid():
            pregunta = formulario.cleaned_data["pregunta"]
            try:
                resultado = _consultar_modelo(pregunta, historial)
            except (ErrorConfiguracion, APIError, ErrorChat) as fallo:
                error = _explicar_fallo(fallo)
            else:
                _guardar_turno(request, historial, pregunta, resultado, MODELO)
                return redirect("asistente:chat")

    return render(request, "asistente/conversation.html", {
        "historial": historial,
        "formulario": formulario,
        "error": error,
        "restantes": preguntas_restantes(request.user),
    })


@never_cache
@require_GET
def panel(request):
    """Trozo de HTML para el panel lateral: la conversación, o un aviso para entrar.

    Lo pide panel.js al abrir el panel desde cualquier página. «desde» es la página
    en la que está el usuario, para volver a ella después de entrar; la vista de
    acceso de Django descarta direcciones de otros sitios.
    """
    if not request.user.is_authenticated:
        return render(request, "asistente/panel.html", {
            "desde": request.GET.get("desde") or "/",
        })

    return render(request, "asistente/panel.html", {
        "historial": request.session.get(CLAVE_HISTORIAL, []),
        "formulario": FormularioPregunta(),
        "restantes": preguntas_restantes(request.user),
    })


def _linea(**datos):
    """Una línea JSON por evento (NDJSON): el navegador las lee una a una."""
    return json.dumps(datos, ensure_ascii=False) + "\n"


def _transmitir(request, clave, modelo, pregunta, historial):
    """Envía la respuesta al navegador a trozos y, al final, avisa de fin o de error.

    La sesión se guarda aquí a mano: el middleware de sesiones ya ha terminado
    cuando se envían estas partes, así que no vería los cambios.
    """
    resultado = None
    try:
        with _cliente(clave) as cliente:
            for elemento in responder_pregunta_en_stream(pregunta, cliente, modelo, historial):
                if isinstance(elemento, str):
                    yield _linea(tipo="texto", texto=elemento)
                else:
                    resultado = elemento
    except (APIError, ErrorChat) as fallo:
        yield _linea(tipo="error", mensaje=_explicar_fallo(fallo))
        return

    _guardar_turno(request, historial, pregunta, resultado, modelo)
    request.session.save()
    yield _linea(tipo="fin")


@require_POST
def chat_stream(request):
    """Responde a la pregunta enviando el texto a medida que el modelo lo genera.

    Lo usa el JavaScript de la conversación. Los errores previos a la consulta
    se devuelven como JSON con estado 400/401; los posteriores, como una línea
    de tipo "error" dentro de la respuesta, porque el estado 200 ya se ha enviado.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"tipo": "error", "mensaje": "Inicia sesión para usar el chat."}, status=401)

    historial = request.session.get(CLAVE_HISTORIAL, [])
    formulario = FormularioPregunta(request.POST)
    if _sin_preguntas(request.user):
        return JsonResponse({"tipo": "error", "mensaje": MENSAJE_LIMITE}, status=400)
    if not formulario.is_valid():
        mensaje = " ".join(formulario.errors.get("pregunta", ["La pregunta no es válida."]))
        return JsonResponse({"tipo": "error", "mensaje": mensaje}, status=400)
    try:
        clave, modelo = _configuracion()
    except ErrorConfiguracion as fallo:
        return JsonResponse({"tipo": "error", "mensaje": str(fallo)}, status=400)

    respuesta = StreamingHttpResponse(
        _transmitir(request, clave, modelo, formulario.cleaned_data["pregunta"], historial),
        content_type="application/x-ndjson; charset=utf-8",
    )
    respuesta["Cache-Control"] = "no-cache"
    respuesta["X-Accel-Buffering"] = "no"  # Evita que un proxy acumule las partes.
    return respuesta
