"""Pruebas del lector de consumos CSV con archivos ficticios y sin Django ni red."""

import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

from energia.servicios.consumption import leer_consumos_csv


class TestLeerConsumosCsv(unittest.TestCase):
    """Comprueba los registros, su continuidad y el límite de una semana real."""

    CABECERA = "fecha_hora,consumo_kwh\n"
    ZONA_MADRID = ZoneInfo("Europe/Madrid")
    INICIOS_SEMANA_UTC = (
        ("invierno", datetime(2026, 1, 12, tzinfo=timezone.utc)),
        ("primavera", datetime(2026, 3, 26, tzinfo=timezone.utc)),
        ("otoño", datetime(2026, 10, 22, tzinfo=timezone.utc)),
    )

    def _archivo_de_horas(self, inicio_utc, cantidad):
        """Genera horas reales consecutivas y escribe sus fechas locales con desplazamiento."""
        fechas = (
            (inicio_utc + timedelta(hours=paso)).astimezone(self.ZONA_MADRID).isoformat()
            for paso in range(cantidad)
        )
        return StringIO(self.CABECERA + "".join(f"{fecha},0.40\n" for fecha in fechas))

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

    def _comprobar_serie_invalida(self, fechas, fila, motivo):
        """Exige el motivo y la fila del primer intervalo incompatible con la serie."""
        contenido = self.CABECERA + "".join(f"{fecha},0.40\n" for fecha in fechas)
        with self.assertRaisesRegex(ValueError, rf"\bFila {fila}\b.*{motivo}"):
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

    def test_rechaza_registros_fuera_de_orden_sin_ordenarlos(self):
        """Los instantes deben avanzar incluso cuando comparten la hora local de otoño."""
        casos = [
            ["2026-11-15T19:00:00+01:00", "2026-11-15T18:00:00+01:00"],
            ["2026-10-25T02:00:00+01:00", "2026-10-25T02:00:00+02:00"],
        ]
        for fechas in casos:
            with self.subTest(fechas=fechas):
                self._comprobar_serie_invalida(fechas, 3, "orden cronológico")

    def test_rechaza_instantes_repetidos_con_distintos_desplazamientos(self):
        """Un instante repetido se identifica también si aparece después de otra hora."""
        casos = [
            (["2026-11-15T18:00:00+01:00", "2026-11-15T17:00:00Z"], 3),
            ([
                "2026-11-15T18:00:00+01:00",
                "2026-11-15T19:00:00+01:00",
                "2026-11-15T17:00:00Z",
            ], 4),
        ]
        for fechas, fila in casos:
            with self.subTest(fechas=fechas):
                self._comprobar_serie_invalida(fechas, fila, "repetido")

    def test_rechaza_huecos_entre_instantes_reales(self):
        """Saltar la hora repetida de otoño deja un hueco aunque la hora local avance uno."""
        casos = [
            ["2026-11-15T18:00:00+01:00", "2026-11-15T20:00:00+01:00"],
            ["2026-10-25T02:00:00+02:00", "2026-10-25T03:00:00+01:00"],
        ]
        for fechas in casos:
            with self.subTest(fechas=fechas):
                self._comprobar_serie_invalida(fechas, 3, "Faltan horas")

    def test_acepta_medianoche_y_cambios_de_hora_con_continuidad_real(self):
        """Medianoche y los saltos de reloj conservan intervalos de una hora real."""
        casos = [
            (
                ["2026-11-15T23:00:00+01:00", "2026-11-16T00:00:00+01:00"],
                [datetime(2026, 11, 15, 22, tzinfo=timezone.utc),
                 datetime(2026, 11, 15, 23, tzinfo=timezone.utc)],
            ),
            (
                ["2026-03-29T01:00:00+01:00", "2026-03-29T03:00:00+02:00"],
                [datetime(2026, 3, 29, 0, tzinfo=timezone.utc),
                 datetime(2026, 3, 29, 1, tzinfo=timezone.utc)],
            ),
            (
                ["2026-10-25T02:00:00+02:00", "2026-10-25T02:00:00+01:00"],
                [datetime(2026, 10, 25, 0, tzinfo=timezone.utc),
                 datetime(2026, 10, 25, 1, tzinfo=timezone.utc)],
            ),
        ]
        for fechas, instantes_esperados in casos:
            with self.subTest(fechas=fechas):
                contenido = self.CABECERA + "".join(
                    f"{fecha},{consumo}\n"
                    for fecha, consumo in zip(fechas, ["0.40", "1.20"])
                )

                consumos = leer_consumos_csv(StringIO(contenido))

                self.assertEqual([
                    registro["fecha_hora"].astimezone(timezone.utc)
                    for registro in consumos
                ], instantes_esperados)
                self.assertEqual([
                    registro["consumo_kwh"] for registro in consumos
                ], [Decimal("0.40"), Decimal("1.20")])
                for registro in consumos:
                    self.assertEqual(registro["fecha_hora"].tzinfo, self.ZONA_MADRID)

    def test_acepta_167_y_168_intervalos_en_semanas_con_y_sin_cambio_de_hora(self):
        """Hasta 168 intervalos se devuelven completos, midiendo la semana en horas reales."""
        for epoca, inicio in self.INICIOS_SEMANA_UTC:
            for cantidad in [167, 168]:
                with self.subTest(epoca=epoca, cantidad=cantidad):
                    consumos = leer_consumos_csv(self._archivo_de_horas(inicio, cantidad))

                    self.assertEqual(len(consumos), cantidad)
                    self.assertEqual(
                        consumos[0]["fecha_hora"].astimezone(timezone.utc), inicio,
                    )
                    self.assertEqual(
                        consumos[-1]["fecha_hora"].astimezone(timezone.utc),
                        inicio + timedelta(hours=cantidad - 1),
                    )

    def test_rechaza_169_intervalos_incluyendo_la_hora_completa_de_la_ultima_fila(self):
        """La fila 170 supera 168 horas incluso cuando su inicio está a siete días del primero."""
        for epoca, inicio in self.INICIOS_SEMANA_UTC:
            with self.subTest(epoca=epoca):
                archivo = self._archivo_de_horas(inicio, 169)
                with self.assertRaisesRegex(ValueError, r"\bFila 170\b.*168 horas"):
                    leer_consumos_csv(archivo)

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
