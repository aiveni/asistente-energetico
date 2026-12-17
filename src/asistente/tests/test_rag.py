"""Pruebas del RAG hecho a mano, sin llamar a la API."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from asistente.rag import (
    MODELO_EMBEDDINGS,
    buscar_fragmentos,
    crear_embedding,
    similitud_coseno,
)


class TestSimilitudCoseno(unittest.TestCase):
    """El coseno mide hacia dónde apuntan dos vectores, no su tamaño."""

    def test_vectores_iguales_dan_1(self):
        """Un texto comparado consigo mismo es lo más parecido posible."""
        self.assertAlmostEqual(similitud_coseno([1, 2, 3], [1, 2, 3]), 1.0)

    def test_el_tamano_no_importa(self):
        """[1, 2] y [2, 4] apuntan igual: misma dirección, distinto largo."""
        self.assertAlmostEqual(similitud_coseno([1, 2], [2, 4]), 1.0)

    def test_perpendiculares_dan_0(self):
        """Nada en común: un eje frente al otro."""
        self.assertAlmostEqual(similitud_coseno([1, 0], [0, 1]), 0.0)

    def test_opuestos_dan_menos_1(self):
        """Direcciones contrarias."""
        self.assertAlmostEqual(similitud_coseno([1, 2], [-1, -2]), -1.0)

    def test_valor_intermedio(self):
        """[1, 0] y [1, 1] forman 45°: coseno de 45° ≈ 0,7071."""
        self.assertAlmostEqual(similitud_coseno([1, 0], [1, 1]), 0.70710678, places=6)

    def test_devuelve_float(self):
        """Aunque entren enteros, el resultado es un número decimal."""
        self.assertIsInstance(similitud_coseno([1, 0], [1, 1]), float)

    def test_rechaza_longitudes_distintas(self):
        """No se pueden comparar vectores de tamaños distintos."""
        with self.assertRaises(ValueError):
            similitud_coseno([1, 2, 3], [1, 2])

    def test_rechaza_vector_de_ceros(self):
        """Un vector todo ceros no tiene dirección: dividiría entre 0."""
        for a, b in (([0, 0], [1, 2]), ([1, 2], [0, 0])):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                similitud_coseno(a, b)


class TestCrearEmbedding(unittest.TestCase):
    """La llamada a la API se simula: estas pruebas no gastan saldo."""

    def setUp(self):
        """Un cliente falso que responde como la API de embeddings."""
        self.cliente = Mock()
        self.cliente.embeddings.create.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.1, 0.2, 0.3])]
        )

    def test_devuelve_el_vector_de_la_respuesta(self):
        """El vector está en data[0].embedding."""
        self.assertEqual(crear_embedding(self.cliente, "¿Qué es el CUPS?"), [0.1, 0.2, 0.3])

    def test_usa_el_modelo_de_embeddings_y_el_texto(self):
        """Se pide con el modelo barato de embeddings, no con el del chat."""
        crear_embedding(self.cliente, "¿Qué es el CUPS?")
        self.cliente.embeddings.create.assert_called_once_with(
            model=MODELO_EMBEDDINGS, input="¿Qué es el CUPS?"
        )

    def test_texto_vacio_no_llama_a_la_api(self):
        """Un texto vacío es un error y no se paga por él."""
        for texto in ("", "   "):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                crear_embedding(self.cliente, texto)
        self.cliente.embeddings.create.assert_not_called()



class TestBuscarFragmentos(unittest.TestCase):
    """La búsqueda junta el embedding de la pregunta y el coseno. API simulada."""

    def setUp(self):
        """Tres fragmentos con vectores de juguete y una pregunta que apunta a «potencia»."""
        self.potencia = {"id": "potencia"}
        self.cups = {"id": "cups"}
        self.mezcla = {"id": "mezcla"}
        self.fragmentos = [
            (self.cups, [0.0, 1.0]),
            (self.potencia, [1.0, 0.0]),
            (self.mezcla, [0.7, 0.7]),
        ]
        self.cliente = Mock()
        self.cliente.embeddings.create.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=[1.0, 0.1])]
        )

    def test_ordena_de_mas_a_menos_parecido(self):
        """La pregunta apunta casi igual que «potencia», luego «mezcla», luego «cups»."""
        resultado = buscar_fragmentos(self.cliente, "¿Por qué pago si no gasto?", self.fragmentos)
        self.assertEqual([f["id"] for f, _ in resultado], ["potencia", "mezcla", "cups"])
        puntuaciones = [p for _, p in resultado]
        self.assertEqual(puntuaciones, sorted(puntuaciones, reverse=True))

    def test_devuelve_como_mucho_k(self):
        """Con k=2 solo vuelven los dos mejores."""
        resultado = buscar_fragmentos(self.cliente, "pregunta", self.fragmentos, k=2)
        self.assertEqual([f["id"] for f, _ in resultado], ["potencia", "mezcla"])

    def test_la_puntuacion_es_el_coseno(self):
        """La puntuación de «potencia» es el coseno entre [1, 0.1] y [1, 0]."""
        resultado = buscar_fragmentos(self.cliente, "pregunta", self.fragmentos)
        self.assertAlmostEqual(resultado[0][1], similitud_coseno([1.0, 0.1], [1.0, 0.0]))

    def test_una_sola_llamada_a_la_api(self):
        """Solo se paga el embedding de la pregunta: los fragmentos ya traen el suyo."""
        buscar_fragmentos(self.cliente, "pregunta", self.fragmentos)
        self.cliente.embeddings.create.assert_called_once()

    def test_rechaza_k_menor_que_1(self):
        """Pedir 0 fragmentos no tiene sentido."""
        with self.assertRaises(ValueError):
            buscar_fragmentos(self.cliente, "pregunta", self.fragmentos, k=0)


if __name__ == "__main__":
    unittest.main()
