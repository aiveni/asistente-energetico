"""Pruebas de los precios de un rango de días (para la factura), sin usar internet."""

import json
import unittest
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx

from energia.servicios.adaptador_precios import convertir_precios_rango
from energia.servicios.consultar_precios import URL, _ultimo_dia_del_bloque, obtener_precios_rango

MADRID = ZoneInfo("Europe/Madrid")


def _registros(inicio, fin, valor=100):
    """Crea un registro por hora real entre dos fechas, como los manda REE."""
    instante = datetime.combine(inicio, time.min, tzinfo=MADRID).astimezone(timezone.utc)
    limite = datetime.combine(fin + timedelta(days=1), time.min, tzinfo=MADRID)
    registros = []
    while instante < limite:
        registros.append(
            {"value": valor, "datetime": instante.astimezone(MADRID).isoformat()}
        )
        instante += timedelta(hours=1)
    return registros


def _respuesta(registros):
    """Envuelve los registros en una respuesta de REData con la serie PVPC."""
    datos = {"included": [{"id": "1001", "attributes": {"values": registros}}]}
    return httpx.Response(
        200, text=json.dumps(datos), request=httpx.Request("GET", URL)
    )


class TestConvertirPreciosRango(unittest.TestCase):
    """El adaptador entrega todas las horas del rango, ordenadas y en €/kWh."""

    def test_dos_dias_normales_dan_48_horas_en_euros_kwh(self):
        """REE da €/MWh: 100 €/MWh son 0,1 €/kWh."""
        inicio, fin = date(2026, 11, 16), date(2026, 11, 17)
        precios = convertir_precios_rango(_registros(inicio, fin), inicio, fin)

        self.assertEqual(len(precios), 48)
        self.assertEqual(precios[0][1], Decimal("0.1"))
        instantes = [instante for instante, _ in precios]
        self.assertEqual(instantes, sorted(instantes))
        self.assertEqual(instantes[0], datetime(2026, 11, 15, 23, tzinfo=timezone.utc))

    def test_admite_dias_de_23_y_25_horas(self):
        """Los días de cambio de hora ya no se rechazan: cada precio va con su instante."""
        casos = [(date(2027, 3, 28), 23), (date(2026, 10, 25), 25)]
        for dia, horas in casos:
            with self.subTest(dia=dia):
                precios = convertir_precios_rango(_registros(dia, dia), dia, dia)
                self.assertEqual(len(precios), horas)

    def test_rechaza_huecos_repetidas_y_fuera_de_rango(self):
        """Una factura no se calcula con precios a medias ni duplicados."""
        inicio = fin = date(2026, 11, 16)
        completos = _registros(inicio, fin)
        casos = {
            "hueco": completos[:-1],
            "repetida": completos + completos[:1],
            "fuera": completos + _registros(date(2026, 11, 17), date(2026, 11, 17))[:1],
            "vacio": [],
        }
        for nombre, registros in casos.items():
            with self.subTest(nombre), self.assertRaises(ValueError):
                convertir_precios_rango(registros, inicio, fin)

    def test_rechaza_fin_anterior_al_inicio(self):
        """El rango tiene que ir hacia delante."""
        with self.assertRaises(ValueError):
            convertir_precios_rango(_registros(date(2026, 11, 16), date(2026, 11, 16)),
                                    date(2026, 11, 17), date(2026, 11, 16))


class TestObtenerPreciosRango(unittest.TestCase):
    """La consulta parte los rangos largos en bloques y junta los resultados."""

    def _simular(self, params, **_):
        """Responde a cada petición con las horas exactas que pide."""
        inicio = date.fromisoformat(params["start_date"][:10])
        fin = date.fromisoformat(params["end_date"][:10])
        return _respuesta(_registros(inicio, fin))

    def test_un_rango_corto_es_una_sola_peticion(self):
        """Una factura de un mes no hace 30 peticiones, sino una."""
        with patch("energia.servicios.consultar_precios.httpx.get",
                   side_effect=lambda url, params, **kw: self._simular(params)) as get:
            precios = obtener_precios_rango(date(2026, 11, 1), date(2026, 11, 30))

        self.assertEqual(get.call_count, 1)
        parametros = get.call_args.kwargs["params"]
        self.assertEqual(parametros["start_date"], "2026-11-01T00:00")
        self.assertEqual(parametros["end_date"], "2026-11-30T23:59")
        self.assertEqual(len(precios), 30 * 24)

    def test_un_rango_largo_se_parte_en_bloques(self):
        """Una factura bimestral (60 días, con el cambio de hora de octubre) son 2 peticiones."""
        with patch("energia.servicios.consultar_precios.httpx.get",
                   side_effect=lambda url, params, **kw: self._simular(params)) as get:
            precios = obtener_precios_rango(date(2026, 10, 1), date(2026, 11, 29))

        self.assertEqual(get.call_count, 2)
        self.assertEqual(len(precios), 60 * 24 + 1)
        instantes = [instante for instante, _ in precios]
        self.assertEqual(len(set(instantes)), len(instantes))

    def test_ningun_bloque_llega_a_un_mes(self):
        """Los bloques que REData acepta, comprobados contra la API real el 28-12-2026."""
        casos = [
            (date(2026, 11, 1), date(2026, 11, 30)),   # 1-dic ya da 400
            (date(2026, 11, 15), date(2026, 12, 14)),  # 15-dic ya da 400
            (date(2026, 2, 1), date(2026, 2, 28)),     # 1-mar ya da 400, con solo 29 días
            (date(2026, 1, 31), date(2026, 2, 27)),    # febrero es más corto
            (date(2026, 12, 20), date(2027, 1, 19)),   # cambia de año
        ]
        for inicio, ultimo in casos:
            with self.subTest(inicio=inicio):
                self.assertEqual(_ultimo_dia_del_bloque(inicio), ultimo)

    def test_una_factura_de_febrero_a_marzo_son_dos_peticiones(self):
        """Del 1-feb al 2-mar son 30 días, pero no caben en una petición."""
        with patch("energia.servicios.consultar_precios.httpx.get",
                   side_effect=lambda url, params, **kw: self._simular(params)) as get:
            precios = obtener_precios_rango(date(2026, 2, 1), date(2026, 3, 2))

        fines = [llamada.kwargs["params"]["end_date"] for llamada in get.call_args_list]
        self.assertEqual(fines, ["2026-02-28T23:59", "2026-03-02T23:59"])
        self.assertEqual(len(precios), 30 * 24)

    def test_propaga_errores_http(self):
        """Si REE falla, el error llega a la vista para avisar al usuario."""
        respuesta = httpx.Response(503, request=httpx.Request("GET", URL))
        with patch("energia.servicios.consultar_precios.httpx.get", return_value=respuesta):
            with self.assertRaises(httpx.HTTPStatusError):
                obtener_precios_rango(date(2026, 11, 1), date(2026, 11, 2))


if __name__ == "__main__":
    unittest.main()
