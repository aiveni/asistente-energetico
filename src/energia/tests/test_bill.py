"""Pruebas de las cuentas de la factura (periodos, reparto y ahorro)."""

import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from energia.servicios.bill import (
    analizar_factura,
    calcular_ahorro,
    precios_medios_por_periodo,
    repartir_consumo,
)

MADRID = ZoneInfo("Europe/Madrid")


class TestPreciosMedios(unittest.TestCase):
    """Cada hora se agrupa en su periodo y se hace la media."""

    def test_media_de_un_dia_laborable(self):
        """Un martes: 8 horas valle, 8 llano y 8 punta, cada una con su precio."""
        precio_por_periodo = {"valle": Decimal("0.09"), "llano": Decimal("0.14"),
                              "punta": Decimal("0.18")}
        horario = (["valle"] * 8 + ["llano"] * 2 + ["punta"] * 4 + ["llano"] * 4
                   + ["punta"] * 4 + ["llano"] * 2)
        inicio = datetime(2026, 11, 17, tzinfo=MADRID)
        precios = [(inicio + timedelta(hours=h), precio_por_periodo[horario[h]])
                   for h in range(24)]

        self.assertEqual(precios_medios_por_periodo(precios), precio_por_periodo)

    def test_rechaza_rango_sin_algun_periodo(self):
        """Un sábado solo tiene valle: no hay media de punta posible."""
        sabado = datetime(2026, 11, 21, tzinfo=MADRID)
        precios = [(sabado + timedelta(hours=h), Decimal("0.1")) for h in range(24)]
        with self.assertRaises(ValueError):
            precios_medios_por_periodo(precios)


class TestRepartirConsumo(unittest.TestCase):
    """El reparto da porcentajes y costes por periodo."""

    def test_reparto_y_costes(self):
        """120 + 80 + 200 = 400 kWh: punta es el 30 %."""
        kwh = {"punta": Decimal("120"), "llano": Decimal("80"), "valle": Decimal("200")}
        precios = {"punta": Decimal("0.18"), "llano": Decimal("0.14"),
                   "valle": Decimal("0.09")}

        reparto = repartir_consumo(kwh, precios)

        self.assertEqual(reparto["kwh_total"], Decimal("400"))
        self.assertEqual(reparto["periodos"]["punta"]["porcentaje"], Decimal("30"))
        self.assertEqual(reparto["periodos"]["punta"]["coste"], Decimal("21.60"))
        self.assertEqual(reparto["coste_total"], Decimal("50.80"))

    def test_rechaza_consumo_cero(self):
        """Sin consumo no hay porcentajes que calcular."""
        cero = {"punta": Decimal("0"), "llano": Decimal("0"), "valle": Decimal("0")}
        with self.assertRaises(ValueError):
            repartir_consumo(cero, cero)


class TestCalcularAhorro(unittest.TestCase):
    """La parte de Aitor: mover un porcentaje de punta a valle."""

    def test_ejemplo_de_la_explicacion(self):
        """120 kWh, 20 %, 0,18 y 0,09 €/kWh: 24 kWh, 21,60 → 19,44 €, ahorro 2,16 €."""
        resultado = calcular_ahorro(Decimal("120"), Decimal("20"),
                                    Decimal("0.18"), Decimal("0.09"))

        self.assertEqual(resultado, {
            "kwh_movidos": Decimal("24"),
            "coste_antes": Decimal("21.60"),
            "coste_despues": Decimal("19.44"),
            "ahorro": Decimal("2.16"),
        })

    def test_todo_es_decimal(self):
        """Es dinero: ningún valor puede ser float."""
        resultado = calcular_ahorro(Decimal("120"), Decimal("20"),
                                    Decimal("0.18"), Decimal("0.09"))
        for clave, valor in resultado.items():
            with self.subTest(clave=clave):
                self.assertIsInstance(valor, Decimal)

    def test_rechaza_porcentaje_fuera_de_0_a_100(self):
        """Ni mover menos de nada ni más de lo que hay."""
        for porcentaje in (Decimal("-1"), Decimal("101")):
            with self.subTest(porcentaje=porcentaje), self.assertRaises(ValueError):
                calcular_ahorro(Decimal("120"), porcentaje,
                                Decimal("0.18"), Decimal("0.09"))

    def test_ahorro_negativo_se_devuelve_tal_cual(self):
        """Si valle saliera más caro, no se esconde: el ahorro es negativo."""
        resultado = calcular_ahorro(Decimal("100"), Decimal("10"),
                                    Decimal("0.10"), Decimal("0.12"))
        self.assertEqual(resultado["ahorro"], Decimal("-0.20"))


