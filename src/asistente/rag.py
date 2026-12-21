"""RAG hecho a mano: buscar en textos oficiales los trozos que responden a una pregunta.

Funciona como un examen con apuntes:
1. Cada trozo de texto se convierte en un vector (embedding) una sola vez.
2. Llega una pregunta y también se convierte en vector.
3. Se comparan con la similitud de coseno y se eligen los trozos más parecidos.
4. Esos trozos van al modelo con la orden de responder solo con ellos y citar la fuente.

Este archivo es núcleo de IA: lo escribe Aitor.
"""

import math

# Modelo de embeddings: convierte texto en vector. No es el del chat (gpt-4o-mini):
# los modelos de chat no hacen embeddings. Es el más barato de OpenAI.
MODELO_EMBEDDINGS = "text-embedding-3-small"

# Por debajo de esta similitud, el trozo no tiene que ver con la pregunta.
# Provisional: se ajustará con las evals cuando haya embeddings reales.
UMBRAL_SIMILITUD = 0.3


def similitud_coseno(a, b):
    """Dice cuánto se parecen dos vectores, de -1 (opuestos) a 1 (misma dirección).

    a y b son listas de números de la misma longitud. Solo importa hacia dónde
    apuntan, no su tamaño: [1, 2] y [2, 4] dan 1. Con embeddings de texto, un
    valor cercano a 1 significa «hablan de lo mismo».

    Lanza ValueError si las listas tienen distinta longitud o si alguna es
    todo ceros (un vector sin dirección no se puede comparar).
    """
    if len(a) != len(b):
        raise ValueError("Los vectores deben tener la misma dimensión.")
    dot_product = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        raise ValueError("No se puede calcular la similitud de coseno con un vector nulo.")
    return dot_product / (norm_a * norm_b)


def crear_embedding(cliente, texto):
    """Convierte un texto en su vector de significado (embedding) con la API de OpenAI.

    cliente es un cliente OpenAI ya creado (en las pruebas, uno simulado).
    Devuelve una lista de números (unos 1.500). Lanza ValueError si el texto
    está vacío, sin llamar a la API: sería pagar por un vector sin sentido.
    """
    if texto.strip() == "":
        raise ValueError("El texto no puede estar vacío para crear un embedding.")
    respuesta = cliente.embeddings.create(model=MODELO_EMBEDDINGS, input=texto)
    return respuesta.data[0].embedding


def buscar_fragmentos(cliente, pregunta, fragmentos_con_vectores, k=3):
    """Encuentra los k fragmentos que más se parecen a la pregunta.

    fragmentos_con_vectores es [(fragmento, vector), ...], como lo devuelve
    fragments.cargar_fragmentos_con_embeddings. Devuelve [(fragmento, puntuación), ...]
    ordenado de más a menos parecido, con como mucho k elementos.
    Lanza ValueError si k es menor que 1.
    """
    if k < 1:
        raise ValueError("k debe ser al menos 1.")
    embedding = crear_embedding(cliente, pregunta)
    similitudes = [(fragmento, similitud_coseno(embedding, vector)) for fragmento, vector in fragmentos_con_vectores]
    similitudes_ordenadas = sorted(similitudes, key=lambda par: par[1], reverse=True)
    return similitudes_ordenadas[:k]
