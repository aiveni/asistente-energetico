"""Examen del asistente: pasa los casos de casos.json al modelo real y da una nota.

Desde la raíz del proyecto:

    uv run python evals/ejecutar.py

Usa la API de pago: hasta dos peticiones al modelo por caso. Los precios son
ficticios y fijos, para que la nota solo cambie si cambia el comportamiento del bot.
"""

import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()  # Carga settings.py, que también lee el .env.

from openai import APIError, OpenAI  # noqa: E402

from asistente.chat import ErrorChat, responder_pregunta  # noqa: E402

CASOS = Path(__file__).with_name("casos.json")

# Precios ficticios en €/kWh para las 24 horas. Entre las 18 y las 22, la
# franja más barata es 19:00–21:00 (0.12 + 0.08 = 0.20 € para 1 kW).
PRECIOS_FIJOS = {hora: Decimal(precio) for hora, precio in enumerate([
    "0.10", "0.09", "0.08", "0.07", "0.07", "0.08", "0.11", "0.14",
    "0.16", "0.15", "0.13", "0.11", "0.10", "0.09", "0.10", "0.12",
    "0.14", "0.17", "0.20", "0.12", "0.08", "0.15", "0.13", "0.11",
])}


def puntuar(caso, resultado):
    """Decide si un caso aprueba comparando lo esperado con lo que ha pasado.

    Recibe:
        caso: un diccionario de casos.json, con las claves "debe_llamar",
            "argumentos", "debe_contener" y "no_debe_contener".
        resultado: lo que devuelve responder_pregunta:
            {"respuesta": "texto del modelo",
             "llamada": None o {"nombre": ..., "argumentos": {...}, "resultado": {...}}}

    Devuelve una lista de fallos en texto. Lista vacía = aprobado.
    """
    # 1. ¿Ha llamado a la herramienta cuando debía (y no cuando no debía)?
    check_llamada = (resultado["llamada"] is not None)
    if check_llamada != caso["debe_llamar"]:
        return [f"el modelo {'ha llamado' if check_llamada else 'no ha llamado'} a la herramienta, "
                f"pero el caso esperaba {'llamada' if caso['debe_llamar'] else 'sin llamada'}"]
    # 2. Si debía llamar, ¿los argumentos son exactamente los esperados?
    if caso["debe_llamar"]:
        argumentos_esperados = caso["argumentos"]
        argumentos_reales = resultado["llamada"]["argumentos"]
        if argumentos_esperados != argumentos_reales:
            return [f"los argumentos de la llamada no coinciden con lo esperado: "
                    f"esperado {argumentos_esperados}, real {argumentos_reales}"]
    # 3. ¿El texto contiene cada elemento de "debe_contener"?
    fallos = []
    for texto in caso["debe_contener"]:
        if texto not in resultado["respuesta"]:
            fallos.append(f"el texto no contiene lo esperado: {texto!r}")
    # 4. ¿El texto NO contiene ninguno de "no_debe_contener"?
    for texto in caso["no_debe_contener"]:
        if texto in resultado["respuesta"]:
            fallos.append(f"el texto contiene lo que no debía: {texto!r}")
    return fallos


def main():
    """Carga los casos, pide confirmación por el coste y muestra la nota."""
    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    modelo = os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
    if not clave:
        print("Falta OPENAI_API_KEY en tu .env local.")
        return

    print(f"{len(casos)} casos con {modelo}: hasta {2 * len(casos)} peticiones de pago.")
    if input("¿Continuar? (s/n): ").strip().lower() != "s":
        return

    aprobados = 0
    with OpenAI(api_key=clave, timeout=30.0, max_retries=0) as cliente, \
            patch("asistente.tools.obtener_precios_con_cache", return_value=PRECIOS_FIJOS):
        for caso in casos:
            try:
                resultado = responder_pregunta(caso["pregunta"], cliente, modelo)
                fallos = puntuar(caso, resultado)
            except ErrorChat as error:
                resultado, fallos = None, [f"el chat se ha detenido: {error}"]
            except APIError as error:
                print(f"\nError de la API en «{caso['id']}»; se para el examen: {error}")
                return

            if fallos:
                print(f"\n✗ {caso['id']}")
                for fallo in fallos:
                    print(f"    - {fallo}")
                if resultado:
                    print(f"    respuesta: {resultado['respuesta'][:200]!r}")
            else:
                aprobados += 1
                print(f"✓ {caso['id']}")

    print(f"\nNota: {aprobados}/{len(casos)}")


if __name__ == "__main__":
    main()
