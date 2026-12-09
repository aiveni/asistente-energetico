"""Chatbot mínimo por terminal, con memoria, usando la API Responses de OpenAI.

Script de aprendizaje, fuera de Django. Desde la raíz del proyecto:

    uv run python aprendizaje/chat_minimo.py

Escribe "salir" o pulsa Ctrl+C para terminar. Cada turno es una consulta de pago.
"""

import os

from dotenv import load_dotenv
from openai import APIError, APIStatusError, OpenAI

INSTRUCCIONES = "Eres un asistente breve y amable. Responde siempre en español."


def _explicar_error_http(error):
    """Genera un mensaje entendible para un error HTTP de la API."""
    status_code = error.status_code
    if status_code == 401:
        return "La clave de OpenAI no es válida. Revisa OPENAI_API_KEY."
    if status_code == 429:
        return "Se ha alcanzado un límite de uso de OpenAI. Inténtalo más tarde."
    if status_code >= 500:
        return "OpenAI ha tenido un problema temporal. Inténtalo más tarde."
    return f"OpenAI ha rechazado la petición (HTTP {status_code}). Revisa la configuración."


def main():
    """Lee la configuración, abre el cliente una vez y mantiene la conversación."""
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "").strip()
    if not api_key:
        print("Falta OPENAI_API_KEY. Añádela a tu .env local sin compartir su valor.")
        return
    if not model:
        print("OPENAI_MODEL no puede estar vacío.")
        return

    cliente = OpenAI(api_key=api_key, timeout=20, max_retries=0)
    history = []

    while True:
        try:
            pregunta = input("\nTú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nHasta luego.")
            return
        if not pregunta:
            continue
        if pregunta.lower() == "salir":
            print("Hasta luego.")
            return

        # La pregunta aún no entra en el historial: solo se guarda si hay respuesta.
        try:
            respuesta = cliente.responses.create(
                model=model,
                instructions=INSTRUCCIONES,
                input=history + [{"role": "user", "content": pregunta}],
                store=False,
                max_output_tokens=1000,
                stream=True,
            )
            # El texto se imprime a trozos; la respuesta entera llega en el último evento.
            final = None
            print("IA: ", end="")
            for evento in respuesta:
                if evento.type == "response.output_text.delta":
                    print(evento.delta, end="", flush=True)
                elif evento.type == "response.completed":
                    final = evento.response
            print()  # Salto de línea tras la respuesta completa.
        except APIStatusError as error:
            # Si falla, se explica y se vuelve a preguntar sin tocar el historial.
            print(_explicar_error_http(error))
            continue
        except APIError as error:
            print(
                "No se ha podido completar la conexión con OpenAI. Revisa la conexión "
                f"y vuelve a intentarlo; la petición no se ha reintentado. Error: {error}"
            )
            continue

        if final is None:
            print("El modelo no ha terminado la respuesta. Prueba con una pregunta más sencilla.")
            continue

        history.append({"role": "user", "content": pregunta})
        history.append({"role": "assistant", "content": final.output_text})


if __name__ == "__main__":
    main()
