"""RAG hecho a mano: buscar en textos oficiales los trozos que responden a una pregunta.

Funciona como un examen con apuntes:
1. Cada trozo de texto se convierte en un vector (embedding) una sola vez.
2. Llega una pregunta y también se convierte en vector.
3. Se comparan con la similitud de coseno y se eligen los trozos más parecidos.
4. Esos trozos van al modelo con la orden de responder solo con ellos y citar la fuente.

Búsqueda híbrida (28-12-2026): los vectores captan el sentido, pero fallan con
frases coloquiales («ayudas para pagar la luz» no se acercaba al bono social).
Por eso también se buscan las palabras de la pregunta con BM25 y las dos listas
se mezclan por puestos (Reciprocal Rank Fusion).

Este archivo es núcleo de IA: lo escribe Aitor (la búsqueda híbrida la escribió
Claude a petición suya).
"""

import math
import re
import unicodedata
from collections import Counter

# Modelo de embeddings: convierte texto en vector. No es el del chat (gpt-4o-mini):
# los modelos de chat no hacen embeddings. Es el más barato de OpenAI.
MODELO_EMBEDDINGS = "text-embedding-3-small"

# Por debajo de esta similitud, el trozo no tiene que ver con la pregunta.
# Provisional: se ajustará con las evals cuando haya embeddings reales.
UMBRAL_SIMILITUD = 0.3

# BM25: k1 dice cuánto cuenta repetir una palabra (se satura) y b cuánto se
# penaliza un texto largo. Son los valores habituales.
BM25_K1 = 1.5
BM25_B = 0.75
# Reciprocal Rank Fusion: cada lista aporta 1 / (RRF_K + puesto). 60 es el valor
# del artículo original; suaviza para que ningún puesto pese demasiado.
RRF_K = 60
# Cada palabra se recorta a este largo para que «ayudas» y «ayuda» o «cobran» y
# «cobra» coincidan. Se probó también a quitar terminaciones («llamo» = «llamar»),
# pero juntaba «punta» con «punto» (CUPS) y acertaba lo mismo.
LARGO_RAIZ = 5

# Palabras que salen en casi todo y no dicen de qué trata la pregunta.
PALABRAS_VACIAS = frozenset("""
a al algo algun alguna alguno algunas algunos ante antes aqui asi aunque cada como con
contra cual cuales cuando cuanto de del desde donde dos el ella ellas ellos en entre era
es esa ese eso esta estas este esto estos estoy fue ha hay he la las le les lo los mas
me mi mis mucho muy no nos o otra otro para pero poco por porque pone que quien se sea
ser si sin sobre son su sus tambien te tengo ti tiene tienen tu tus un una uno unos y ya
yo todo toda todos todas mes vez ido factura luz
""".split())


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


def palabras_clave(texto):
    """Parte un texto en raíces de palabra para buscar por palabras.

    Pasa a minúsculas, quita tildes y palabras vacías, y recorta cada palabra a
    LARGO_RAIZ letras: «Ayudas para pagar la luz» -> ["ayuda", "pagar"].
    «factura» y «luz» cuentan como vacías: salen en casi todos los apuntes y
    empujaban la búsqueda hacia los de potencia y energía.
    """
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [palabra[:LARGO_RAIZ] for palabra in re.findall(r"[a-z0-9]+", sin_tildes)
            if palabra not in PALABRAS_VACIAS and len(palabra) > 1]


def puntuar_bm25(pregunta, textos):
    """Puntúa cada texto según las palabras de la pregunta que contiene (BM25).

    Una palabra cuenta más si es rara entre los textos (idf) y si se repite en
    ese texto, con un tope (k1). Devuelve una lista de puntuaciones en el mismo
    orden que textos; 0 si no comparte ninguna palabra.
    """
    documentos = [palabras_clave(texto) for texto in textos]
    if not documentos:
        return []
    largo_medio = sum(len(doc) for doc in documentos) / len(documentos) or 1
    con_palabra = Counter(palabra for doc in documentos for palabra in set(doc))
    total = len(documentos)
    puntuaciones = []
    for doc in documentos:
        veces = Counter(doc)
        puntuacion = 0.0
        for palabra in set(palabras_clave(pregunta)):
            if palabra not in veces:
                continue
            idf = math.log(1 + (total - con_palabra[palabra] + 0.5) / (con_palabra[palabra] + 0.5))
            tf = veces[palabra]
            puntuacion += idf * tf * (BM25_K1 + 1) / (tf + BM25_K1 * (1 - BM25_B + BM25_B * len(doc) / largo_medio))
        puntuaciones.append(puntuacion)
    return puntuaciones


def buscar_fragmentos_hibrida(cliente, pregunta, fragmentos_con_vectores, k=3):
    """Como buscar_fragmentos, pero mezclando vectores y palabras (búsqueda híbrida).

    Ordena los fragmentos por su puesto en las dos listas (Reciprocal Rank
    Fusion): un fragmento sube si sale bien en cualquiera de ellas. Devuelve
    [(fragmento, similitud de coseno), ...] con como mucho k elementos: la
    puntuación sigue siendo la de los vectores, para que UMBRAL_SIMILITUD siga
    descartando lo que no tiene que ver aunque comparta alguna palabra.
    """
    if k < 1:
        raise ValueError("k debe ser al menos 1.")
    embedding = crear_embedding(cliente, pregunta)
    similitudes = [similitud_coseno(embedding, vector) for _, vector in fragmentos_con_vectores]
    bm25 = puntuar_bm25(pregunta, [f"{f['titulo']}. {f['texto']}" for f, _ in fragmentos_con_vectores])

    indices = range(len(fragmentos_con_vectores))
    puesto_vectores = {i: puesto for puesto, i in enumerate(sorted(indices, key=lambda i: -similitudes[i]), 1)}
    puesto_palabras = {i: puesto for puesto, i in enumerate(sorted(indices, key=lambda i: -bm25[i]), 1)}

    def fusion(i):
        """Suma de 1 / (RRF_K + puesto); la lista de palabras solo cuenta si hubo coincidencia."""
        valor = 1 / (RRF_K + puesto_vectores[i])
        if bm25[i] > 0:
            valor += 1 / (RRF_K + puesto_palabras[i])
        return valor

    orden = sorted(indices, key=lambda i: (-fusion(i), -similitudes[i]))
    return [(fragmentos_con_vectores[i][0], similitudes[i]) for i in orden[:k]]

