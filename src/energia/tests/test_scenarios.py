"""Pruebas de comparación de escenarios con energía conservada y sin red."""

import unittest
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path

from energia.servicios.consumption import leer_consumos_csv
from energia.servicios.scenarios import comparar_desplazamiento


class TestCompararDesplazamiento(unittest.TestCase):
    """Verifica el cambio elegido, las restricciones y la comparación con los mismos precios."""

    def setUp(self):
        """Carga la muestra ficticia y precios conocidos sin compartir objetos entre pruebas."""
        ruta = Path(__file__).parent / "data" / "consumption_example.csv"
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            self.consumos = leer_consumos_csv(archivo)
        self.precios = {
            datetime(2026, 11, 15, hora, tzinfo=timezone.utc): Decimal(precio)
            for hora, precio in [(17, "0.20"), (18, "0.12"), (19, "0.08"), (20, "0.15")]
        }
        self.origen = self.consumos[0]["fecha_hora"]
        self.destino = self.consumos[2]["fecha_hora"]

    def test_compara_movimiento_parcial_y_total_con_cuenta_manual(self):
        """Mover 0,40 kWh de 18 a 20 reduce 0,0480 € y mantiene 2,80 kWh."""
        for cantidad, energias, coste, ahorro in [
            ("0.10", ["0.30", "1.20", "0.90", "0.40"], "0.3360", "0.0120"),
            ("0.40", ["0.00", "1.20", "1.20", "0.40"], "0.3000", "0.0480"),
        ]:
            with self.subTest(cantidad=cantidad):
                originales = deepcopy((self.consumos, self.precios))
                resultado = comparar_desplazamiento(self.consumos, self.precios, self.origen, self.destino, Decimal(cantidad))
                simulados = resultado["consumos_simulados"]
                self.assertEqual([fila["consumo_kwh"] for fila in simulados], [Decimal(valor) for valor in energias])
                self.assertEqual(sum(fila["consumo_kwh"] for fila in simulados), Decimal("2.80"))
                self.assertEqual(resultado["coste_actual_eur"], Decimal("0.3480"))
                self.assertEqual(resultado["coste_simulado_eur"], Decimal(coste))
                self.assertEqual(resultado["ahorro_eur"], Decimal(ahorro))
                self.assertEqual(resultado["energia_desplazada_kwh"], Decimal(cantidad))
                self.assertEqual(resultado["origen"], self.origen)
                self.assertEqual(resultado["destino"], self.destino)
                self.assertEqual([fila["fecha_hora"] for fila in simulados], [fila["fecha_hora"] for fila in self.consumos])
                self.assertEqual((self.consumos, self.precios), originales)
                simulados[0]["consumo_kwh"] = Decimal("999")
                self.assertEqual((self.consumos, self.precios), originales)

    def test_un_cambio_puede_encarecer_o_no_cambiar_el_coste(self):
        """El comparador conserva ahorro negativo o cero sin prometer una mejora."""
        for precios, esperado in [(self.precios, Decimal("-0.0480")),
                                   (dict.fromkeys(self.precios, Decimal("0.10")), Decimal("0"))]:
            with self.subTest(esperado=esperado):
                resultado = comparar_desplazamiento(self.consumos, precios, self.destino, self.origen, Decimal("0.40"))
                self.assertEqual(resultado["ahorro_eur"], esperado)

    def test_rechaza_cantidades_invalidas(self):
        """La energía tiene que ser Decimal, finita y estrictamente positiva."""
        for cantidad in [None, "0.40", 0.4, True, Decimal("0"), Decimal("-0.1"), Decimal("NaN"), Decimal("sNaN"), Decimal("Infinity")]:
            with self.subTest(cantidad=cantidad):
                with self.assertRaisesRegex(ValueError, "finito y positivo"):
                    comparar_desplazamiento(self.consumos, self.precios, self.origen, self.destino, cantidad)

    def test_rechaza_mover_mas_energia_de_la_disponible(self):
        """El escenario no puede dejar un consumo negativo en la hora de origen."""
        with self.assertRaisesRegex(ValueError, "supera el consumo disponible"):
            comparar_desplazamiento(self.consumos, self.precios, self.origen, self.destino, Decimal("0.41"))

    def test_rechaza_horas_invalidas_iguales_o_fuera_del_archivo(self):
        """Las horas necesitan zona, deben ser distintas y pertenecer al periodo medido."""
        casos = [
            (18, self.destino),
            (datetime(2026, 11, 15, 18), self.destino),
            (self.origen, self.origen.astimezone(timezone.utc)),
            (datetime(2026, 11, 15, 16, tzinfo=timezone.utc), self.destino),
            (self.origen, datetime(2026, 11, 15, 21, tzinfo=timezone.utc)),
        ]
        for origen, destino in casos:
            with self.subTest(origen=origen, destino=destino):
                with self.assertRaises(ValueError):
                    comparar_desplazamiento(self.consumos, self.precios, origen, destino, Decimal("0.10"))

    def test_distingue_las_dos_horas_locales_repetidas_de_otono(self):
        """Se mueve energía entre instantes distintos aunque ambos relojes marquen las dos."""
        consumos = leer_consumos_csv(StringIO(
            "fecha_hora,consumo_kwh\n2026-10-25T02:00:00+02:00,0.40\n2026-10-25T02:00:00+01:00,0.80\n"
        ))
        precios = {datetime(2026, 10, 25, hora, tzinfo=timezone.utc): Decimal(precio)
                   for hora, precio in [(0, "0.10"), (1, "0.20")]}
        resultado = comparar_desplazamiento(consumos, precios, consumos[0]["fecha_hora"], consumos[1]["fecha_hora"], Decimal("0.40"))
        self.assertEqual([fila["consumo_kwh"] for fila in resultado["consumos_simulados"]], [Decimal("0"), Decimal("1.20")])
        self.assertEqual(resultado["ahorro_eur"], Decimal("-0.04"))
        self.assertNotEqual(resultado["origen"].utcoffset(), resultado["destino"].utcoffset())

    def test_rechaza_precios_incompletos_y_conserva_la_entrada(self):
        """No se entrega una comparación parcial cuando falta el precio de una hora."""
        originales = deepcopy(self.consumos)
        with self.assertRaisesRegex(ValueError, "Falta el precio"):
            comparar_desplazamiento(self.consumos, {}, self.origen, self.destino, Decimal("0.10"))
        self.assertEqual(self.consumos, originales)

    def test_rechaza_consumos_vacios(self):
        """Sin medidas no puede crearse ni compararse un escenario."""
        with self.assertRaisesRegex(ValueError, "No hay consumos"):
            comparar_desplazamiento([], self.precios, self.origen, self.destino, Decimal("0.10"))

    def test_controla_perdida_de_precision_y_desbordamiento(self):
        """Una cantidad que no puede conservarse con precisión produce error, no energía perdida."""
        with self.assertRaisesRegex(ValueError, "precisión decimal"):
            comparar_desplazamiento(self.consumos, self.precios, self.origen, self.destino, Decimal("1E-100"))
        grandes = leer_consumos_csv(StringIO(
            "fecha_hora,consumo_kwh\n2026-11-15T18:00:00+01:00,1E999999\n2026-11-15T19:00:00+01:00,9E999999\n"
        ))
        with self.assertRaisesRegex(ValueError, "rango decimal"):
            comparar_desplazamiento(grandes, self.precios, grandes[0]["fecha_hora"], grandes[1]["fecha_hora"], Decimal("1E999999"))
