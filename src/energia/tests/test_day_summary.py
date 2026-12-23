"""Pruebas del resumen de un día para la tira de colores (sin red ni Django)."""

import unittest
from decimal import Decimal

from energia.servicios.day_summary import resumir_dia


def _dia(precios_en_texto):
    """Convierte una lista de 24 precios en texto en {hora: Decimal}."""
    return {hora: Decimal(precio) for hora, precio in enumerate(precios_en_texto)}


class TestResumirDia(unittest.TestCase):
    """Media, extremos y el nivel de cada hora."""

    def test_media_y_extremos(self):
        """Precio = hora/100: la más barata es la 0, la más cara la 23 y la media 0,115."""
        resumen = resumir_dia({h: Decimal(h) / 100 for h in range(24)})
        self.assertEqual(resumen["mas_barata"], 0)
        self.assertEqual(resumen["mas_cara"], 23)
        self.assertEqual(resumen["media"], Decimal("0.115"))

    def test_ocho_horas_de_cada_nivel(self):
        """Siempre hay 8 baratas, 8 medias y 8 caras, ordenadas por precio."""
        resumen = resumir_dia({h: Decimal(h) / 100 for h in range(24)})
        niveles = [h["nivel"] for h in resumen["horas"]]
        self.assertEqual(niveles, ["barato"] * 8 + ["medio"] * 8 + ["caro"] * 8)

    def test_con_empates_gana_la_hora_temprana(self):
        """Un día plano: las primeras horas son las «baratas» y la 0 la más barata."""
        resumen = resumir_dia(_dia(["0.10"] * 24))
        self.assertEqual(resumen["mas_barata"], 0)
        self.assertEqual(resumen["mas_cara"], 0)
        self.assertEqual([h["nivel"] for h in resumen["horas"][:8]], ["barato"] * 8)

    def test_horas_en_orden_con_su_precio(self):
        """La tira se pinta de 0 a 23 con el precio original de cada hora."""
        precios = {h: Decimal(23 - h) for h in range(24)}
        resumen = resumir_dia(precios)
        self.assertEqual([h["hora"] for h in resumen["horas"]], list(range(24)))
        self.assertEqual(resumen["horas"][5]["precio"], Decimal(18))
        self.assertEqual(resumen["horas"][23]["nivel"], "barato")

    def test_rechaza_dias_incompletos(self):
        """Sin las 24 horas (un día de cambio de hora, por ejemplo) no se resume."""
        with self.assertRaises(ValueError):
            resumir_dia({h: Decimal("0.1") for h in range(23)})


if __name__ == "__main__":
    unittest.main()
