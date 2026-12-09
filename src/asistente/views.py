"""Chat del asistente: página informativa sin sesión y conversación con sesión."""

import json
import os

from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from openai import APIError, APIStatusError, OpenAI

from .chat import ErrorChat, actualizar_historial, responder_pregunta, responder_pregunta_en_stream
from .errores import MENSAJE_CONEXION, explicar_error_http
from .forms import FormularioPregunta

CLAVE_HISTORIAL = "asistente_historial"
CLAVE_PREGUNTAS = "asistente_preguntas"
# Tope de preguntas por conversación: limita el gasto total de una sesión.
MAXIMO_PREGUNTAS = 20
MENSAJE_LIMITE = "Has llegado al máximo de preguntas de esta conversación. Empieza una nueva."


class ErrorConfiguracion(Exception):
    """Falta la configuración privada necesaria para consultar al modelo."""


def _configuracion():
    """Lee la clave y el modelo al usarlos, nunca al importar el módulo."""
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    modelo = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
    if not clave or not modelo:
        raise ErrorConfiguracion("El chat no está configurado: faltan OPENAI_API_KEY u OPENAI_MODEL en el .env.")
    return clave, modelo


def _cliente(clave):
    """Crea un cliente sin reintentos: un fallo se explica, no se repite pagando."""
    return OpenAI(api_key=clave, timeout=30.0, max_retries=0)


def _consultar_modelo(pregunta, historial):
    """Pregunta al modelo con la memoria actual y espera la respuesta completa."""
    clave, modelo = _configuracion()
    with _cliente(clave) as cliente:
        return responder_pregunta(pregunta, cliente, modelo, historial)


def _explicar_fallo(fallo):
    """Convierte cualquier fallo esperado del chat en un mensaje para el usuario."""
    if isinstance(fallo, APIStatusError):
        return explicar_error_http(fallo)
    if isinstance(fallo, APIError):
        return MENSAJE_CONEXION
    return str(fallo)


def _guardar_turno(request, historial, preguntas, pregunta, respuesta):
    """Guarda el turno completado en la memoria y cuenta la pregunta."""
    request.session[CLAVE_HISTORIAL] = actualizar_historial(historial, pregunta, respuesta)
    request.session[CLAVE_PREGUNTAS] = preguntas + 1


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
    preguntas = request.session.get(CLAVE_PREGUNTAS, 0)
    formulario = FormularioPregunta()
    error = None

    if request.method == "POST" and "reiniciar" in request.POST:
        request.session.pop(CLAVE_HISTORIAL, None)
        request.session.pop(CLAVE_PREGUNTAS, None)
        return redirect("asistente:chat")

    if request.method == "POST":
        formulario = FormularioPregunta(request.POST)
        if preguntas >= MAXIMO_PREGUNTAS:
            error = MENSAJE_LIMITE
        elif formulario.is_valid():
            pregunta = formulario.cleaned_data["pregunta"]
            try:
                resultado = _consultar_modelo(pregunta, historial)
            except (ErrorConfiguracion, APIError, ErrorChat) as fallo:
                error = _explicar_fallo(fallo)
            else:
                _guardar_turno(request, historial, preguntas, pregunta, resultado["respuesta"])
                return redirect("asistente:chat")

    return render(request, "asistente/conversation.html", {
        "historial": historial,
        "formulario": formulario,
        "error": error,
        "restantes": max(MAXIMO_PREGUNTAS - preguntas, 0),
    })


def _linea(**datos):
    """Una línea JSON por evento (NDJSON): el navegador las lee una a una."""
    return json.dumps(datos, ensure_ascii=False) + "\n"


def _transmitir(request, clave, modelo, pregunta, historial, preguntas):
    """Generador de la respuesta en partes: texto, y al final fin o error.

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

    _guardar_turno(request, historial, preguntas, pregunta, resultado["respuesta"])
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
    preguntas = request.session.get(CLAVE_PREGUNTAS, 0)
    formulario = FormularioPregunta(request.POST)
    if preguntas >= MAXIMO_PREGUNTAS:
        return JsonResponse({"tipo": "error", "mensaje": MENSAJE_LIMITE}, status=400)
    if not formulario.is_valid():
        mensaje = " ".join(formulario.errors.get("pregunta", ["La pregunta no es válida."]))
        return JsonResponse({"tipo": "error", "mensaje": mensaje}, status=400)
    try:
        clave, modelo = _configuracion()
    except ErrorConfiguracion as fallo:
        return JsonResponse({"tipo": "error", "mensaje": str(fallo)}, status=400)

    respuesta = StreamingHttpResponse(
        _transmitir(request, clave, modelo, formulario.cleaned_data["pregunta"], historial, preguntas),
        content_type="application/x-ndjson; charset=utf-8",
    )
    respuesta["Cache-Control"] = "no-cache"
    respuesta["X-Accel-Buffering"] = "no"  # Evita que un proxy acumule las partes.
    return respuesta
