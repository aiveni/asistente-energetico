"""Pruebas del formulario y de las comparaciones temporales sin guardar historial."""

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from energia.forms import DesplazamientoForm
from energia.scenario_context import crear_contexto_comparacion, recuperar_contexto_comparacion
from energia.servicios.consumption import leer_consumos_csv
from energia.servicios.costs import estimar_coste_energia


def muestra_comparacion():
    """Devuelve consumos y precios ficticios con un cambio verificable de 0,0480 €."""
    ruta = Path(__file__).parent / "data" / "consumption_example.csv"
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        consumos = leer_consumos_csv(archivo)
    precios = {
        fila["fecha_hora"].astimezone(timezone.utc): Decimal(precio)
        for fila, precio in zip(consumos, ["0.20", "0.12", "0.08", "0.15"])
    }
    return consumos, precios


class TestDesplazamientoForm(SimpleTestCase):
    """Verifica los datos que la persona elige antes de llamar al comparador."""

    def setUp(self):
        """Prepara una selección de origen y destino que existe en el archivo."""
        self.consumos, _ = muestra_comparacion()
        self.datos = {"contexto": "ejemplo", "origen": "0", "destino": "2",
                      "energia_kwh": "0,40", "confirmar_flexibilidad": "on"}

    def test_admite_coma_y_punto_decimal(self):
        """Ambas formas habituales de escribir la cantidad se convierten a Decimal."""
        for cantidad in ["0,40", "0.40"]:
            with self.subTest(cantidad=cantidad):
                formulario = DesplazamientoForm(self.consumos, {**self.datos, "energia_kwh": cantidad})
                self.assertTrue(formulario.is_valid(), formulario.errors)
                self.assertEqual(formulario.cleaned_data["energia_kwh"], Decimal("0.40"))
                self.assertEqual(formulario.cleaned_data["origen"], 0)
                self.assertEqual(formulario.cleaned_data["destino"], 2)

    def test_rechaza_horas_iguales_o_inexistentes(self):
        """Modificar el selector no permite salir del archivo ni elegir la misma hora."""
        for campos in [{"destino": "0"}, {"origen": "999"}, {"destino": "-1"}, {"origen": "0.5"}, {"destino": ""}]:
            with self.subTest(campos=campos):
                formulario = DesplazamientoForm(self.consumos, {**self.datos, **campos})
                self.assertFalse(formulario.is_valid())
                self.assertTrue("origen" in formulario.errors or "destino" in formulario.errors)

    def test_rechaza_cantidades_invalidas_o_superiores_al_origen(self):
        """La cantidad positiva admite hasta seis decimales y no puede superar lo medido."""
        for cantidad in ["", "0", "-0,1", "NaN", "Infinity", "0,41", "0,0000001", "9999999"]:
            with self.subTest(cantidad=cantidad):
                formulario = DesplazamientoForm(self.consumos, {**self.datos, "energia_kwh": cantidad})
                self.assertFalse(formulario.is_valid())
                self.assertIn("energia_kwh", formulario.errors)

    def test_pide_confirmar_que_la_energia_se_puede_mover(self):
        """La curva de consumo no determina por sí sola qué parte es flexible."""
        formulario = DesplazamientoForm(self.consumos, {**self.datos, "confirmar_flexibilidad": ""})
        self.assertFalse(formulario.is_valid())
        self.assertIn("confirmar_flexibilidad", formulario.errors)


class TestContextoComparacion(SimpleTestCase):
    """Comprueba la consulta firmada, su propiedad, vigencia y reconstrucción."""

    def setUp(self):
        """Genera una consulta temporal con los mismos datos usados para calcular el coste."""
        self.consumos, self.precios = muestra_comparacion()
        self.estimacion = estimar_coste_energia(self.consumos, self.precios)
        self.token = crear_contexto_comparacion(self.consumos, self.estimacion, 10)

    def test_recupera_energia_y_precios_sin_perder_decimales(self):
        """La ida y vuelta conserva los datos y la referencia económica del análisis."""
        consumos, precios = recuperar_contexto_comparacion(self.token, 10)
        self.assertEqual(consumos, self.consumos)
        self.assertEqual(precios, self.precios)
        self.assertEqual(estimar_coste_energia(consumos, precios), self.estimacion)

    def test_rechaza_alteraciones_otra_cuenta_y_entradas_no_admitidas(self):
        """Ningún dato se recupera si cambia la firma o la cuenta propietaria."""
        for token, usuario in [(self.token + "x", 10), (self.token, 11), ("", 10), (None, 10), ("x" * 150001, 10)]:
            with self.subTest(usuario=usuario, longitud=len(token) if token is not None else None):
                with self.assertRaises(signing.BadSignature):
                    recuperar_contexto_comparacion(token, usuario)

    def test_rechaza_una_consulta_caducada(self):
        """Una consulta anterior a quince minutos requiere volver a cargar el archivo."""
        with patch("django.core.signing.time.time", return_value=time.time() + 901):
            with self.assertRaises(signing.SignatureExpired):
                recuperar_contexto_comparacion(self.token, 10)

    def test_rechaza_formatos_firmados_incompatibles(self):
        """Cambios de versión o estructuras incompletas no provocan errores internos."""
        for datos in [[], {"version": 2, "usuario": "10"}, {"version": 1, "usuario": "10", "consumos": [], "precios": []}]:
            with self.subTest(datos=datos):
                token = signing.dumps(datos, salt="energia.comparacion.v1")
                with self.assertRaises(signing.BadSignature):
                    recuperar_contexto_comparacion(token, 10)

    def test_admite_la_semana_completa_sin_perder_intervalos(self):
        """El contexto conserva los 168 intervalos y sus precios y cabe en el campo oculto."""
        inicio = datetime(2026, 11, 15, tzinfo=timezone.utc)
        consumos = leer_consumos_csv(StringIO("fecha_hora,consumo_kwh\n" + "".join(
            f"{(inicio + timedelta(hours=hora)).isoformat()},1\n" for hora in range(168)
        )))
        precios = {fila["fecha_hora"].astimezone(timezone.utc): Decimal("0.10") for fila in consumos}
        token = crear_contexto_comparacion(consumos, estimar_coste_energia(consumos, precios), 10)
        recuperados, tarifas = recuperar_contexto_comparacion(token, 10)
        self.assertEqual(recuperados, consumos)
        self.assertEqual(tarifas, precios)
        self.assertLess(len(token), 150000)


