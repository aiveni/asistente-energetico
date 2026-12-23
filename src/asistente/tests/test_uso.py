"""Pruebas del coste de cada respuesta y del registro de uso del chat."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from asistente.models import UsoChat
from asistente.uso import calcular_coste, preguntas_restantes, registrar_uso


class TestCalcularCoste(SimpleTestCase):
    """Entrada y salida tienen precios distintos; el resultado es Decimal exacto."""

    def test_un_millon_de_cada(self):
        """1 M de entrada (0,15 $) + 1 M de salida (0,60 $) = 0,75 $."""
        self.assertEqual(calcular_coste("gpt-4o-mini", 1_000_000, 1_000_000), Decimal("0.75"))

    def test_una_pregunta_normal(self):
        """2.000 de entrada y 300 de salida: 0,0003 + 0,00018 = 0,00048 $."""
        self.assertEqual(calcular_coste("gpt-4o-mini", 2000, 300), Decimal("0.00048"))

    def test_modelo_sin_precio_falla(self):
        """Mejor un error que apuntar 0 $ con un modelo que no conocemos."""
        with self.assertRaises(ValueError):
            calcular_coste("modelo-desconocido", 1, 1)


class TestRegistrarUso(TestCase):
    """Cada pregunta respondida deja una fila sin textos."""

    @classmethod
    def setUpTestData(cls):
        """Un usuario ficticio solo en la base de datos de pruebas."""
        cls.usuario = get_user_model().objects.create_user(
            username="usuario_uso", password="ClaveFicticia-SoloPruebas-2026!",
        )

    def test_apunta_tokens_coste_y_herramienta(self):
        """Con herramienta: dos peticiones y su nombre."""
        resultado = {"respuesta": "texto que no se guarda",
                     "llamada": {"nombre": "revisar_factura", "argumentos": {}, "resultado": {}},
                     "uso": {"peticiones": 2, "tokens_entrada": 2000, "tokens_salida": 300}}

        uso = registrar_uso(self.usuario, "gpt-4o-mini", resultado)

        uso.refresh_from_db()
        self.assertEqual(uso.coste_usd, Decimal("0.00048"))
        self.assertEqual((uso.peticiones, uso.herramienta), (2, "revisar_factura"))
        campos = {campo.name for campo in UsoChat._meta.get_fields()}
        self.assertFalse(campos & {"pregunta", "respuesta", "texto"})

    def test_las_restantes_bajan_y_no_son_negativas(self):
        """20 al día; con 25 apuntadas quedan 0, no −5."""
        resultado = {"llamada": None, "uso": {"peticiones": 1, "tokens_entrada": 1, "tokens_salida": 1}}
        registrar_uso(self.usuario, "gpt-4o-mini", resultado)
        self.assertEqual(preguntas_restantes(self.usuario), 19)
        for _ in range(24):
            registrar_uso(self.usuario, "gpt-4o-mini", resultado)
        self.assertEqual(preguntas_restantes(self.usuario), 0)
