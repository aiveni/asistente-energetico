"""Pruebas de la fecha de actualización de Red Eléctrica, sin usar internet.

Sus condiciones de uso piden citarla como fuente y decir cuándo se actualizaron
los datos. Estas pruebas cubren el camino entero: la respuesta de REData, la
caché y las páginas que enseñan precios.
"""

import json
import pickle
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from energia.cache_precios import obtener_precios_con_cache
from energia.servicios.adaptador_precios import PreciosDia, PreciosRango, leer_actualizacion
from energia.servicios.consultar_precios import URL, obtener_precios, obtener_precios_rango
from energia.tests.test_price_range import _registros

MADRID = ZoneInfo("Europe/Madrid")
PUBLICADO = datetime(2026, 12, 27, 20, 45, 56, tzinfo=MADRID)
CACHE_LOCAL = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                           "LOCATION": "energia-tests-actualizacion"}}


def _respuesta(registros, actualizado="2026-12-27T20:45:56.000+01:00"):
    """Respuesta de REData con la serie PVPC y, si se da, su «last-update»."""
    atributos = {"values": registros}
    if actualizado is not None:
        atributos["last-update"] = actualizado
    datos = {"included": [{"id": "1001", "attributes": atributos}]}
    return httpx.Response(200, text=json.dumps(datos), request=httpx.Request("GET", URL))


def _ahora_fijo(ahora):
    """Simula «ahora» sin tocar las demás conversiones de hora (el filtro date también usa localtime)."""
    real = timezone.localtime
    return lambda valor=None, *args, **kwargs: ahora if valor is None else real(valor, *args, **kwargs)


def _dia(valor=100):
    """Las 24 horas de un día de prueba como PreciosDia (100 €/MWh = 0,1 €/kWh)."""
    return PreciosDia({h: Decimal(valor + h) / 1000 for h in range(24)}, PUBLICADO)


class TestLeerActualizacion(SimpleTestCase):
    """El «last-update» se lee en hora de Madrid y nunca bloquea los precios."""

    def test_lee_la_fecha_con_zona(self):
        """La fecha de REData con +01:00 queda en hora de Madrid."""
        self.assertEqual(leer_actualizacion("2026-12-27T20:45:56.000+01:00"), PUBLICADO)

    def test_sin_fecha_o_mal_escrita_devuelve_none(self):
        """Sin zona, vacía, con otro tipo o ausente: None, sin error."""
        for valor in (None, "", "ayer", 20261227, "2026-12-27T20:45:56"):
            with self.subTest(valor=valor):
                self.assertIsNone(leer_actualizacion(valor))


class TestPreciosConFecha(SimpleTestCase):
    """PreciosDia y PreciosRango se usan como dict y lista normales."""

    def test_se_comparan_como_un_dict_y_una_lista(self):
        """Las pruebas y el motor pueden seguir usando dict y list sin cambios."""
        self.assertEqual(PreciosDia({0: Decimal("0.1")}, PUBLICADO), {0: Decimal("0.1")})
        self.assertEqual(PreciosRango([(1, 2)], PUBLICADO), [(1, 2)])

    def test_la_fecha_sobrevive_a_pickle(self):
        """La caché de Django guarda con pickle: la fecha no se puede perder ahí."""
        for precios in (_dia(), PreciosRango([(1, Decimal("0.1"))], PUBLICADO)):
            with self.subTest(tipo=type(precios).__name__):
                copia = pickle.loads(pickle.dumps(precios))
                self.assertEqual(copia, precios)
                self.assertEqual(copia.actualizado, PUBLICADO)


class TestConsultaConFecha(SimpleTestCase):
    """La consulta a REData devuelve los precios con su fecha de actualización."""

    def test_un_dia_lleva_la_fecha_de_ree(self):
        """obtener_precios guarda el «last-update» de la serie PVPC."""
        dia = date(2026, 12, 28)
        with patch("energia.servicios.consultar_precios.httpx.get",
                   return_value=_respuesta(_registros(dia, dia))):
            precios = obtener_precios("2026-12-28")

        self.assertEqual(len(precios), 24)
        self.assertEqual(precios.actualizado, PUBLICADO)

    def test_sin_fecha_los_precios_siguen_valiendo(self):
        """Si REE no manda «last-update», los precios llegan igual con None."""
        dia = date(2026, 12, 28)
        with patch("energia.servicios.consultar_precios.httpx.get",
                   return_value=_respuesta(_registros(dia, dia), actualizado=None)):
            precios = obtener_precios("2026-12-28")

        self.assertEqual(len(precios), 24)
        self.assertIsNone(precios.actualizado)

    def test_un_rango_en_dos_bloques_usa_la_fecha_mas_reciente(self):
        """Con más de 31 días hay dos peticiones: vale la actualización más nueva."""
        inicio, fin = date(2026, 10, 1), date(2026, 11, 5)
        corte = inicio + timedelta(days=30)
        respuestas = [
            _respuesta(_registros(inicio, corte), "2026-11-30T10:00:00.000+01:00"),
            _respuesta(_registros(corte + timedelta(days=1), fin), "2026-12-27T20:45:56.000+01:00"),
        ]
        with patch("energia.servicios.consultar_precios.httpx.get", side_effect=respuestas):
            precios = obtener_precios_rango(inicio, fin)

        self.assertIsInstance(precios, PreciosRango)
        self.assertEqual(precios.actualizado, PUBLICADO)


