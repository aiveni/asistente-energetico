"""Pruebas del PVPC aplicado a consumos y su presentación web, sin red real."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from energia.consumption_prices import CambioHoraNoAdmitido, estimar_coste_pvpc
from energia.servicios.consumption import leer_consumos_csv


def leer_filas(filas):
    """Convierte filas sintéticas utilizando el lector real de consumos."""
    return leer_consumos_csv(StringIO("fecha_hora,consumo_kwh\n" + filas))


@override_settings(CACHES={"default": {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "consumos-precios-pruebas",
}})
class TestPreciosConsumos(SimpleTestCase):
    """Verifica fechas, cobertura, caché y rechazo previo de días no admitidos."""

    def setUp(self):
        """Aísla la caché entre pruebas sin modificar datos reales."""
        cache.clear()
        self.addCleanup(cache.clear)

    @patch("energia.consumption_prices.obtener_precios_con_cache")
    def test_normaliza_precios_locales_a_utc_en_invierno_y_verano(self, consulta):
        """La hora local de la tarifa se cruza con el instante correcto del consumo."""
        consulta.return_value = {18: Decimal("0.10")}
        for fecha, marca, hora_utc in [
            ("2026-11-15", "2026-11-15T17:00:00Z", 17),
            ("2026-07-15", "2026-07-15T16:00:00Z", 16),
        ]:
            with self.subTest(fecha=fecha):
                consulta.reset_mock()
                resultado = estimar_coste_pvpc(leer_filas(f"{marca},0.40\n"))
                self.assertEqual(resultado["coste_total_eur"], Decimal("0.04"))
                self.assertEqual(resultado["detalle"][0]["fecha_hora"].astimezone(timezone.utc).hour, hora_utc)
                consulta.assert_called_once_with(fecha)

    @patch("energia.consumption_prices.obtener_precios_con_cache")
    def test_al_cruzar_medianoche_consulta_cada_fecha_una_vez(self, consulta):
        """Un precio del primer día no se reutiliza para el segundo día."""
        consulta.side_effect = [{23: Decimal("0.10")}, {0: Decimal("0.30"), 1: Decimal("0.20")}]
        consumos = leer_filas(
            "2026-11-15T23:00:00+01:00,0.40\n"
            "2026-11-16T00:00:00+01:00,0.80\n"
            "2026-11-16T01:00:00+01:00,0.50\n"
        )
        self.assertEqual(estimar_coste_pvpc(consumos)["coste_total_eur"], Decimal("0.38"))
        self.assertEqual(consulta.call_count, 2)
        consulta.assert_any_call("2026-11-15")
        consulta.assert_any_call("2026-11-16")

    @patch("energia.consumption_prices.obtener_precios_con_cache")
    def test_una_semana_puede_abarcar_ocho_fechas_locales(self, consulta):
        """168 horas que empiezan a media tarde se resuelven sin perder su último día."""
        consulta.return_value = dict.fromkeys(range(24), Decimal("0.10"))
        inicio = datetime(2026, 11, 15, 17, tzinfo=timezone.utc)
        consumos = leer_filas("".join(
            f"{(inicio + timedelta(hours=paso)).isoformat()},1\n" for paso in range(168)
        ))
        self.assertEqual(estimar_coste_pvpc(consumos)["coste_total_eur"], Decimal("16.80"))
        self.assertEqual(consulta.call_count, 8)
        self.assertEqual(len({llamada.args[0] for llamada in consulta.call_args_list}), 8)

    @patch("energia.consumption_prices.obtener_precios_con_cache")
    def test_rechaza_precios_ausentes_sin_entregar_un_coste_parcial(self, consulta):
        """El precio de las 18 no sustituye al precio ausente de las 19."""
        consulta.return_value = {18: Decimal("0.10")}
        with self.assertRaisesRegex(ValueError, "Faltan precios"):
            estimar_coste_pvpc(leer_filas(
                "2026-11-15T18:00:00+01:00,0.40\n2026-11-15T19:00:00+01:00,0.80\n"
            ))

    @patch("energia.consumption_prices.obtener_precios_con_cache")
    def test_comprueba_cambios_de_hora_antes_de_consultar(self, consulta):
        """La limitación del conector de precios no implica perder datos de consumo válidos."""
        for marca in ["2026-03-29T01:00:00+01:00", "2026-10-25T02:00:00+02:00"]:
            with self.subTest(marca=marca):
                with self.assertRaises(CambioHoraNoAdmitido):
                    estimar_coste_pvpc(leer_filas(f"{marca},0.40\n"))
        consulta.assert_not_called()

    @patch("httpx.get")
    def test_consulta_redata_y_reutiliza_el_dia_completo(self, consulta):
        """El recorrido real de adaptación y caché usa un HTTP simulado y convierte €/MWh."""
        valores = [
            {"datetime": f"2026-11-15T{hora:02d}:00:00+01:00", "value": 100}
            for hora in range(24)
        ]
        consulta.return_value = httpx.Response(200, request=httpx.Request("GET", "https://ejemplo.test"),
            json={"included": [{"id": "1001", "attributes": {"values": valores}}]})
        consumos = leer_filas("2026-11-15T18:00:00+01:00,0.40\n")
        for _ in range(2):
            resultado = estimar_coste_pvpc(consumos)
            self.assertEqual(resultado["coste_total_eur"], Decimal("0.04"))
        consulta.assert_called_once()
        self.assertEqual(consulta.call_args.kwargs["params"]["geo_ids"], "8741")


@patch("energia.consumption_prices.obtener_precios_con_cache")
class TestCosteConsumosWeb(TestCase):
    """Comprueba la elección de tarifa, los importes y los mensajes sin perder el resumen."""

    @classmethod
    def setUpTestData(cls):
        """Crea una cuenta ficticia únicamente en la base temporal de pruebas."""
        cls.usuario = get_user_model().objects.create_user(username="prueba-coste-consumos")

    def setUp(self):
        """Prepara una sesión de prueba y precios de muestra para la misma fecha."""
        self.client.force_login(self.usuario)
        self.precios = {18: Decimal("0.20"), 19: Decimal("0.12"), 20: Decimal("0.08"), 21: Decimal("0.15")}
        self.ruta = reverse("energia:consumos")

    def _archivo(self):
        """Devuelve una copia independiente del CSV verificable a mano."""
        ruta = Path(__file__).parent / "data" / "consumption_example.csv"
        return SimpleUploadedFile("ejemplo.csv", ruta.read_bytes())

    def _subir(self):
        """Solicita el coste explícitamente con la opción visible del formulario."""
        return self.client.post(self.ruta, {"archivo": self._archivo(), "estimar_pvpc": "on"})

    def test_muestra_coste_redondeado_y_alcance_comprensible(self, consulta):
        """El total se redondea una vez y el usuario puede comprobar fuente y detalle."""
        consulta.return_value = self.precios
        respuesta = self._subir()
        self.assertContains(respuesta, "Coste estimado de la energía")
        self.assertContains(respuesta, "0,35 €")
        self.assertContains(respuesta, "0,1440")
        self.assertContains(respuesta, "No es una factura completa.")
        self.assertContains(respuesta, "el alquiler del contador y los impuestos")
        self.assertContains(respuesta, "https://www.ree.es/es/datos/mercados")
        self.assertContains(respuesta, "Ver cómo se ha calculado por horas")
        self.assertEqual(respuesta.context["estimacion"]["coste_total_eur"], Decimal("0.3480"))
        self.assertEqual(respuesta.context["resumen"]["consumo_total_kwh"], Decimal("2.80"))
        consulta.assert_called_once_with("2026-11-15")

    def test_no_consulta_sin_opcion_archivo_valido_o_autenticacion(self, consulta):
        """Visitar, analizar solo consumo, enviar un archivo inválido o estar fuera no consulta precios."""
        self.client.get(self.ruta)
        respuesta = self.client.post(self.ruta, {"archivo": self._archivo()})
        self.assertIsNone(respuesta.context["estimacion"])
        self.client.post(self.ruta, {"archivo": SimpleUploadedFile("mal.csv", b"incorrecto"), "estimar_pvpc": "on"})
        self.client.logout()
        self._subir()
        consulta.assert_not_called()

    def test_fallos_http_y_datos_incompletos_conservan_consumos(self, consulta):
        """Un fallo de precios muestra el motivo sin cifras inventadas ni datos internos."""
        for fallo in [httpx.ConnectError("detalle-interno"), httpx.ReadTimeout("detalle-interno"), ValueError("detalle-interno")]:
            with self.subTest(fallo=type(fallo).__name__):
                consulta.side_effect = fallo
                respuesta = self._subir()
                self.assertContains(respuesta, "Coste estimado no disponible")
                self.assertContains(respuesta, "Resumen de tu consumo")
                self.assertContains(respuesta, "2,80 kWh")
                self.assertNotContains(respuesta, "detalle-interno")
                self.assertNotContains(respuesta, "0,00 €")
                self.assertIsNone(respuesta.context["estimacion"])
        consulta.side_effect = None
        consulta.return_value = {18: Decimal("0.20")}
        respuesta = self._subir()
        self.assertContains(respuesta, "No hay precios válidos para todas las horas")
        self.assertIsNone(respuesta.context["estimacion"])

    def test_cambio_de_hora_muestra_consumos_y_explica_la_limitacion(self, consulta):
        """La fecha no admitida para precios conserva sus intervalos de consumo válidos."""
        archivo = SimpleUploadedFile("otono.csv", b"fecha_hora,consumo_kwh\n2026-10-25T02:00:00+02:00,0.40\n2026-10-25T02:00:00+01:00,0.80\n")
        respuesta = self.client.post(self.ruta, {"archivo": archivo, "estimar_pvpc": "on"})
        self.assertContains(respuesta, "Tu archivo incluye un día en que cambia la hora")
        self.assertEqual(respuesta.context["resumen"]["numero_intervalos"], 2)
        self.assertIsNone(respuesta.context["estimacion"])
        consulta.assert_not_called()

    def test_costes_cero_y_negativos_son_resultados_validos(self, consulta):
        """Cero se muestra solo si el cálculo lo produce, y los negativos mantienen su signo."""
        for precio, texto in [(Decimal("0"), "0,00 €"), (Decimal("-0.10"), "-0,28 €")]:
            with self.subTest(precio=precio):
                consulta.return_value = dict.fromkeys(range(24), precio)
                respuesta = self._subir()
                self.assertContains(respuesta, texto)
                self.assertIsNone(respuesta.context["error_coste"])

    def test_una_consulta_nueva_no_recupera_el_coste_anterior(self, consulta):
        """El coste no se guarda en sesión ni se reutiliza entre análisis diferentes."""
        consulta.return_value = self.precios
        self._subir()
        for respuesta in [self.client.get(self.ruta), self.client.post(self.ruta, {"archivo": self._archivo()})]:
            self.assertIsNone(respuesta.context["estimacion"])
            self.assertIsNone(respuesta.context["error_coste"])
        self.assertNotIn("estimacion", self.client.session)

    def test_la_peticion_de_coste_tambien_exige_csrf(self, consulta):
        """La opción de precios no evita la protección CSRF ni dispara consultas rechazadas."""
        consulta.return_value = self.precios
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)
        cliente.get(self.ruta)
        respuesta = cliente.post(self.ruta, {"archivo": self._archivo(), "estimar_pvpc": "on"})
        self.assertEqual(respuesta.status_code, 403)
        consulta.assert_not_called()
        respuesta = cliente.post(self.ruta, {
            "archivo": self._archivo(), "estimar_pvpc": "on",
            "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
        })
        self.assertContains(respuesta, "0,35 €")
