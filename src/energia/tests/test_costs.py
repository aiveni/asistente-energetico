"""Pruebas del coste energético con precios ficticios, sin Django ni red."""

import unittest
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

from energia.servicios.consumption import leer_consumos_csv
from energia.servicios.costs import estimar_coste_energia


class TestEstimarCosteEnergia(unittest.TestCase):
    """Comprueba la multiplicación por intervalo y la cobertura completa de precios."""

    def setUp(self):
        """Prepara una hora medida y su precio ficticio, independientes por prueba."""
        self.instante = datetime(2026, 11, 15, 17, tzinfo=timezone.utc)
        self.consumos = [{
            "fecha_hora": self.instante.astimezone(ZoneInfo("Europe/Madrid")),
            "consumo_kwh": Decimal("0.40"),
        }]
        self.precios = {self.instante: Decimal("0.20")}

    def _leer(self, filas):
        """Convierte filas sintéticas utilizando el mismo lector que la subida web."""
        return leer_consumos_csv(StringIO("fecha_hora,consumo_kwh\n" + filas))

    def test_calcula_la_muestra_verificable_a_mano_sin_redondear(self):
        """0,0800 + 0,1440 + 0,0640 + 0,0600 da 0,3480 euros."""
        ruta = Path(__file__).parent / "data" / "consumption_example.csv"
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            consumos = leer_consumos_csv(archivo)
        precios = {
            datetime(2026, 11, 15, hora, tzinfo=timezone.utc): Decimal(precio)
            for hora, precio in [(17, "0.20"), (18, "0.12"), (19, "0.08"), (20, "0.15")]
        }
        resultado = estimar_coste_energia(consumos, precios)
        self.assertEqual(resultado["coste_total_eur"], Decimal("0.3480"))
        self.assertIsInstance(resultado["coste_total_eur"], Decimal)
        self.assertEqual([fila["coste_eur"] for fila in resultado["detalle"]],
                         [Decimal("0.0800"), Decimal("0.1440"), Decimal("0.0640"), Decimal("0.0600")])
        self.assertEqual([fila["fecha_hora"] for fila in resultado["detalle"]],
                         [fila["fecha_hora"] for fila in consumos])

    def test_distingue_las_fechas_y_no_aplica_precios_solo_por_hora(self):
        """Al cruzar medianoche se usa la fecha UTC de cada intervalo y se ignoran extras."""
        consumos = self._leer("2026-11-15T23:00:00+01:00,1\n2026-11-16T00:00:00+01:00,2\n")
        precios = {
            datetime(2026, 11, 15, 22, tzinfo=timezone.utc): Decimal("0.10"),
            datetime(2026, 11, 15, 23, tzinfo=timezone.utc): Decimal("0.30"),
            datetime(2026, 11, 16, 23, tzinfo=timezone.utc): Decimal("99"),
        }
        self.assertEqual(estimar_coste_energia(consumos, precios)["coste_total_eur"], Decimal("0.70"))

    def test_distingue_las_dos_horas_repetidas_de_otono(self):
        """Cada instante real tiene su propio precio aunque ambos relojes marquen las dos."""
        consumos = self._leer("2026-10-25T02:00:00+02:00,0.40\n2026-10-25T02:00:00+01:00,0.80\n")
        precios = {
            datetime(2026, 10, 25, 0, tzinfo=timezone.utc): Decimal("0.10"),
            datetime(2026, 10, 25, 1, tzinfo=timezone.utc): Decimal("0.20"),
        }
        resultado = estimar_coste_energia(consumos, precios)
        self.assertEqual(resultado["coste_total_eur"], Decimal("0.20"))
        self.assertEqual([fila["precio_eur_kwh"] for fila in resultado["detalle"]],
                         [Decimal("0.10"), Decimal("0.20")])

    def test_rechaza_precios_incompletos_incluso_para_consumo_cero(self):
        """La ausencia de un precio nunca se sustituye por cero ni produce un total parcial."""
        for energia in [Decimal("0"), Decimal("0.40")]:
            with self.subTest(energia=energia):
                self.consumos[0]["consumo_kwh"] = energia
                with self.assertRaisesRegex(ValueError, "Falta el precio"):
                    estimar_coste_energia(self.consumos, {})

    def test_rechaza_precios_no_decimal_o_no_finitos(self):
        """Solo se aceptan cantidades Decimal finitas, evitando conversiones implícitas."""
        for precios in [None, [], "0.20"]:
            with self.subTest(precios=precios):
                with self.assertRaisesRegex(ValueError, "diccionario"):
                    estimar_coste_energia(self.consumos, precios)
        for precio in [0.2, "0.20", None, True, Decimal("NaN"), Decimal("sNaN"), Decimal("Infinity")]:
            with self.subTest(precio=precio):
                with self.assertRaisesRegex(ValueError, "Decimal finitos"):
                    estimar_coste_energia(self.consumos, {self.instante: precio})

    def test_los_precios_exigen_instantes_utc_explicitos(self):
        """Las claves no pueden ser horas aisladas, fechas sin zona ni horas de otra zona."""
        for clave in [18, "2026-11-15", datetime(2026, 11, 15, 17), self.consumos[0]["fecha_hora"]]:
            with self.subTest(clave=clave):
                with self.assertRaisesRegex(ValueError, "UTC"):
                    estimar_coste_energia(self.consumos, {clave: Decimal("0.20")})

    def test_admite_precios_cero_y_negativos_sin_modificar_las_entradas(self):
        """Un precio negativo conserva su signo y el resultado no comparte registros mutables."""
        for precio, esperado in [(Decimal("0"), Decimal("0")), (Decimal("-0.10"), Decimal("-0.04"))]:
            with self.subTest(precio=precio):
                precios = {self.instante: precio}
                originales = deepcopy((self.consumos, precios))
                resultado = estimar_coste_energia(self.consumos, precios)
                self.assertEqual(resultado["coste_total_eur"], esperado)
                resultado["detalle"][0]["consumo_kwh"] = Decimal("999")
                self.assertEqual((self.consumos, precios), originales)

    def test_rechaza_una_lista_de_consumos_vacia(self):
        """Sin medidas no se presenta un coste de cero como una estimación válida."""
        with self.assertRaisesRegex(ValueError, "No hay consumos"):
            estimar_coste_energia([], self.precios)

    def test_controla_el_desbordamiento_decimal(self):
        """Las cantidades fuera de rango producen un error comprensible."""
        with self.assertRaisesRegex(ValueError, "rango decimal"):
            estimar_coste_energia(self.consumos, {self.instante: Decimal("1E9999999")})
