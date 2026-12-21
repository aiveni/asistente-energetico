"""Pruebas de peticiones estructuradas al planificador, sin modelos ni red real."""

import importlib
import json
from decimal import Decimal
from unittest.mock import patch

import httpx
from django.test import SimpleTestCase

from asistente import tools


class TestEsquemaPlanificador(SimpleTestCase):
    """Comprueba que el esquema anuncia la duración, la potencia y la hora elegida."""

    def setUp(self):
        """Toma las propiedades del esquema que lee el modelo."""
        self.parametros = tools.HERRAMIENTA_PLANIFICADOR["parameters"]
        self.propiedades = self.parametros["properties"]

    def test_tiene_las_seis_propiedades_y_todas_obligatorias(self):
        """En strict, todo campo anunciado va en required y no se admiten extras."""
        esperadas = {"fecha", "inicio", "fin", "duracion", "potencia_kw", "hora_elegida"}
        self.assertEqual(set(self.propiedades), esperadas)
        self.assertEqual(set(self.parametros["required"]), esperadas)
        self.assertIs(self.parametros["additionalProperties"], False)

    def test_duracion_de_una_a_ocho_horas(self):
        """La duración es un entero entre 1 y 8."""
        duracion = self.propiedades["duracion"]
        self.assertEqual(duracion["type"], "integer")
        self.assertEqual((duracion["minimum"], duracion["maximum"]), (1, 8))

    def test_potencia_en_kw_mayor_que_cero_y_hasta_diez(self):
        """La potencia es un número positivo de como mucho 10 kW."""
        potencia = self.propiedades["potencia_kw"]
        self.assertEqual(potencia["type"], "number")
        self.assertEqual(potencia["maximum"], 10)
        self.assertTrue(potencia.get("exclusiveMinimum") == 0 or potencia.get("minimum", 0) > 0)

    def test_hora_elegida_puede_ser_null(self):
        """La hora elegida es opcional: entero de 0 a 23 o null."""
        hora = self.propiedades["hora_elegida"]
        self.assertEqual(set(hora["type"]), {"integer", "null"})
        self.assertEqual((hora["minimum"], hora["maximum"]), (0, 23))

    def test_inicio_y_fin_admiten_franjas_de_una_hora(self):
        """Con una hora, se puede empezar a las 23 y terminar a la 1."""
        self.assertEqual(self.propiedades["inicio"]["maximum"], 23)
        self.assertEqual(self.propiedades["fin"]["minimum"], 1)

    def test_fin_puede_ser_medianoche(self):
        """fin es excluido: 24 significa «terminar antes de medianoche» y debe seguir permitido."""
        self.assertEqual(self.propiedades["fin"]["maximum"], 24)

    def test_la_descripcion_ya_no_limita_a_dos_horas_ni_a_un_kw(self):
        """La descripción menciona duración y potencia y no dice «solo admite dos horas»."""
        descripcion = tools.HERRAMIENTA_PLANIFICADOR["description"].lower()
        self.assertNotIn("solo admite dos horas", descripcion)
        self.assertIn("potencia", descripcion)
        self.assertIn("1 a 8", descripcion)


class TestHerramientaPlanificador(SimpleTestCase):
    """Verifica el contrato, las cifras del motor y el rechazo de llamadas no permitidas."""

    def setUp(self):
        """Prepara una petición y precios ficticios verificables a mano."""
        self.argumentos = {"fecha": "2026-11-15", "inicio": 18, "fin": 22,
                           "duracion": 2, "potencia_kw": 1, "hora_elegida": None}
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
        self.assertEqual(resultado["coste_eur"], "0.20")
        self.assertEqual(resultado["precios_eur_kwh"], ["0.12", "0.08"])
        self.assertEqual(resultado["duracion_horas"], 2)
        self.assertEqual(resultado["potencia_kw"], "1")
        self.assertEqual(resultado["energia_kwh"], "2")
        self.assertIsNone(resultado["comparacion"])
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


