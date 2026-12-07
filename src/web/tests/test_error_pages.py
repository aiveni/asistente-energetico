"""Comprueba los errores públicos sin mostrar detalles internos de la aplicación."""

from copy import deepcopy

from django.conf import settings
from django.test import Client, SimpleTestCase, override_settings
from django.urls import path, reverse

from config.urls import urlpatterns as rutas_proyecto

from .test_pages import AnalizadorPagina


MENSAJE_EXCEPCION = "MARCADOR_DE_EXCEPCION_INTERNA_NO_VISIBLE"


def provocar_error(request):
    """Genera una excepción únicamente en la configuración de rutas de pruebas."""
    raise RuntimeError(MENSAJE_EXCEPCION)


def procesador_contexto_roto(request):
    """Simula un fallo al preparar el contexto de una página habitual."""
    raise RuntimeError(MENSAJE_EXCEPCION)


urlpatterns = [
    *rutas_proyecto,
    path("__pruebas__/error-interno/", provocar_error),
]


@override_settings(DEBUG=False, ROOT_URLCONF="config.urls")
class TestPaginasError(SimpleTestCase):
    """Verifica las páginas 404 y 500 con la configuración de producción."""

    def _comprobar_error_500(self, respuesta):
        """Exige una respuesta autónoma que permita volver sin revelar la excepción."""
        self.assertEqual(respuesta.status_code, 500)
        self.assertTemplateUsed(respuesta, "500.html")
        self.assertTemplateNotUsed(respuesta, "base.html")
        self.assertContains(
            respuesta, "No hemos podido completar la petición.", status_code=500,
        )
        self.assertNotContains(respuesta, MENSAJE_EXCEPCION, status_code=500)
        pagina = AnalizadorPagina(respuesta.content.decode())
        self.assertIn("/", [
            enlace["atributos"].get("href") for enlace in pagina.enlaces
        ])

    def test_url_inexistente_muestra_404_y_enlaces_para_continuar(self):
        """Una URL ajena a las rutas reales utiliza la página 404 y la base común."""
        with self.assertLogs("django.request", level="WARNING"):
            respuesta = self.client.get("/pagina-inexistente-para-probar-el-404/")

        self.assertEqual(respuesta.status_code, 404)
        self.assertTemplateUsed(respuesta, "404.html")
        self.assertTemplateUsed(respuesta, "base.html")
        pagina = AnalizadorPagina(respuesta.content.decode())
        texto_contenido = " ".join(" ".join(pagina.texto_contenido).split())
        self.assertIn("No encontramos esta página.", texto_contenido)
        enlaces_contenido = [
            enlace["atributos"].get("href")
            for enlace in pagina.enlaces if enlace["contenido"]
        ]
        self.assertIn(reverse("web:portada"), enlaces_contenido)
        self.assertIn(reverse("energia:planificador"), enlaces_contenido)

    @override_settings(ROOT_URLCONF=__name__)
    def test_excepcion_interna_muestra_500_sin_detalles_del_error(self):
        """La ruta exclusiva de pruebas provoca un 500 sin exponer su mensaje interno."""
        cliente = Client(raise_request_exception=False)
        with self.assertLogs("django.request", level="ERROR"):
            respuesta = cliente.get("/__pruebas__/error-interno/")

        self._comprobar_error_500(respuesta)

    def test_error_500_funciona_si_falla_un_procesador_de_contexto(self):
        """La página 500 sigue disponible cuando no se puede preparar RequestContext."""
        plantillas = deepcopy(settings.TEMPLATES)
        plantillas[0]["OPTIONS"]["context_processors"] = [
            f"{__name__}.procesador_contexto_roto",
        ]
        cliente = Client(raise_request_exception=False)

        with self.settings(TEMPLATES=plantillas):
            with self.assertLogs("django.request", level="ERROR"):
                respuesta = cliente.get(reverse("web:portada"))

        self._comprobar_error_500(respuesta)
