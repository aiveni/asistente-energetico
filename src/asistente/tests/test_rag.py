"""Pruebas del RAG hecho a mano, sin llamar a la API."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from asistente.rag import MODELO_EMBEDDINGS, crear_embedding, similitud_coseno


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


if __name__ == "__main__":
    unittest.main()