KWH = {"punta": Decimal("120"), "llano": Decimal("80"), "valle": Decimal("200")}
PRECIOS = {"punta": Decimal("0.18"), "llano": Decimal("0.14"), "valle": Decimal("0.09")}


def _martes_con_precios():
    """Un martes laborable con el precio de PRECIOS en cada hora según su periodo."""
    horario = (["valle"] * 8 + ["llano"] * 2 + ["punta"] * 4 + ["llano"] * 4
               + ["punta"] * 4 + ["llano"] * 2)
    inicio = datetime(2026, 11, 17, tzinfo=MADRID)
    return [(inicio + timedelta(hours=h), PRECIOS[horario[h]]) for h in range(24)]


class TestAnalizarFactura(unittest.TestCase):
    """La función que comparten la web y el chat elige los precios según la tarifa."""

    def test_periodos_usa_los_precios_de_la_factura(self):
        """120 kWh en punta, 20 % a valle: 24 kWh × (0,18 − 0,09) = 2,16 €."""
        resultado = analizar_factura(KWH, "periodos", Decimal("20"), precios_periodo=PRECIOS)

        self.assertEqual(resultado["precios"], PRECIOS)
        self.assertEqual(resultado["reparto"]["coste_total"], Decimal("50.80"))
        self.assertEqual(resultado["ahorro"]["ahorro"], Decimal("2.16"))

    def test_pvpc_usa_la_media_de_red_electrica(self):
        """Con precios horarios, la media de cada periodo hace de precio."""
        resultado = analizar_factura(KWH, "pvpc", Decimal("20"),
                                     precios_horarios=_martes_con_precios())

        self.assertEqual(resultado["precios"], PRECIOS)
        self.assertEqual(resultado["ahorro"]["ahorro"], Decimal("2.16"))

    def test_pvpc_ignora_los_precios_escritos(self):
        """Si es PVPC, unos precios de periodo sobrantes no cambian nada."""
        otros = dict.fromkeys(PRECIOS, Decimal("9"))
        resultado = analizar_factura(KWH, "pvpc", Decimal("20"), precios_periodo=otros,
                                     precios_horarios=_martes_con_precios())

        self.assertEqual(resultado["precios"], PRECIOS)

    def test_sin_precios_solo_da_el_reparto(self):
        """Con precio único o «no lo sé» no hay costes: ni siquiera un 0 €."""
        for tarifa in ("unico", "no_se"):
            with self.subTest(tarifa=tarifa):
                resultado = analizar_factura(KWH, tarifa, Decimal("20"))

                punta = resultado["reparto"]["periodos"]["punta"]
                self.assertEqual(punta, {"kwh": Decimal("120"), "porcentaje": Decimal("30")})
                self.assertEqual(resultado["reparto"]["kwh_total"], Decimal("400"))
                self.assertNotIn("coste_total", resultado["reparto"])
                self.assertIsNone(resultado["precios"])
                self.assertIsNone(resultado["ahorro"])

    def test_rechaza_si_faltan_los_precios_de_la_tarifa(self):
        """PVPC sin precios de REE o periodos con algún precio vacío."""
        incompletos = {**PRECIOS, "llano": None}
        casos = [("pvpc", {}), ("pvpc", {"precios_horarios": []}),
                 ("periodos", {}), ("periodos", {"precios_periodo": incompletos})]
        for tarifa, extra in casos:
            with self.subTest(tarifa=tarifa, extra=extra):
                with self.assertRaises(ValueError):
                    analizar_factura(KWH, tarifa, Decimal("20"), **extra)

    def test_rechaza_una_tarifa_desconocida(self):
        """«indexada» todavía no se calcula."""
        with self.assertRaises(ValueError):
            analizar_factura(KWH, "indexada", Decimal("20"), precios_periodo=PRECIOS)


if __name__ == "__main__":
    unittest.main()
