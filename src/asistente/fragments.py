"""Los «apuntes» del RAG: trozos cortos sobre la factura, cada uno con su fuente oficial.

Están escritos a mano, con palabras propias y sin cifras que caducan (tipos de
IVA, euros por kW): si una cifra cambiara, el chat respondería mal citando una
fuente. En el alcance medio se sustituirán por documentos oficiales cargados
de los PDF con LangChain.
"""

import json
from pathlib import Path

RUTA_FRAGMENTOS = Path(__file__).parent / "data" / "fragments.json"
CAMPOS = ("id", "titulo", "texto", "fuente", "url")


def cargar_fragmentos(ruta=RUTA_FRAGMENTOS):
    """Lee los fragmentos y comprueba que cada uno tiene todo lo necesario para citarse.

    Devuelve una lista de diccionarios con id, titulo, texto, fuente y url.
    Lanza ValueError si falta un campo, hay ids repetidos o un enlace no es https.
    """
    fragmentos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if not isinstance(fragmentos, list) or not fragmentos:
        raise ValueError("El archivo de fragmentos debe ser una lista no vacía.")

    vistos = set()
    for fragmento in fragmentos:
        for campo in CAMPOS:
            valor = fragmento.get(campo) if isinstance(fragmento, dict) else None
            if not isinstance(valor, str) or not valor.strip():
                raise ValueError(f"Un fragmento no tiene «{campo}».")
        if fragmento["id"] in vistos:
            raise ValueError(f"El id «{fragmento['id']}» está repetido.")
        if not fragmento["url"].startswith("https://"):
            raise ValueError(f"El enlace de «{fragmento['id']}» debe empezar por https://.")
        vistos.add(fragmento["id"])

    return fragmentos
