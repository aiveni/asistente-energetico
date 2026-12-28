"""Pruebas de la búsqueda híbrida (palabras con BM25 + vectores), sin llamar a la API."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from asistente.rag import buscar_fragmentos_hibrida, palabras_clave, puntuar_bm25, similitud_coseno


def _cliente(embedding):
    """Cliente OpenAI simulado que devuelve siempre el mismo embedding."""
    cliente = Mock()
    cliente.embeddings.create.return_value = SimpleNamespace(data=[SimpleNamespace(embedding=embedding)])
    return cliente


def _fragmento(id_, titulo, texto):
    """Fragmento mínimo con los campos que usa la búsqueda."""
    return {"id": id_, "titulo": titulo, "texto": texto}


class TestPalabrasClave(unittest.TestCase):
    """Las palabras se limpian igual en la pregunta y en los apuntes."""

    def test_quita_tildes_mayusculas_y_palabras_vacias(self):
        """«¿Hay alguna ayuda para pagar la luz?» se queda en lo que importa."""
        self.assertEqual(palabras_clave("¿Hay alguna AYUDA para pagar la luz?"), ["ayuda", "pagar"])

    def test_recorta_para_juntar_formas_de_la_misma_palabra(self):
        """«ayudas» y «ayuda», «cobran» y «cobra» cuentan como la misma palabra."""
        self.assertEqual(palabras_clave("ayudas"), palabras_clave("ayuda"))
        self.assertEqual(palabras_clave("cobran"), palabras_clave("cobra"))

    def test_factura_y_luz_no_cuentan(self):
        """Salen en casi todos los apuntes: añadirlas a la búsqueda no ayuda a elegir."""
        self.assertEqual(palabras_clave("¿Qué es la punta en la factura de luz?"), ["punta"])

    def test_texto_sin_palabras_utiles(self):
        """Una pregunta solo con palabras vacías no busca nada."""
        self.assertEqual(palabras_clave("¿Y eso qué es?"), [])


class TestBM25(unittest.TestCase):
    """BM25 premia las palabras raras y no se fía de un texto solo por ser largo."""

    def test_sin_palabras_en_comun_da_cero(self):
        """Un texto que no comparte ninguna palabra no puntúa."""
        self.assertEqual(puntuar_bm25("bono social", ["el contador de casa"]), [0.0])

    def test_la_palabra_rara_pesa_mas(self):
        """«bono» solo sale en un texto; «casa» en los tres: gana el del bono."""
        textos = ["bono social para casa", "potencia de casa", "energía de casa"]
        puntos = puntuar_bm25("bono casa", textos)
        self.assertGreater(puntos[0], puntos[1])
        self.assertEqual(puntos[1], puntos[2])

    def test_sin_textos(self):
        """Sin apuntes no hay nada que puntuar."""
        self.assertEqual(puntuar_bm25("bono", []), [])


class TestBusquedaHibrida(unittest.TestCase):
    """Mezcla los puestos de vectores y palabras; la puntuación sigue siendo el coseno."""

    def setUp(self):
        """Cuatro apuntes: por vectores, «bono» queda el último."""
        self.potencia = _fragmento("potencia", "Término de potencia", "Pagas los kW contratados.")
        self.energia = _fragmento("energia", "Término de energía", "Pagas los kWh consumidos.")
        self.peajes = _fragmento("peajes", "Peajes y cargos", "Pagan las redes.")
        self.bono = _fragmento("bono", "Bono social", "Descuento y ayuda para hogares vulnerables.")
        self.apuntes = [
            (self.potencia, [1.0, 0.0]),
            (self.energia, [0.9, 0.1]),
            (self.peajes, [0.8, 0.2]),
            (self.bono, [0.5, 0.5]),
        ]
        self.cliente = _cliente([1.0, 0.05])

    def test_una_palabra_rara_rescata_un_apunte(self):
        """Solo con vectores, «bono» se quedaba fuera; la palabra «ayuda» lo mete entre los 3."""
        encontrados = buscar_fragmentos_hibrida(self.cliente, "¿hay alguna ayuda?", self.apuntes)
        self.assertIn("bono", [f["id"] for f, _ in encontrados])

    def test_sin_palabras_en_comun_manda_el_vector(self):
        """Si ninguna palabra coincide, el orden es el de los vectores."""
        encontrados = buscar_fragmentos_hibrida(self.cliente, "¿qué pasa?", self.apuntes)
        self.assertEqual([f["id"] for f, _ in encontrados], ["potencia", "energia", "peajes"])

    def test_la_puntuacion_es_el_coseno(self):
        """La puntuación que vuelve es el coseno, para que el umbral siga funcionando."""
        encontrados = buscar_fragmentos_hibrida(self.cliente, "¿hay alguna ayuda?", self.apuntes)
        bono = next(p for f, p in encontrados if f["id"] == "bono")
        self.assertAlmostEqual(bono, similitud_coseno([1.0, 0.05], [0.5, 0.5]))

    def test_devuelve_como_mucho_k(self):
        """Con k=2 solo vuelven dos."""
        self.assertEqual(len(buscar_fragmentos_hibrida(self.cliente, "ayuda", self.apuntes, k=2)), 2)

    def test_una_sola_llamada_a_la_api(self):
        """La parte de palabras es Python: solo se paga el embedding de la pregunta."""
        buscar_fragmentos_hibrida(self.cliente, "ayuda", self.apuntes)
        self.cliente.embeddings.create.assert_called_once()

    def test_rechaza_k_menor_que_1(self):
        """Pedir 0 fragmentos no tiene sentido."""
        with self.assertRaises(ValueError):
            buscar_fragmentos_hibrida(self.cliente, "ayuda", self.apuntes, k=0)


if __name__ == "__main__":
    unittest.main()
