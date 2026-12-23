"""Pruebas de la herramienta de la factura que puede pedir el chat, sin modelo ni red."""

from django.test import SimpleTestCase

from asistente import tools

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
