"""Comando para calcular una vez los embeddings de los apuntes del RAG y guardarlos."""

import json
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from openai import APIError, APIStatusError, OpenAI

from asistente.errores import MENSAJE_CONEXION, explicar_error_http
from asistente.fragments import RUTA_EMBEDDINGS, cargar_fragmentos, huella, texto_para_embedding
from asistente.rag import MODELO_EMBEDDINGS, crear_embedding


class Command(BaseCommand):
    """manage.py crear_embeddings: un vector por fragmento, guardado en data/embeddings.json."""

    help = "Calcula los embeddings de los apuntes del RAG. Usa la API de pago (menos de un céntimo)."

    def add_arguments(self, parser):
        """Permite guardar en otra ruta (lo usan las pruebas)."""
        parser.add_argument("--salida", default=str(RUTA_EMBEDDINGS))

    def handle(self, *args, **options):
        """Pide un embedding por fragmento y los guarda con su huella y el modelo usado.

        Se ejecuta a mano cuando cambian los fragmentos, no en cada pregunta:
        así cada pregunta solo paga el embedding de la propia pregunta.
        """
        clave = os.environ.get("OPENAI_API_KEY", "").strip()
        if not clave:
            raise CommandError("Falta OPENAI_API_KEY. Añádela a tu .env local sin compartir su valor.")

        fragmentos = cargar_fragmentos()
        self.stdout.write(f"{len(fragmentos)} fragmentos con {MODELO_EMBEDDINGS}: {len(fragmentos)} peticiones de pago.")
        vectores = {}
        try:
            with OpenAI(api_key=clave, timeout=30.0, max_retries=0) as cliente:
                for fragmento in fragmentos:
                    vector = crear_embedding(cliente, texto_para_embedding(fragmento))
                    # 6 decimales bastan para comparar y el archivo pesa la mitad.
                    vectores[fragmento["id"]] = {
                        "huella": huella(fragmento),
                        "vector": [round(numero, 6) for numero in vector],
                    }
                    self.stdout.write(f"  ✓ {fragmento['id']}")
        except APIStatusError as error:
            raise CommandError(explicar_error_http(error)) from error
        except APIError as error:
            raise CommandError(MENSAJE_CONEXION) from error

        salida = Path(options["salida"])
        salida.write_text(
            json.dumps({"modelo": MODELO_EMBEDDINGS, "vectores": vectores}),
            encoding="utf-8",
        )
        self.stdout.write(self.style.SUCCESS(f"Guardados en {salida.name}."))
