"""Pruebas de la página «Mi factura», con los precios de REE simulados."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import httpx
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from energia.cache_precios import obtener_precios_rango_con_cache
from energia.servicios.periods import periodo_2_0td

PRECIO = {"punta": Decimal("0.20"), "llano": Decimal("0.15"), "valle": Decimal("0.10")}


def _precios_semana():
    """Una semana de noviembre con un precio fijo por periodo."""
    inicio = datetime(2026, 11, 15, 23, tzinfo=timezone.utc)  # 16-11 00:00 en Madrid
    instantes = [inicio + timedelta(hours=h) for h in range(7 * 24)]
    return [(instante, PRECIO[periodo_2_0td(instante)]) for instante in instantes]


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                                       "LOCATION": "pruebas-factura"}})
class TestPaginaFactura(SimpleTestCase):
    """La página calcula reparto y ahorro según la tarifa, sin pedir cuenta."""

    def setUp(self):
        """Limpia la caché y prepara una factura PVPC de ejemplo."""
        cache.clear()
        self.addCleanup(cache.clear)
        self.url = reverse("energia:factura")
        self.factura = {
            "tarifa": "pvpc", "kwh_punta": "120", "kwh_llano": "80", "kwh_valle": "200",
            "fecha_inicio": "2026-11-16", "fecha_fin": "2026-11-22", "porcentaje": "20",
        }

    def test_get_muestra_el_formulario_sin_cuenta(self):
        """Cualquiera puede abrirla; nada se calcula hasta enviar."""
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Revisar mi factura")
        self.assertContains(respuesta, "Qué necesitas de tu factura")
        self.assertIn("no-store", respuesta["Cache-Control"])

    @patch("energia.views.obtener_precios_rango_con_cache", return_value=_precios_semana())
    def test_pvpc_usa_precios_medios_de_ree(self, obtener):
        """120 kWh en punta, 20 %: 24 kWh × (0,20 − 0,10) = 2,40 € de ahorro."""
        respuesta = self.client.post(self.url, self.factura)

        obtener.assert_called_once_with(date(2026, 11, 16), date(2026, 11, 22))
        self.assertContains(respuesta, "El 30 % de tu energía la gastas en punta.")
        self.assertContains(respuesta, "Ahorrarías 2,40 € en esta factura.")
        self.assertContains(respuesta, "24,00 kWh")
        self.assertContains(respuesta, "precio medio de cada periodo")

    @patch("energia.views.obtener_precios_rango_con_cache")
    def test_precio_por_periodo_usa_los_precios_escritos(self, obtener):
        """Con mercado libre no se consulta REE: 24 × (0,18 − 0,09) = 2,16 €."""
        datos = {**self.factura, "tarifa": "periodos", "precio_punta": "0,18",
                 "precio_llano": "0,14", "precio_valle": "0,09"}
        respuesta = self.client.post(self.url, datos)

        obtener.assert_not_called()
        self.assertContains(respuesta, "Ahorrarías 2,16 € en esta factura.")

    def test_precio_por_periodo_exige_los_tres_precios(self):
        """Sin precios no hay cálculo; el error sale junto a cada campo."""
        respuesta = self.client.post(self.url, {**self.factura, "tarifa": "periodos"})
        self.assertContains(respuesta, "Este dato hace falta para tu tarifa.", count=3)
        self.assertNotContains(respuesta, "Ahorrarías")

    @patch("energia.views.obtener_precios_rango_con_cache")
    def test_precio_unico_explica_que_no_hay_ahorro(self, obtener):
        """Si todas las horas cuestan igual, se dice claro y no se inventa ahorro."""
        respuesta = self.client.post(self.url, {**self.factura, "tarifa": "unico"})

        obtener.assert_not_called()
        self.assertContains(respuesta, "la hora no cambia el precio")
        self.assertNotContains(respuesta, "Ahorrarías")

    def test_no_lo_se_explica_como_saberlo_sin_pedir_datos(self):
        """«No lo sé» no exige kWh ni fechas: enseña cómo mirar la factura."""
        respuesta = self.client.post(self.url, {"tarifa": "no_se", "porcentaje": "20"})
        self.assertContains(respuesta, "Cómo saber qué tarifa tienes")
        self.assertNotContains(respuesta, "Este dato hace falta")

    def test_valida_las_fechas(self):
        """Fechas al revés, futuras, demasiado cortas o demasiado largas."""
        casos = {
            "al revés": ("2026-11-22", "2026-11-16", "posterior a la fecha de inicio"),
            "futura": ("2026-11-16", "2099-01-01", "ya pasada"),
            "corta": ("2026-11-16", "2026-11-18", "al menos 7 días"),
            "larga": ("2026-01-01", "2026-06-30", "como mucho 70 días"),
        }
        for nombre, (inicio, fin, mensaje) in casos.items():
            with self.subTest(nombre):
                datos = {**self.factura, "fecha_inicio": inicio, "fecha_fin": fin}
                self.assertContains(self.client.post(self.url, datos), mensaje)

    def test_rechaza_consumo_total_cero(self):
        """Con todo a cero no hay reparto posible."""
        datos = {**self.factura, "kwh_punta": "0", "kwh_llano": "0", "kwh_valle": "0"}
        self.assertContains(self.client.post(self.url, datos), "al menos un consumo mayor que cero")

    @patch("energia.views.obtener_precios_rango_con_cache",
           side_effect=httpx.ConnectError("sin conexión"))
    def test_avisa_si_ree_no_responde(self, _):
        """Un fallo de REE se explica y el formulario conserva lo escrito."""
        respuesta = self.client.post(self.url, self.factura)
        self.assertContains(respuesta, "No hemos podido consultar los precios")
        self.assertContains(respuesta, 'value="120"')

    @patch("energia.cache_precios.obtener_precios_rango", return_value=_precios_semana())
    def test_la_cache_evita_repetir_la_consulta(self, obtener):
        """Dos facturas con las mismas fechas hacen una sola consulta a REE."""
        for _ in range(2):
            obtener_precios_rango_con_cache(date(2026, 11, 16), date(2026, 11, 22))
        obtener.assert_called_once()