@patch("asistente.tools.obtener_precios_con_cache")
class TestPlanificadorAmpliado(SimpleTestCase):
    """Paso B: duración, potencia y hora elegida llegan al motor y vuelven con unidades."""

    def setUp(self):
        """Mismos precios ficticios: 18→0,20 · 19→0,12 · 20→0,08 · 21→0,15 €/kWh."""
        self.precios = {18: Decimal("0.20"), 19: Decimal("0.12"),
                        20: Decimal("0.08"), 21: Decimal("0.15")}
        self.argumentos = {"fecha": "2026-11-15", "inicio": 18, "fin": 22,
                           "duracion": 2, "potencia_kw": 1, "hora_elegida": None}

    def ejecutar(self, **cambios):
        """Ejecuta la herramienta cambiando solo los argumentos indicados."""
        return tools.ejecutar_herramienta("buscar_franja_barata", {**self.argumentos, **cambios})

    def test_tres_horas_con_potencia_decimal(self, consulta):
        """3 h a 2,5 kW: gana 19–22 (0,35 €/kWh sumados) y cuesta 0,875 € exactos."""
        consulta.return_value = self.precios
        resultado = self.ejecutar(duracion=3, potencia_kw=2.5)["resultado"]
        self.assertEqual((resultado["inicio"], resultado["fin"]), (19, 22))
        self.assertEqual(resultado["duracion_horas"], 3)
        self.assertEqual(resultado["potencia_kw"], "2.5")
        self.assertEqual(resultado["energia_kwh"], "7.5")
        self.assertEqual(resultado["coste_eur"], "0.875")
        self.assertEqual(resultado["precios_eur_kwh"], ["0.12", "0.08", "0.15"])

    def test_un_float_no_mete_decimales_basura(self, consulta):
        """0.1 del JSON debe llegar como Decimal("0.1"), no como 0.1000000000000000055…"""
        consulta.return_value = self.precios
        resultado = self.ejecutar(potencia_kw=0.1)["resultado"]
        self.assertEqual(resultado["potencia_kw"], "0.1")
        self.assertEqual(resultado["coste_eur"], "0.020")

    def test_una_hora_hasta_medianoche(self, consulta):
        """Con duración 1 se puede buscar entre las 23 y las 24."""
        consulta.return_value = {23: Decimal("0.09")}
        resultado = self.ejecutar(inicio=23, fin=24, duracion=1)["resultado"]
        self.assertEqual((resultado["inicio"], resultado["fin"]), (23, 24))
        self.assertEqual(resultado["coste_eur"], "0.09")

    def test_compara_con_la_hora_elegida(self, consulta):
        """Empezar a las 18 cuesta 0,32 €; lo mejor (19) cuesta 0,20 €: ahorras 0,12 €."""
        consulta.return_value = self.precios
        resultado = self.ejecutar(hora_elegida=18)["resultado"]
        self.assertEqual(resultado["comparacion"], {
            "hora_elegida": 18, "coste_elegida_eur": "0.32", "ahorro_eur": "0.12",
        })
        self.assertEqual(resultado["coste_eur"], "0.20")

    def test_rechaza_argumentos_nuevos_invalidos_antes_de_consultar(self, consulta):
        """Duración, potencia y hora elegida se validan en el servidor, no solo en el esquema."""
        casos = [
            {"duracion": 0}, {"duracion": 9}, {"duracion": True}, {"duracion": 2.0}, {"duracion": "2"},
            {"duracion": 5},  # 18–22 son 4 horas: no cabe una franja de 5
            {"potencia_kw": 0}, {"potencia_kw": -1}, {"potencia_kw": 10.5}, {"potencia_kw": True},
            {"potencia_kw": "1"}, {"potencia_kw": None}, {"potencia_kw": float("nan")},
            {"potencia_kw": float("inf")},
            {"hora_elegida": True}, {"hora_elegida": 18.5}, {"hora_elegida": "18"},
            {"hora_elegida": 17},  # antes del horario
            {"hora_elegida": 21},  # 21 + 2 h se sale de las 22
        ]
        for cambios in casos:
            with self.subTest(**{clave: repr(valor) for clave, valor in cambios.items()}):
                respuesta = self.ejecutar(**cambios)
                self.assertEqual(respuesta.get("codigo"), "argumentos_invalidos")
        sin_campos_nuevos = {"fecha": "2026-11-15", "inicio": 18, "fin": 22}
        respuesta = tools.ejecutar_herramienta("buscar_franja_barata", sin_campos_nuevos)
        self.assertEqual(respuesta["codigo"], "argumentos_invalidos")
        consulta.assert_not_called()

    def test_acepta_potencias_en_el_borde(self, consulta):
        """10 kW (máximo) y un entero son potencias válidas."""
        consulta.return_value = self.precios
        for potencia in (10, 10.0, 3):
            with self.subTest(potencia=potencia):
                self.assertEqual(self.ejecutar(potencia_kw=potencia)["estado"], "ok")