@patch("energia.consumption_prices.obtener_precios_con_cache")
class TestComparacionWeb(TestCase):
    """Comprueba la elección del cambio, su resultado y el aislamiento de cada consulta."""

    @classmethod
    def setUpTestData(cls):
        """Crea usuarios ficticios solo en la base temporal de las pruebas."""
        cls.usuario = get_user_model().objects.create_user(username="comparacion-prueba")
        cls.otro = get_user_model().objects.create_user(username="otra-cuenta-prueba")

    def setUp(self):
        """Prepara una sesión de prueba y la ruta del análisis."""
        self.client.force_login(self.usuario)
        self.ruta = reverse("energia:consumos")
        self.precios = {18: Decimal("0.20"), 19: Decimal("0.12"), 20: Decimal("0.08"), 21: Decimal("0.15")}

    def _iniciar(self, consulta, precios=None):
        """Sube el CSV por la ruta real y extrae el contexto presentado en el formulario."""
        consulta.return_value = precios if precios is not None else self.precios
        ruta = Path(__file__).parent / "data" / "consumption_example.csv"
        respuesta = self.client.post(self.ruta, {
            "archivo": SimpleUploadedFile("ejemplo.csv", ruta.read_bytes()), "estimar_pvpc": "on",
        })
        self.assertContains(respuesta, "Prueba un cambio de horario")
        formulario = respuesta.context["formulario_comparacion"]
        self.assertIsNotNone(formulario)
        return formulario["contexto"].value()

    def _comparar(self, token, **campos):
        """Compara sin reenviar el archivo ni consultar de nuevo los precios."""
        datos = {"accion": "comparar", "contexto": token, "origen": "0", "destino": "2",
                 "energia_kwh": "0,40", "confirmar_flexibilidad": "on", **campos}
        return self.client.post(self.ruta, datos)

    def test_compara_sin_reenviar_csv_y_con_los_mismos_precios(self, consulta):
        """La cuenta manual llega al HTML usando la referencia original y manteniendo energía."""
        token = self._iniciar(consulta)
        consulta.reset_mock()
        consulta.side_effect = AssertionError("Una comparación no debe volver a consultar precios")
        respuesta = self._comparar(token)
        self.assertContains(respuesta, "Ahorrarías 0,05 €")
        self.assertContains(respuesta, "0,35 €")
        self.assertContains(respuesta, "0,30 €")
        self.assertContains(respuesta, "El consumo total seguiría siendo 2,80 kWh")
        comparacion = respuesta.context["comparacion"]
        self.assertEqual(comparacion["coste_actual_eur"], Decimal("0.3480"))
        self.assertEqual(comparacion["coste_simulado_eur"], Decimal("0.3000"))
        self.assertEqual(sum(fila["consumo_kwh"] for fila in comparacion["consumos_simulados"]), Decimal("2.80"))
        self.assertEqual(respuesta.context["cambios"][0]["despues_kwh"], Decimal("0"))
        self.assertEqual(respuesta.context["cambios"][1]["despues_kwh"], Decimal("1.20"))
        consulta.assert_not_called()

    def test_cada_comparacion_parte_del_archivo_original(self, consulta):
        """Cambiar la cantidad tras una prueba anterior no acumula desplazamientos."""
        token = self._iniciar(consulta)
        self._comparar(token)
        respuesta = self._comparar(token, energia_kwh="0,10")
        self.assertEqual(respuesta.context["comparacion"]["coste_simulado_eur"], Decimal("0.3360"))
        self.assertEqual(respuesta.context["comparacion"]["consumos_simulados"][0]["consumo_kwh"], Decimal("0.30"))
        self.assertEqual(respuesta.context["formulario_comparacion"]["contexto"].value(), token)

    def test_explica_coste_mayor_igual_y_diferencias_inferiores_al_centimo(self, consulta):
        """El texto distingue aumentos, empates y cambios que se redondearían a cero."""
        casos = [
            (None, {"origen": "2", "destino": "0"}, "El coste aumentaría 0,05 €"),
            (dict.fromkeys(range(24), Decimal("0.10")), {}, "El coste de la energía sería el mismo"),
            (None, {"energia_kwh": "0,01"}, "El ahorro sería inferior a 0,01 €"),
            (None, {"origen": "2", "destino": "0", "energia_kwh": "0,01"}, "El aumento sería inferior a 0,01 €"),
        ]
        for precios, campos, texto in casos:
            with self.subTest(texto=texto):
                token = self._iniciar(consulta, precios)
                respuesta = self._comparar(token, **campos)
                self.assertContains(respuesta, texto)
                self.assertNotContains(respuesta, "Ahorrarías 0,00 €")

    def test_errores_del_formulario_conservan_el_analisis_original(self, consulta):
        """Errores de cantidad o disponibilidad no borran los consumos ni calculan un cambio."""
        token = self._iniciar(consulta)
        consulta.reset_mock()
        for campos in [{"destino": "0"}, {"energia_kwh": "0,41"}, {"confirmar_flexibilidad": ""}, {"origen": "999"}]:
            with self.subTest(campos=campos):
                respuesta = self._comparar(token, **campos)
                self.assertContains(respuesta, "Resumen de tu consumo")
                self.assertIsNone(respuesta.context["comparacion"])
                self.assertTrue(respuesta.context["formulario_comparacion"].errors)
                self.assertEqual(respuesta.context["resumen"]["consumo_total_kwh"], Decimal("2.80"))
        consulta.assert_not_called()

    def test_contexto_alterado_ausente_o_caducado_pide_nueva_subida(self, consulta):
        """Un contexto no verificable nunca recupera ni muestra los datos de la consulta."""
        token = self._iniciar(consulta)
        consulta.reset_mock()
        respuestas = [self._comparar(token + "x"), self._comparar("")]
        with patch("django.core.signing.time.time", return_value=time.time() + 901):
            respuestas.append(self._comparar(token))
        for respuesta in respuestas:
            self.assertContains(respuesta, "Vuelve a subir el archivo para comparar")
            self.assertNotContains(respuesta, "Resumen de tu consumo")
            self.assertIsNone(respuesta.context["resumen"])
        consulta.assert_not_called()

    def test_otra_cuenta_no_puede_recuperar_la_consulta(self, consulta):
        """La firma está vinculada al usuario que recibió el análisis."""
        token = self._iniciar(consulta)
        self.client.force_login(self.otro)
        respuesta = self._comparar(token)
        self.assertIsNone(respuesta.context["resumen"])
        self.assertContains(respuesta, "Esta consulta ha caducado o ya no es válida")

    def test_sin_sesion_no_se_recupera_ningun_contexto(self, consulta):
        """El acceso se comprueba antes de leer la consulta firmada."""
        self.client.logout()
        with patch("energia.views.recuperar_contexto_comparacion") as recuperar:
            respuesta = self._comparar("contenido")
            self.assertRedirects(respuesta, reverse("login") + "?next=" + self.ruta)
            recuperar.assert_not_called()
        consulta.assert_not_called()

    def test_la_comparacion_exige_csrf(self, consulta):
        """Conocer el contexto no sustituye al token CSRF de la sesión autenticada."""
        token = self._iniciar(consulta)
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)
        cliente.get(self.ruta)
        datos = {"accion": "comparar", "contexto": token, "origen": "0", "destino": "2",
                 "energia_kwh": "0,40", "confirmar_flexibilidad": "on"}
        with patch("energia.views.recuperar_contexto_comparacion") as recuperar:
            self.assertEqual(cliente.post(self.ruta, datos).status_code, 403)
            recuperar.assert_not_called()
        respuesta = cliente.post(self.ruta, {**datos, "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value})
        self.assertContains(respuesta, "Ahorrarías 0,05 €")

    def test_no_guarda_el_resultado_en_sesion_y_un_get_empieza_sin_analisis(self, consulta):
        """La consulta solo viaja en el formulario y todas las respuestas impiden caché."""
        token = self._iniciar(consulta)
        sesion = dict(self.client.session)
        respuesta = self._comparar(token)
        self.assertEqual(dict(self.client.session), sesion)
        self.assertIn("no-store", respuesta.headers["Cache-Control"])
        nueva = self.client.get(self.ruta)
        self.assertIsNone(nueva.context["resumen"])
        self.assertIsNone(nueva.context["formulario_comparacion"])
