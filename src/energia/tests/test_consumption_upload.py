"""Pruebas de archivos de consumo, acceso y resultados web sin servicios externos."""

from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from energia.forms import ConsumosForm


CABECERA = b"fecha_hora,consumo_kwh\n"
FILA = b"2026-11-15T18:00:00+01:00,0.40\n"


class TestConsumosForm(SimpleTestCase):
    """Comprueba los límites del archivo y los errores de contenido antes de resumir."""

    def test_acepta_utf8_con_o_sin_bom_sin_confiar_en_el_mime(self):
        """La extensión y el contenido válido bastan aunque el navegador declare otro MIME."""
        for prefijo in [b"", b"\xef\xbb\xbf"]:
            with self.subTest(prefijo=prefijo):
                archivo = SimpleUploadedFile("ejemplo.CSV", prefijo + CABECERA + FILA)
                formulario = ConsumosForm({}, {"archivo": archivo})
                self.assertTrue(formulario.is_valid(), formulario.errors)
                self.assertEqual(formulario.cleaned_data["resumen"]["consumo_total_kwh"], Decimal("0.40"))

    def test_acepta_exactamente_64_kib_y_rechaza_un_byte_mas(self):
        """Se mide el contenido real, incluso si el tamaño declarado fuera incorrecto."""
        contenido = CABECERA + FILA
        contenido += b"\n" * (65536 - len(contenido))
        formulario = ConsumosForm({}, {"archivo": SimpleUploadedFile("ejemplo.csv", contenido)})
        self.assertTrue(formulario.is_valid(), formulario.errors)
        for falsificar in [False, True]:
            with self.subTest(falsificar=falsificar):
                archivo = SimpleUploadedFile("ejemplo.csv", contenido + b"\n")
                if falsificar:
                    archivo.size = 1
                formulario = ConsumosForm({}, {"archivo": archivo})
                self.assertFalse(formulario.is_valid())
                self.assertIn("64 KiB", formulario.errors["archivo"][0])

    def test_rechaza_archivos_y_datos_no_admitidos(self):
        """Extensión, codificación, estructura, valores y continuidad producen errores de campo."""
        casos = [
            ("ejemplo.txt", CABECERA + FILA),
            ("ejemplo.csv", b"\xff\xfe"),
            ("ejemplo.csv", b""),
            ("ejemplo.csv", CABECERA + b"\x00"),
            ("ejemplo.csv", CABECERA + b'2026-11-15T18:00:00+01:00,"0.40'),
            ("ejemplo.csv", b"otra,columna\n1,2\n"),
            ("ejemplo.csv", CABECERA + FILA + FILA),
            ("ejemplo.csv", CABECERA + FILA + b"2026-11-15T20:00:00+01:00,0.2\n"),
            ("ejemplo.csv", CABECERA + b"0001-01-01T00:00:00+14:00,0.4\n"),
            ("ejemplo.csv", CABECERA + b"2026-11-15T18:00:00+01:00,1E9999999\n"),
        ]
        for nombre, contenido in casos:
            with self.subTest(nombre=nombre, contenido=contenido[:90]):
                formulario = ConsumosForm({}, {"archivo": SimpleUploadedFile(nombre, contenido)})
                self.assertFalse(formulario.is_valid())
                self.assertIn("archivo", formulario.errors)
                self.assertNotIn("resumen", formulario.cleaned_data)

    def test_el_archivo_es_obligatorio(self):
        """Un POST sin archivo recibe una indicación para seleccionarlo."""
        formulario = ConsumosForm({}, {})
        self.assertFalse(formulario.is_valid())
        self.assertIn("archivo", formulario.errors)