@override_settings(CACHES=CACHE_LOCAL)
class TestCacheConFecha(SimpleTestCase):
    """La caché devuelve la fecha también la segunda vez, sin volver a REE."""

    def setUp(self):
        """Empieza y termina cada prueba con la caché vacía."""
        cache.clear()
        self.addCleanup(cache.clear)

    def test_la_segunda_lectura_conserva_la_fecha(self):
        """La segunda llamada sale de la caché y sigue sabiendo cuándo publicó REE."""
        with patch("energia.cache_precios.obtener_precios", return_value=_dia()) as consulta:
            obtener_precios_con_cache("2026-12-28")
            segunda = obtener_precios_con_cache("2026-12-28")

        consulta.assert_called_once()
        self.assertEqual(segunda.actualizado, PUBLICADO)


@override_settings(CACHES=CACHE_LOCAL)
class TestPaginasCitanLaFecha(SimpleTestCase):
    """Cada página con precios de REE la enlaza como fuente y dice cuándo se actualizaron."""

    TEXTO = "datos actualizados el 27/12/2026 a las 20:45"
    ENLACE = "https://www.ree.es/es/datos/mercados"

    def setUp(self):
        """Empieza y termina cada prueba con la caché vacía."""
        cache.clear()
        self.addCleanup(cache.clear)

    def test_portada(self):
        """La tarjeta de hoy cita a REE con la fecha."""
        ahora = datetime(2026, 12, 28, 10, 15, tzinfo=MADRID)
        with patch("web.views.timezone.localtime", side_effect=_ahora_fijo(ahora)), \
                patch("web.views.obtener_precios_con_cache", return_value=_dia()):
            respuesta = self.client.get(reverse("web:portada"))

        self.assertContains(respuesta, self.ENLACE)
        self.assertContains(respuesta, self.TEXTO)

    def test_portada_sin_fecha_no_inventa_ninguna(self):
        """Con un dict normal (sin fecha) se cita la fuente y no sale fecha."""
        ahora = datetime(2026, 12, 28, 10, 15, tzinfo=MADRID)
        with patch("web.views.timezone.localtime", side_effect=_ahora_fijo(ahora)), \
                patch("web.views.obtener_precios_con_cache", return_value=dict(_dia())):
            respuesta = self.client.get(reverse("web:portada"))

        self.assertContains(respuesta, self.ENLACE)
        self.assertNotContains(respuesta, "datos actualizados")

    def test_horas_baratas(self):
        """El resultado del planificador cita a REE con la fecha."""
        with patch("energia.views.obtener_precios_con_cache", return_value=_dia()):
            respuesta = self.client.get(reverse("energia:planificador"),
                                        {"fecha": "2026-12-28", "inicio": "18", "fin": "22"})

        self.assertContains(respuesta, self.ENLACE)
        self.assertContains(respuesta, self.TEXTO)

    def test_factura_pvpc(self):
        """La factura PVPC cita a REE con la fecha del rango."""
        inicio = date.today() - timedelta(days=40)
        fin = inicio + timedelta(days=29)
        precios = PreciosRango(
            [(datetime.combine(inicio + timedelta(days=d), datetime.min.time(), tzinfo=MADRID)
              + timedelta(hours=h), Decimal("0.1"))
             for d in range(30) for h in range(24)],
            PUBLICADO,
        )
        datos = {"tarifa": "pvpc", "kwh_punta": "100", "kwh_llano": "80", "kwh_valle": "200",
                 "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(), "porcentaje": "20"}
        with patch("energia.views.obtener_precios_rango_con_cache", return_value=precios):
            respuesta = self.client.post(reverse("energia:factura"), datos)

        self.assertContains(respuesta, self.ENLACE)
        self.assertContains(respuesta, self.TEXTO)


class TestConsumosConFecha(SimpleTestCase):
    """El coste de Mis consumos lleva la actualización más reciente de sus días."""

    def test_varios_dias_usan_la_fecha_mas_nueva(self):
        """Dos días con fechas distintas: se cita la más reciente; un dict sin fecha no cuenta."""
        from energia.consumption_prices import estimar_coste_pvpc

        antes = PreciosDia(_dia(), datetime(2026, 12, 26, 20, 40, tzinfo=MADRID))
        consumos = [
            {"fecha_hora": datetime(2026, 12, 27, 10, tzinfo=MADRID), "consumo_kwh": Decimal("1")},
            {"fecha_hora": datetime(2026, 12, 28, 10, tzinfo=MADRID), "consumo_kwh": Decimal("1")},
            {"fecha_hora": datetime(2026, 12, 29, 10, tzinfo=MADRID), "consumo_kwh": Decimal("1")},
        ]
        por_dia = {"2026-12-27": antes, "2026-12-28": _dia(), "2026-12-29": dict(_dia())}
        with patch("energia.consumption_prices.obtener_precios_con_cache", side_effect=por_dia.get):
            estimacion = estimar_coste_pvpc(consumos)

        self.assertEqual(estimacion["precios_actualizados"], PUBLICADO)
