"""Pruebas de los periodos de energía 2.0TD (punta, llano y valle), sin Django ni red."""

import unittest
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from energia.servicios.periods import LLANO, PUNTA, VALLE, es_dia_valle, periodo_2_0td

MADRID = ZoneInfo("Europe/Madrid")


def hora(dia, h):
    """Inicio de la hora h de un día, en hora de Madrid."""
    return datetime(dia.year, dia.month, dia.day, h, tzinfo=MADRID)


class TestPeriodo2_0TD(unittest.TestCase):
    """Comprueba cada hora de un laborable, los días enteros en valle y la zona horaria."""

    LABORABLE = date(2026, 11, 18)  # Miércoles sin festivo.

    def test_las_24_horas_de_un_laborable(self):
        """Valle 0–8, llano 8–10, punta 10–14, llano 14–18, punta 18–22 y llano 22–24."""
        esperado = [VALLE] * 8 + [LLANO] * 2 + [PUNTA] * 4 + [LLANO] * 4 + [PUNTA] * 4 + [LLANO] * 2
        obtenido = [periodo_2_0td(hora(self.LABORABLE, h)) for h in range(24)]
        self.assertEqual(obtenido, esperado)

    def test_fin_de_semana_es_valle_todo_el_dia(self):
        """Sábado y domingo son valle a cualquier hora, también a las 19."""
        for dia in (date(2026, 11, 21), date(2026, 11, 22)):
            with self.subTest(dia=dia):
                self.assertTrue(es_dia_valle(dia))
                self.assertEqual({periodo_2_0td(hora(dia, h)) for h in range(24)}, {VALLE})

    def test_festivo_nacional_de_fecha_fija_es_valle(self):
        """El 8 de diciembre de 2026 cae en martes y aun así es valle todo el día."""
        festivo = date(2026, 12, 8)
        self.assertEqual(festivo.weekday(), 1)
        self.assertEqual(periodo_2_0td(hora(festivo, 19)), VALLE)

    def test_viernes_santo_no_cuenta_como_festivo(self):
        """El Viernes Santo cambia de fecha cada año y no es valle para la tarifa."""
        viernes_santo_2027 = date(2027, 3, 26)
        self.assertFalse(es_dia_valle(viernes_santo_2027))
        self.assertEqual(periodo_2_0td(hora(viernes_santo_2027, 19)), PUNTA)

    def test_se_decide_con_la_hora_de_madrid(self):
        """Las 17:00 UTC de un miércoles de noviembre son las 18:00 en Madrid: punta."""
        instante = datetime(2026, 11, 18, 17, tzinfo=timezone.utc)
        self.assertEqual(periodo_2_0td(instante), PUNTA)

    def test_el_cambio_de_dia_se_mira_en_madrid(self):
        """Las 23:00 UTC del viernes ya son las 0:00 del sábado en Madrid: valle."""
        instante = datetime(2026, 11, 20, 23, tzinfo=timezone.utc)
        self.assertEqual(periodo_2_0td(instante), VALLE)

    def test_horario_de_verano(self):
        """En julio Madrid va dos horas por delante: las 8:00 UTC son las 10:00, punta."""
        instante = datetime(2026, 7, 15, 8, tzinfo=timezone.utc)
        self.assertEqual(periodo_2_0td(instante), PUNTA)

    def test_sin_zona_horaria_se_rechaza(self):
        """Una fecha sin zona no dice qué hora local es, así que no se adivina."""
        with self.assertRaises(ValueError):
            periodo_2_0td(datetime(2026, 11, 18, 19))


if __name__ == "__main__":
    unittest.main()
