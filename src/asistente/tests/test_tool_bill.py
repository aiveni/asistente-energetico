"""Pruebas de la herramienta de la factura que puede pedir el chat, sin modelo ni red."""

import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx
from django.test import SimpleTestCase

from asistente import tools
from energia.servicios.periods import periodo_2_0td

KWH = ("kwh_punta", "kwh_llano", "kwh_valle")
FECHAS = ("fecha_inicio", "fecha_fin")
PRECIOS = ("precio_punta", "precio_llano", "precio_valle")


class TestEsquemaFactura(SimpleTestCase):
    """El esquema anuncia los datos de la factura que acordamos, en modo strict."""

    def setUp(self):
        """Toma las propiedades del esquema que lee el modelo."""
        self.parametros = tools.HERRAMIENTA_FACTURA["parameters"]
        self.propiedades = self.parametros["properties"]

    def test_se_llama_revisar_factura(self):
        """El nombre es el que usarán el ejecutor y las evals."""
        self.assertEqual(tools.HERRAMIENTA_FACTURA["name"], "revisar_factura")

    def test_tiene_las_diez_propiedades_y_todas_obligatorias(self):
        """En strict, todo campo anunciado va en required y no se admiten extras."""
        esperadas = {*KWH, "tarifa", *FECHAS, *PRECIOS, "porcentaje"}
        self.assertEqual(set(self.propiedades), esperadas)
        self.assertEqual(set(self.parametros["required"]), esperadas)
        self.assertIs(self.parametros["additionalProperties"], False)

    def test_kwh_son_numeros_no_negativos(self):
        """Los kWh de cada periodo son obligatorios y pueden ser 0, nunca negativos."""
        for nombre in KWH:
            with self.subTest(campo=nombre):
                self.assertEqual(self.propiedades[nombre]["type"], "number")
                self.assertEqual(self.propiedades[nombre]["minimum"], 0)

    def test_tarifa_solo_admite_las_cuatro(self):
        """«no_se» existe para dar el reparto sin euros en vez de inventar una tarifa."""
        tarifa = self.propiedades["tarifa"]
        self.assertEqual(tarifa["type"], "string")
        self.assertEqual(set(tarifa["enum"]), {"pvpc", "periodos", "unico", "no_se"})

    def test_fechas_pueden_ser_null(self):
        """Las fechas solo hacen falta con PVPC: texto o null."""
        for nombre in FECHAS:
            with self.subTest(campo=nombre):
                self.assertEqual(set(self.propiedades[nombre]["type"]), {"string", "null"})

    def test_precios_pueden_ser_null_y_no_negativos(self):
        """Los precios solo hacen falta con tarifa por periodos: número ≥ 0 o null."""
        for nombre in PRECIOS:
            with self.subTest(campo=nombre):
                self.assertEqual(set(self.propiedades[nombre]["type"]), {"number", "null"})
                self.assertEqual(self.propiedades[nombre]["minimum"], 0)

    def test_porcentaje_es_10_20_o_30(self):
        """Los mismos escenarios que ofrece el formulario web."""
        porcentaje = self.propiedades["porcentaje"]
        self.assertEqual(porcentaje["type"], "integer")
        self.assertEqual(set(porcentaje["enum"]), {10, 20, 30})

    def test_la_descripcion_dice_que_hacer_si_falta_la_tarifa(self):
        """Debe pedir que pregunte la tarifa en vez de suponerla y avisar del 20 %."""
        descripcion = tools.HERRAMIENTA_FACTURA["description"].lower()
        self.assertIn("tarifa", descripcion)
        self.assertRegex(descripcion, "preg[uú]nt")
        self.assertIn("20", descripcion)


PRECIO = {"punta": Decimal("0.18"), "llano": Decimal("0.14"), "valle": Decimal("0.09")}


def _argumentos(**cambios):
    """La factura del ejemplo: 120 kWh punta, 90 llano y 200 valle, por periodos."""
    argumentos = {"kwh_punta": 120, "kwh_llano": 90, "kwh_valle": 200, "tarifa": "periodos",
                  "fecha_inicio": None, "fecha_fin": None,
                  "precio_punta": 0.18, "precio_llano": 0.14, "precio_valle": 0.09,
                  "porcentaje": 20}
    argumentos.update(cambios)
    return argumentos


def _semana_pvpc():
    """Del lunes 16 al domingo 22-11-2026, cada hora con el precio de su periodo."""
    inicio = datetime(2026, 11, 16, tzinfo=ZoneInfo("Europe/Madrid"))
    instantes = [inicio + timedelta(hours=h) for h in range(7 * 24)]
    return [(i, PRECIO[periodo_2_0td(i)]) for i in instantes]


