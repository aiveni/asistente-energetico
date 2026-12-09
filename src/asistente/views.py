"""Chat del asistente: página informativa sin sesión y conversación con sesión."""

import os

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from openai import APIError, APIStatusError, OpenAI

from .chat import ErrorChat, actualizar_historial, responder_pregunta
from .errores import MENSAJE_CONEXION, explicar_error_http
from .forms import FormularioPregunta

CLAVE_HISTORIAL = "asistente_historial"
CLAVE_PREGUNTAS = "asistente_preguntas"
# Tope de preguntas por conversación: limita el gasto total de una sesión.
MAXIMO_PREGUNTAS = 20


class ErrorConfiguracion(Exception):
    """Falta la configuración privada necesaria para consultar al modelo."""


def _consultar_modelo(pregunta, historial):
    """Crea un cliente sin reintentos y pregunta al modelo con la memoria actual."""
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    modelo = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
    if not clave or not modelo:
        raise ErrorConfiguracion("El chat no está configurado: faltan OPENAI_API_KEY u OPENAI_MODEL en el .env.")
    with OpenAI(api_key=clave, timeout=30.0, max_retries=0) as cliente:
        return responder_pregunta(pregunta, cliente, modelo, historial)


@require_http_methods(["GET", "POST"])
def chat(request):
    """Muestra la información pública o, con sesión iniciada, la conversación.

    La memoria vive en la sesión de Django: solo preguntas y respuestas de texto.
    Tras una respuesta correcta se redirige (POST/redirect/GET) para que recargar
    la página no repita una consulta de pago.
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
            error = "Has llegado al máximo de preguntas de esta conversación. Empieza una nueva."
        elif formulario.is_valid():
            pregunta = formulario.cleaned_data["pregunta"]
            try:
                resultado = _consultar_modelo(pregunta, historial)
            except ErrorConfiguracion as fallo:
                error = str(fallo)
            except APIStatusError as fallo:
                error = explicar_error_http(fallo)
            except APIError:
                error = MENSAJE_CONEXION
            except ErrorChat as fallo:
                error = str(fallo)
            else:
                request.session[CLAVE_HISTORIAL] = actualizar_historial(
                    historial, pregunta, resultado["respuesta"],
                )
                request.session[CLAVE_PREGUNTAS] = preguntas + 1
                return redirect("asistente:chat")

    return render(request, "asistente/conversation.html", {
        "historial": historial,
        "formulario": formulario,
        "error": error,
        "restantes": max(MAXIMO_PREGUNTAS - preguntas, 0),
    })
