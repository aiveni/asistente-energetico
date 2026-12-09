"""Pruebas de peticiones estructuradas al planificador, sin modelos ni red real."""

import importlib
import json
from decimal import Decimal
from unittest.mock import patch

import httpx
from django.test import SimpleTestCase

from asistente import tools


class TestHerramientaPlanificador(SimpleTestCase):
    """Verifica el contrato, las cifras del motor y el rechazo de llamadas no permitidas."""

    def setUp(self):
        """Prepara una petición y precios ficticios verificables a mano."""
        self.argumentos = {"fecha": "2026-11-15", "inicio": 18, "fin": 22}
        self.precios = {18: Decimal("0.20"), 19: Decimal("0.12"),
                        20: Decimal("0.08"), 21: Decimal("0.15")}

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_devuelve_las_cifras_del_motor_con_unidades_y_formato_json(self, consulta):
        """La herramienta entrega 19–21 y 0,20 € de referencia sin calcular otra franja."""
        consulta.return_value = self.precios
        respuesta = tools.ejecutar_herramienta("buscar_franja_barata", self.argumentos)
        self.assertEqual(respuesta["estado"], "ok")
        resultado = respuesta["resultado"]
        self.assertEqual((resultado["inicio"], resultado["fin"]), (19, 21))
        self.assertEqual(resultado["coste_referencia_eur"], "0.20")
        self.assertEqual(resultado["precios_eur_kwh"], ["0.12", "0.08"])
        self.assertEqual(resultado["potencia_referencia_kw"], "1")
        self.assertEqual(resultado["energia_referencia_kwh"], "2")
        self.assertEqual(resultado["zona_horaria"], "Europe/Madrid")
        self.assertIn("no es una factura completa", resultado["alcance"])
        self.assertEqual(json.loads(json.dumps(respuesta)), respuesta)
        consulta.assert_called_once_with("2026-11-15")

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_respeta_los_limites_incluida_medianoche(self, consulta):
        """Las franjas 0–2 y 22–24 se representan con límites enteros correctos."""
        for inicio, fin in [(0, 2), (22, 24)]:
            with self.subTest(inicio=inicio):
                consulta.return_value = {inicio: Decimal("0.10"), inicio + 1: Decimal("0.20")}
                respuesta = tools.ejecutar_herramienta("buscar_franja_barata", {**self.argumentos, "inicio": inicio, "fin": fin})
                self.assertEqual(respuesta["estado"], "ok")
                self.assertEqual(respuesta["resultado"]["fin"], fin)
                self.assertEqual(respuesta["resultado"]["duracion_horas"], 2)

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_rechaza_argumentos_invalidos_antes_de_consultar(self, consulta):
        """El esquema anunciado no sustituye a la validación real de tipos, fecha y horario."""
        casos = [None, [], {}, json.dumps(self.argumentos),
                 {**self.argumentos, "comando": "extra"},
                 {**self.argumentos, "fecha": "20261115"},
                 {**self.argumentos, "fecha": "2026-02-30"},
                 {**self.argumentos, "fecha": None},
                 {**self.argumentos, "inicio": True},
                 {**self.argumentos, "fin": False},
                 {**self.argumentos, "inicio": 18.0},
                 {**self.argumentos, "inicio": "18"},
                 {**self.argumentos, "inicio": -1},
                 {**self.argumentos, "fin": 25},
                 {**self.argumentos, "fin": 19},
                 {**self.argumentos, "inicio": 22, "fin": 18},
                 {**self.argumentos, "inicio": 10 ** 5000}]
        for indice, argumentos in enumerate(casos):
            with self.subTest(caso=indice):
                respuesta = tools.ejecutar_herramienta("buscar_franja_barata", argumentos)
                self.assertEqual(respuesta["codigo"], "argumentos_invalidos")
                self.assertNotIn("resultado", respuesta)
        consulta.assert_not_called()

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_solo_permite_el_nombre_registrado(self, consulta):
        """Un nombre recibido no se evalúa ni permite acceder a otras funciones."""
        for nombre in ["__import__", "os.system", "leer_archivo", None, [], {}]:
            with self.subTest(nombre=nombre):
                respuesta = tools.ejecutar_herramienta(nombre, self.argumentos)
                self.assertEqual(respuesta["codigo"], "herramienta_no_disponible")
        consulta.assert_not_called()

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_fallos_de_precios_no_devuelven_cifras_ni_detalles_internos(self, consulta):
        """Errores HTTP, datos inválidos y precios incompletos generan errores estructurados."""
        for fallo, codigo in [(httpx.ConnectError("detalle-interno"), "consulta_fallida"),
                              (ValueError("detalle-interno"), "precios_no_disponibles")]:
            with self.subTest(codigo=codigo):
                consulta.side_effect = fallo
                respuesta = tools.ejecutar_herramienta("buscar_franja_barata", self.argumentos)
                self.assertEqual(respuesta["estado"], "error")
                self.assertEqual(respuesta["codigo"], codigo)
                self.assertNotIn("resultado", respuesta)
                self.assertNotIn("detalle-interno", json.dumps(respuesta))
        consulta.side_effect = None
        consulta.return_value = {18: Decimal("0.10")}
        respuesta = tools.ejecutar_herramienta("buscar_franja_barata", self.argumentos)
        self.assertEqual(respuesta["codigo"], "precios_no_disponibles")

    def test_importar_no_consulta_precios(self):
        """Cargar las definiciones no inicia peticiones HTTP ni conversaciones con modelos."""
        with patch("httpx.get") as consulta:
            importlib.reload(tools)
            consulta.assert_not_called()
