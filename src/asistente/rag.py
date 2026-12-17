"""RAG hecho a mano: buscar en textos oficiales los trozos que responden a una pregunta.

Funciona como un examen con apuntes:
1. Cada trozo de texto se convierte en un vector (embedding) una sola vez.
2. Llega una pregunta y también se convierte en vector.
3. Se comparan con la similitud de coseno y se eligen los trozos más parecidos.
4. Esos trozos van al modelo con la orden de responder solo con ellos y citar la fuente.

Este archivo es núcleo de IA: lo escribe Aitor.
"""

import math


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
