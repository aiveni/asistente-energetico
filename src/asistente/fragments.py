"""Los «apuntes» del RAG: trozos cortos sobre la factura, cada uno con su fuente oficial.

Están escritos a mano, con palabras propias y sin cifras que caducan (tipos de
IVA, euros por kW): si una cifra cambiara, el chat respondería mal citando una
fuente. En el alcance medio se sustituirán por documentos oficiales cargados
de los PDF con LangChain.
"""

import hashlib
import json
from datetime import date
from pathlib import Path

RUTA_FRAGMENTOS = Path(__file__).parent / "data" / "fragments.json"
RUTA_EMBEDDINGS = Path(__file__).parent / "data" / "embeddings.json"
CAMPOS = ("id", "titulo", "texto", "fuente", "url", "revisado")


def cargar_fragmentos(ruta=RUTA_FRAGMENTOS):
    """Lee los fragmentos y comprueba que cada uno tiene todo lo necesario para citarse.

    Devuelve una lista de diccionarios con id, titulo, texto, fuente, url y
    revisado (fecha AAAA-MM-DD en que se comprobó la fuente, para citarla).
    Lanza ValueError si falta un campo, hay ids repetidos, un enlace no es https
    o la fecha de revisión no es válida.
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
        try:
            date.fromisoformat(fragmento["revisado"])
        except ValueError:
            raise ValueError(f"La fecha de revisión de «{fragmento['id']}» debe ser AAAA-MM-DD.") from None
        vistos.add(fragmento["id"])

    return fragmentos


def texto_para_embedding(fragmento):
    """El texto que se convierte en vector: título y contenido juntos.

    El título ayuda a la búsqueda («Código CUPS» se parece a «¿qué es el CUPS?»).
    """
    return f"{fragmento['titulo']}\n{fragmento['texto']}"


def huella(fragmento):
    """Resumen corto del texto: si el texto cambia, cambia la huella.

    Sirve para detectar embeddings viejos: si alguien edita un fragmento y no
    vuelve a calcular su vector, la búsqueda usaría el significado anterior.
    """
    return hashlib.sha256(texto_para_embedding(fragmento).encode("utf-8")).hexdigest()[:16]


def cargar_fragmentos_con_embeddings(modelo, ruta_fragmentos=RUTA_FRAGMENTOS,
                                     ruta_embeddings=RUTA_EMBEDDINGS):
    """Devuelve [(fragmento, vector), ...] listo para buscar.

    Lanza ValueError si falta el archivo de embeddings, si se hizo con otro
    modelo, si falta algún fragmento o si un texto ha cambiado desde entonces.
    En todos los casos la solución es: uv run python manage.py crear_embeddings.
    """
    aviso = " Ejecuta: uv run python manage.py crear_embeddings"
    fragmentos = cargar_fragmentos(ruta_fragmentos)
    ruta_embeddings = Path(ruta_embeddings)
    if not ruta_embeddings.exists():
        raise ValueError("Aún no hay embeddings." + aviso)

    datos = json.loads(ruta_embeddings.read_text(encoding="utf-8"))
    if datos.get("modelo") != modelo:
        raise ValueError("Los embeddings se calcularon con otro modelo." + aviso)

    vectores = datos.get("vectores", {})
    resultado = []
    for fragmento in fragmentos:
        guardado = vectores.get(fragmento["id"])
        if guardado is None:
            raise ValueError(f"Falta el embedding de «{fragmento['id']}».{aviso}")
        if guardado.get("huella") != huella(fragmento):
            raise ValueError(f"El texto de «{fragmento['id']}» ha cambiado.{aviso}")
        resultado.append((fragmento, guardado["vector"]))
    return resultado