class TestSubidaConsumos(TestCase):
    """Comprueba autenticación, CSRF, resultado calculado y ausencia de historial."""

    @classmethod
    def setUpTestData(cls):
        """Crea una cuenta ficticia únicamente en la base temporal de pruebas."""
        cls.usuario = get_user_model().objects.create_user(username="prueba-consumos")

    def _archivo(self):
        """Abre una copia independiente de la muestra ficticia para cada petición."""
        ruta = Path(__file__).parent / "data" / "consumption_example.csv"
        return SimpleUploadedFile("ejemplo.csv", ruta.read_bytes(), "text/csv")

    def test_pagina_publica_ofrece_acceso_sin_formulario_de_archivos(self):
        """Las visitas ven el formato y el enlace que vuelve a consumos tras entrar."""
        respuesta = self.client.get(reverse("energia:consumos"))
        self.assertContains(respuesta, "Entrar para analizar")
        self.assertNotContains(respuesta, 'type="file"')
        self.assertContains(respuesta, reverse("login") + "?next=" + reverse("energia:consumos"))

    @patch("energia.views.ConsumosForm")
    def test_post_anonimo_no_analiza_el_archivo(self, formulario):
        """La autenticación precede a la validación del contenido privado."""
        respuesta = self.client.post(reverse("energia:consumos"), {"archivo": self._archivo()})
        self.assertRedirects(respuesta, reverse("login") + "?next=" + reverse("energia:consumos"))
        formulario.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_subida_autenticada_muestra_el_resumen_sin_consultar_precios(self, precios):
        """El resumen web coincide con la suma manual y no persiste datos en sesión."""
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse("energia:consumos"), {"archivo": self._archivo()})
        self.assertContains(respuesta, "Resumen de tu consumo")
        self.assertContains(respuesta, "2,80 kWh")
        self.assertContains(respuesta, "Consumo por día")
        self.assertContains(respuesta, "Ver detalle horario (4 intervalos)")
        self.assertContains(respuesta, "Un día puede estar representado parcialmente.")
        self.assertContains(respuesta, "1,20 kWh")
        self.assertContains(respuesta, "15/11/2026 22:00 +0100")
        self.assertEqual(respuesta.context["resumen"]["numero_intervalos"], 4)
        self.assertIn("no-store", respuesta.headers["Cache-Control"])
        self.assertNotIn("resumen", self.client.session)
        precios.assert_not_called()

    def test_los_errores_y_consultas_nuevas_no_reutilizan_resultados(self):
        """Una consulta fallida, un GET y otro visitante no recuperan el análisis anterior."""
        self.client.force_login(self.usuario)
        self.client.post(reverse("energia:consumos"), {"archivo": self._archivo()})
        for respuesta in [
            self.client.post(reverse("energia:consumos"), {"archivo": SimpleUploadedFile("otro.csv", b"incorrecto")}),
            self.client.get(reverse("energia:consumos")),
            Client().get(reverse("energia:consumos")),
        ]:
            self.assertNotContains(respuesta, "Resumen de tu consumo")
            self.assertIsNone(respuesta.context["resumen"])

    def test_el_formulario_exige_csrf(self):
        """El archivo solo se procesa con una sesión y un token CSRF válido."""
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)
        ruta = reverse("energia:consumos")
        cliente.get(ruta)
        self.assertEqual(cliente.post(ruta, {"archivo": self._archivo()}).status_code, 403)
        respuesta = cliente.post(ruta, {
            "archivo": self._archivo(), "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
        })
        self.assertContains(respuesta, "Resumen de tu consumo")

    def test_rechaza_metodos_distintos_de_get_y_post(self):
        """La ruta no publica operaciones de modificación o borrado."""
        self.assertEqual(self.client.put(reverse("energia:consumos")).status_code, 405)

    def test_detalle_horario_distingue_las_horas_repetidas_de_otono(self):
        """La tabla conserva las dos horas locales iguales con sus desplazamientos distintos."""
        self.client.force_login(self.usuario)
        archivo = SimpleUploadedFile("otono.csv", CABECERA +
            b"2026-10-25T02:00:00+02:00,0.40\n2026-10-25T02:00:00+01:00,0.80\n")
        respuesta = self.client.post(reverse("energia:consumos"), {"archivo": archivo})
        self.assertContains(respuesta, "25/10/2026 02:00 +0200")
        self.assertContains(respuesta, "25/10/2026 02:00 +0100")
        self.assertContains(respuesta, "Ver detalle horario (2 intervalos)")
        resumen = respuesta.context["resumen"]
        self.assertEqual(len(resumen["consumos_horarios"]), 2)
        self.assertEqual(resumen["consumos_diarios"][0]["consumo_kwh"], Decimal("1.20"))
        self.assertEqual(resumen["consumos_diarios"][0]["numero_intervalos"], 2)