class TestEjecutorFactura(SimpleTestCase):
    """revisar_factura valida en el servidor y devuelve las cifras de analizar_factura."""

    def ejecutar(self, **cambios):
        """Pide la herramienta como lo haría el chat."""
        return tools.ejecutar_herramienta("revisar_factura", _argumentos(**cambios))

    def test_periodos_da_reparto_coste_y_ahorro(self):
        """410 kWh: punta 29,3 %; energía 52,20 €; mover 24 kWh ahorra 2,16 €."""
        respuesta = self.ejecutar()

        self.assertEqual(respuesta["estado"], "ok")
        resultado = respuesta["resultado"]
        self.assertEqual(resultado["periodos"]["punta"], {
            "kwh": "120", "porcentaje_consumo": "29.3",
            "precio_eur_kwh": "0.180000", "coste_eur": "21.60"})
        self.assertEqual(resultado["kwh_total"], "410")
        self.assertEqual(resultado["coste_energia_eur"], "52.20")
        self.assertEqual(resultado["ahorro"], {
            "porcentaje_movido": 20, "kwh_movidos": "24", "coste_antes_eur": "21.60",
            "coste_despues_eur": "19.44", "ahorro_eur": "2.16"})
        self.assertIn("usuario", resultado["fuente"])
        self.assertIn("no incluye potencia", resultado["alcance"])

    @patch("asistente.tools.obtener_precios_rango_con_cache", return_value=_semana_pvpc())
    def test_pvpc_pide_los_precios_de_esas_fechas(self, obtener):
        """Con PVPC los precios salen de REE y se ignoran los escritos."""
        respuesta = self.ejecutar(tarifa="pvpc", fecha_inicio="2026-11-16", fecha_fin="2026-11-22",
                                  precio_punta=None, precio_llano=None, precio_valle=None)

        obtener.assert_called_once_with(date(2026, 11, 16), date(2026, 11, 22))
        resultado = respuesta["resultado"]
        self.assertEqual(resultado["ahorro"]["ahorro_eur"], "2.16")
        self.assertEqual((resultado["fecha_inicio"], resultado["fecha_fin"]), ("2026-11-16", "2026-11-22"))
        self.assertIn("Red Eléctrica", resultado["fuente"])

    @patch("asistente.tools.obtener_precios_rango_con_cache")
    def test_sin_precios_no_da_euros(self, obtener):
        """Con unico o no_se solo hay reparto: costes y ahorro a None, nunca «0»."""
        for tarifa in ("unico", "no_se"):
            with self.subTest(tarifa=tarifa):
                resultado = self.ejecutar(tarifa=tarifa, precio_punta=None, precio_llano=None,
                                          precio_valle=None)["resultado"]

                self.assertEqual(resultado["periodos"]["punta"]["porcentaje_consumo"], "29.3")
                self.assertIsNone(resultado["periodos"]["punta"]["coste_eur"])
                self.assertIsNone(resultado["coste_energia_eur"])
                self.assertIsNone(resultado["ahorro"])
                self.assertTrue(resultado["aviso"])
        obtener.assert_not_called()

    def test_el_resultado_se_puede_mandar_como_json(self):
        """Lo que vuelve al modelo es texto JSON: nada de Decimal ni date sueltos."""
        json.dumps(self.ejecutar())

    @patch("asistente.tools.obtener_precios_rango_con_cache")
    def test_rechaza_argumentos_que_el_esquema_no_impide(self, obtener):
        """Cada caso devuelve argumentos_invalidos sin consultar precios."""
        pvpc = {"tarifa": "pvpc", "fecha_inicio": "2026-11-16", "fecha_fin": "2026-11-22"}
        casos = {
            "kwh negativo": {"kwh_punta": -1},
            "kwh booleano": {"kwh_llano": True},
            "kwh NaN": {"kwh_valle": float("nan")},
            "consumo cero": {"kwh_punta": 0, "kwh_llano": 0, "kwh_valle": 0},
            "porcentaje raro": {"porcentaje": 25},
            "porcentaje booleano": {"porcentaje": True},
            "tarifa desconocida": {"tarifa": "indexada"},
            "periodos sin un precio": {"precio_llano": None},
            "precio infinito": {"precio_punta": float("inf")},
            "pvpc sin fechas": {"tarifa": "pvpc"},
            "fecha mal escrita": {**pvpc, "fecha_inicio": "2026-11-1"},
            "fechas al revés": {**pvpc, "fecha_inicio": "2026-11-22", "fecha_fin": "2026-11-16"},
            "menos de 7 días": {**pvpc, "fecha_fin": "2026-11-18"},
            "más de 70 días": {**pvpc, "fecha_inicio": "2026-08-01"},
            "fechas futuras": {**pvpc, "fecha_inicio": "2099-01-01", "fecha_fin": "2099-01-31"},
        }
        for nombre, cambios in casos.items():
            with self.subTest(nombre):
                respuesta = self.ejecutar(**cambios)
                self.assertEqual(respuesta["codigo"], "argumentos_invalidos")
                self.assertTrue(respuesta["mensaje"])
        obtener.assert_not_called()

    def test_rechaza_claves_que_faltan_o_sobran(self):
        """El servidor no se fía del esquema: mismas diez claves, ni una más."""
        sin_porcentaje = _argumentos()
        del sin_porcentaje["porcentaje"]
        for argumentos in (sin_porcentaje, {**_argumentos(), "iva": 21}, "texto", None):
            with self.subTest(argumentos=argumentos):
                respuesta = tools.ejecutar_herramienta("revisar_factura", argumentos)
                self.assertEqual(respuesta["codigo"], "argumentos_invalidos")

    @patch("asistente.tools.obtener_precios_rango_con_cache", side_effect=httpx.ConnectError("sin red"))
    def test_avisa_si_red_electrica_no_responde(self, _):
        """Un fallo de red no se convierte en cifras."""
        respuesta = self.ejecutar(tarifa="pvpc", fecha_inicio="2026-11-16", fecha_fin="2026-11-22")
        self.assertEqual(respuesta["codigo"], "consulta_fallida")

    @patch("asistente.tools.obtener_precios_rango_con_cache", return_value=[])
    def test_avisa_si_no_hay_precios_completos(self, _):
        """Sin precios para algún periodo, error en vez de una media inventada."""
        respuesta = self.ejecutar(tarifa="pvpc", fecha_inicio="2026-11-16", fecha_fin="2026-11-22")
        self.assertEqual(respuesta["codigo"], "precios_no_disponibles")
