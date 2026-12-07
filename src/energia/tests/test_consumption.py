"""Pruebas del lector de consumos CSV con archivos ficticios y sin Django ni red."""

import unittest
from datetime import datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

from energia.servicios.consumption import leer_consumos_csv


class TestLeerConsumosCsv(unittest.TestCase):
    """Comprueba la lectura y cada registro sin validar todavía la serie horaria."""

    CABECERA = "fecha_hora,consumo_kwh\n"
    ZONA_MADRID = ZoneInfo("Europe/Madrid")

    def _comprobar_fila_invalida(self, fila):
        """Coloca el dato inválido tras una fila válida y exige su número de fila."""
        contenido = (
            self.CABECERA
            + "2026-11-15T18:00:00+01:00,0.40\n"
            + fila
            + "\n"
        )
        with self.assertRaisesRegex(ValueError, r"\bFila 3\b"):
            leer_consumos_csv(StringIO(contenido))

    def test_lee_la_muestra_con_decimal_total_y_pico_conocidos(self):
        """La muestra conserva sus cuatro registros, suma 2,80 kWh y tiene el pico a las 19."""
        ruta = Path(__file__).resolve().parent / "data" / "consumption_example.csv"
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            consumos = leer_consumos_csv(archivo)

        esperados = [
            {
                "fecha_hora": datetime(2026, 11, 15, hora, tzinfo=self.ZONA_MADRID),
                "consumo_kwh": Decimal(consumo),
            }
            for hora, consumo in [(18, "0.40"), (19, "1.20"), (20, "0.80"), (21, "0.40")]
        ]
        self.assertEqual(consumos, esperados)
        for registro in consumos:
            self.assertIsInstance(registro["fecha_hora"], datetime)
            self.assertEqual(registro["fecha_hora"].tzinfo, self.ZONA_MADRID)
            self.assertIsInstance(registro["consumo_kwh"], Decimal)
        total = sum((registro["consumo_kwh"] for registro in consumos), Decimal("0"))
        pico = max(consumos, key=lambda registro: registro["consumo_kwh"])
        self.assertEqual(total, Decimal("2.80"))
        self.assertEqual(pico, esperados[1])

    def test_normaliza_desplazamientos_a_madrid_y_acepta_cero(self):
        """UTC y otros desplazamientos se convierten antes de exigir horas exactas."""
        casos = [
            ("2026-11-15T17:00:00Z", datetime(2026, 11, 15, 18, tzinfo=self.ZONA_MADRID)),
            ("2026-07-15T16:00:00+00:00", datetime(2026, 7, 15, 18, tzinfo=self.ZONA_MADRID)),
            ("2026-11-15T18:00:00+01:00", datetime(2026, 11, 15, 18, tzinfo=self.ZONA_MADRID)),
            ("2026-07-15T18:00:00+02:00", datetime(2026, 7, 15, 18, tzinfo=self.ZONA_MADRID)),
            ("2026-11-15T18:30:00+00:30", datetime(2026, 11, 15, 19, tzinfo=self.ZONA_MADRID)),
            ("2026-11-14T23:00:00Z", datetime(2026, 11, 15, 0, tzinfo=self.ZONA_MADRID)),
        ]
        for fecha, esperada in casos:
            with self.subTest(fecha=fecha):
                consumos = leer_consumos_csv(StringIO(self.CABECERA + f"{fecha},0\n"))

                self.assertEqual(consumos, [{
                    "fecha_hora": esperada,
                    "consumo_kwh": Decimal("0"),
                }])
                self.assertEqual(consumos[0]["fecha_hora"].tzinfo, self.ZONA_MADRID)
                self.assertIsInstance(consumos[0]["consumo_kwh"], Decimal)

    def test_conserva_el_orden_del_archivo(self):
        """La lectura no ordena los registros ni cambia sus consumos asociados."""
        archivo = StringIO(
            self.CABECERA
            + "2026-11-15T19:00:00+01:00,1.20\n"
            + "2026-11-15T18:00:00+01:00,0.40\n"
        )

        consumos = leer_consumos_csv(archivo)

        self.assertEqual([
            (registro["fecha_hora"].hour, registro["consumo_kwh"])
            for registro in consumos
        ], [(19, Decimal("1.20")), (18, Decimal("0.40"))])

    def test_rechaza_cabeceras_distintas_del_formato_exacto(self):
        """Las dos columnas deben tener los nombres y el orden acordados."""
        fecha = "2026-11-15T18:00:00+01:00"
        casos = [
            ("consumo_kwh,fecha_hora", f"0.40,{fecha}"),
            ("fecha_hora,consumo", f"{fecha},0.40"),
            ("fecha_hora ,consumo_kwh", f"{fecha},0.40"),
            ("fecha_hora", fecha),
            ("fecha_hora,consumo_kwh,otro", f"{fecha},0.40,extra"),
        ]
        for cabecera, fila in casos:
            with self.subTest(cabecera=cabecera):
                with self.assertRaises(ValueError):
                    leer_consumos_csv(StringIO(f"{cabecera}\n{fila}\n"))

    def test_rechaza_archivos_sin_registros(self):
        """Un archivo vacío o con solo la cabecera no entrega una lista vacía válida."""
        for contenido in ["", self.CABECERA, self.CABECERA + "\n"]:
            with self.subTest(contenido=contenido):
                with self.assertRaises(ValueError):
                    leer_consumos_csv(StringIO(contenido))

    def test_rechaza_filas_con_mas_o_menos_columnas(self):
        """Cada registro debe contener exactamente dos columnas e indicar su fila."""
        for fila in [
            "2026-11-15T19:00:00+01:00",
            "2026-11-15T19:00:00+01:00,0.40,extra",
        ]:
            with self.subTest(fila=fila):
                self._comprobar_fila_invalida(fila)

    def test_rechaza_fechas_ausentes_invalidas_sin_zona_o_no_horarias(self):
        """La fecha necesita desplazamiento y una hora local exacta después de convertir."""
        fechas = [
            "",
            "no-es-una-fecha",
            "2026-02-30T19:00:00+01:00",
            "2026-11-15T19:00:00",
            "2026-11-15",
            "2026-11-15T19:30:00+01:00",
            "2026-11-15T19:00:01+01:00",
            "2026-11-15T19:00:00.000001+01:00",
            "2026-11-15T19:00:00+01:30",
        ]
        for fecha in fechas:
            with self.subTest(fecha=fecha):
                self._comprobar_fila_invalida(f"{fecha},0.40")

    def test_rechaza_consumos_ausentes_invalidos_no_finitos_o_negativos(self):
        """El consumo debe convertirse a Decimal finito y ser mayor o igual que cero."""
        for consumo in ["", " ", "no-es-un-numero", "NaN", "sNaN", "Infinity", "-Infinity", "-0.01"]:
            with self.subTest(consumo=consumo):
                self._comprobar_fila_invalida(f"2026-11-15T19:00:00+01:00,{consumo}")
