"""Comando para probar el chat desde la terminal con una sola pregunta."""

import json
import os

from django.core.management.base import BaseCommand, CommandError
from openai import APIError, APIStatusError, OpenAI

from asistente.chat import ErrorChat, responder_pregunta
from asistente.errores import MENSAJE_CONEXION, explicar_error_http


class Command(BaseCommand):
    """manage.py chat_demo "pregunta": enseña la respuesta y la herramienta usada."""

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
            raise CommandError(explicar_error_http(error)) from error
        except APIError as error:
            raise CommandError(MENSAJE_CONEXION) from error
        except ErrorChat as error:
            raise CommandError(str(error)) from error

        if resultado["llamada"] is not None:
            self.stdout.write("\nLlamada y resultado de Python (para comprobar las cifras):")
            self.stdout.write(json.dumps(resultado["llamada"], ensure_ascii=False, indent=2))
        else:
            self.stdout.write("\nEl modelo no ha solicitado ninguna herramienta.")
        self.stdout.write("\nRespuesta del modelo:")
        self.stdout.write(resultado["respuesta"])
