"""Demostración local de function calling con OpenAI y el planificador."""

import json
import os

from django.core.management.base import BaseCommand, CommandError
from openai import APIError, APIStatusError, OpenAI

from asistente.chat import ErrorChat, responder_pregunta


def _explicar_error_http(error):
    """Explica el estado sin volcar el cuerpo de la respuesta ni credenciales."""
    mensajes = {
        400: "OpenAI ha rechazado los parámetros. Revisa su compatibilidad con el modelo.",
        401: "OpenAI ha rechazado la clave. Comprueba OPENAI_API_KEY en tu .env local.",
        403: "Tu proyecto no tiene permiso para esta consulta. Revisa los permisos de la clave y del modelo.",
        404: "No se encuentra el recurso solicitado. Comprueba OPENAI_MODEL y su disponibilidad en tu cuenta.",
        429: "Se ha alcanzado un límite de uso. Revisa la cuota y los límites de tu proyecto en OpenAI.",
    }
    mensaje = mensajes.get(error.status_code, "OpenAI ha devuelto un error del servicio. Inténtalo más tarde.")
    if error.status_code == 429 and error.code == "insufficient_quota":
        mensaje = "La cuota o el saldo de la API son insuficientes. Revisa la facturación de tu proyecto en OpenAI."

    # Solo se muestran nombres de parámetros conocidos, nunca texto arbitrario
    # recibido en el error: podría incluir datos de la petición del usuario.
    parametros_conocidos = {
        "model", "reasoning", "reasoning.effort", "include", "tools",
        "tools[0].parameters", "max_output_tokens", "tool_choice", "parallel_tool_calls",
    }
    if error.param in parametros_conocidos:
        mensaje += f" Parámetro: {error.param}."
    return f"HTTP {error.status_code}: {mensaje} La petición no se ha reintentado."


class Command(BaseCommand):
    """Permite observar una pregunta completa sin preparar todavía el frontal."""

    help = "Pregunta al asistente y muestra la llamada a Python y la respuesta del modelo. Usa la API de pago."

    def add_arguments(self, parser):
        """Recibe una única pregunta, escrita entre comillas en la terminal."""
        parser.add_argument("pregunta", help="Pregunta sobre dos horas consecutivas de un mismo día.")

    def handle(self, *args, **options):
        """Lee la configuración privada al ejecutar y presenta los resultados por separado."""
        clave = os.environ.get("OPENAI_API_KEY", "").strip()
        modelo = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
        if not clave:
            raise CommandError("Falta OPENAI_API_KEY. Añádela a tu .env local sin compartir su valor.")
        if not modelo:
            raise CommandError("OPENAI_MODEL no puede estar vacío.")

        self.stdout.write(f"Modelo: {modelo}. Máximo: dos peticiones y una llamada a Python.")
        try:
            # Sin reintentos automáticos: una petición fallida se explica al usuario.
            with OpenAI(api_key=clave, timeout=30.0, max_retries=0) as cliente:
                resultado = responder_pregunta(options["pregunta"], cliente, modelo)
        except APIStatusError as error:
            raise CommandError(_explicar_error_http(error)) from error
        except APIError as error:
            raise CommandError(
                "No se ha podido completar la conexión con OpenAI. Revisa la conexión "
                "y vuelve a intentarlo; la petición no se ha reintentado."
            ) from error
        except ErrorChat as error:
            raise CommandError(str(error)) from error

        if resultado["llamada"] is not None:
            self.stdout.write("\nLlamada y resultado de Python (para comprobar las cifras):")
            self.stdout.write(json.dumps(resultado["llamada"], ensure_ascii=False, indent=2))
        else:
            self.stdout.write("\nEl modelo no ha solicitado ninguna herramienta.")
        self.stdout.write("\nRespuesta del modelo:")
        self.stdout.write(resultado["respuesta"])
