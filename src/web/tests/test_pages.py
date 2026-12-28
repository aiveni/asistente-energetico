"""Comprueba la portada, el menú y las páginas informativas sin usar la red."""

from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx

from django.test import SimpleTestCase
from django.urls import reverse


class AnalizadorPagina(HTMLParser):
    """Recoge enlaces y controles, distinguiendo el menú y el contenido."""

    def __init__(self, contenido):
        """Analiza el HTML conservando los atributos relevantes de cada enlace."""
        super().__init__()
        self.enlaces = []
        self.formularios = []
        self.controles = []
        self.identificadores_contenido = set()
        self.texto_contenido = []
        self._en_navegacion = False
        self._en_contenido = False
        self._enlace = None
        self.feed(contenido)

    def handle_starttag(self, etiqueta, atributos):
        """Registra los enlaces y formularios y su posición en la página."""
        atributos = dict(atributos)
        if etiqueta == "nav" and atributos.get("aria-label") == "Principal":
            self._en_navegacion = True
        if etiqueta == "main":
            self._en_contenido = True
        if self._en_contenido and atributos.get("id"):
            self.identificadores_contenido.add(atributos["id"])
        if etiqueta == "a":
            self._enlace = {
                "atributos": atributos,
                "navegacion": self._en_navegacion,
                "contenido": self._en_contenido,
                "texto": "",
            }
            self.enlaces.append(self._enlace)
        if etiqueta == "form":
            self.formularios.append(atributos)
        if etiqueta in {"input", "textarea"}:
            self.controles.append((etiqueta, atributos))

    def handle_endtag(self, etiqueta):
        """Termina el contexto del menú, del contenido o del enlace actual."""
        if etiqueta == "nav":
            self._en_navegacion = False
        if etiqueta == "main":
            self._en_contenido = False
        if etiqueta == "a":
            self._enlace = None

    def handle_data(self, texto):
        """Conserva el texto visible de los enlaces y del contenido principal."""
        if self._enlace is not None:
            self._enlace["texto"] += texto
        if self._en_contenido:
            self.texto_contenido.append(texto)


class TestPaginas(SimpleTestCase):
    """Verifica las rutas, la navegación y los límites de las páginas del sitio."""

    @patch("energia.views.obtener_precios_con_cache")
    def test_portada_presenta_el_sitio_sin_formulario_ni_consulta(self, consulta):
        """La portada enlaza las herramientas sin presentar un formulario propio."""
        respuesta = self.client.get(reverse("web:portada"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "web/home.html")
        self.assertTemplateUsed(respuesta, "base.html")
        pagina = AnalizadorPagina(respuesta.content.decode())
        self.assertEqual(pagina.formularios, [])
        for nombre in ["energia:planificador", "energia:consumos", "asistente:chat"]:
            with self.subTest(nombre=nombre):
                self.assertTrue(any(
                    enlace["contenido"]
                    and enlace["atributos"].get("href") == reverse(nombre)
                    for enlace in pagina.enlaces
                ))
        self.assertNotIn("#como-funciona", [
            enlace["atributos"].get("href") for enlace in pagina.enlaces
        ])
        self.assertNotContains(respuesta, "Franja recomendada")
        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_portada_no_interpreta_parametros_del_planificador(self, consulta):
        """Una URL antigua con fecha y horario muestra la portada sin consultar."""
        respuesta = self.client.get(reverse("web:portada"), {
            "fecha": "2026-11-15",
            "inicio": "18",
            "fin": "22",
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "web/home.html")
        self.assertEqual(AnalizadorPagina(respuesta.content.decode()).formularios, [])
        self.assertNotContains(respuesta, "Franja recomendada")
        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_paginas_en_desarrollo_son_informativas(self, consulta):
        """El asistente sin sesión explica qué hace y ofrece la alternativa sin cuenta."""
        paginas = [
            ("asistente:chat", "asistente/chat.html"),
        ]
        for nombre, plantilla in paginas:
            with self.subTest(nombre=nombre):
                respuesta = self.client.get(reverse(nombre))

                self.assertEqual(respuesta.status_code, 200)
                self.assertTemplateUsed(respuesta, plantilla)
                self.assertTemplateUsed(respuesta, "base.html")
                self.assertContains(respuesta, "En pruebas")
                self.assertContains(respuesta, "Entrar para usar el chat")
                pagina = AnalizadorPagina(respuesta.content.decode())
                self.assertEqual(pagina.formularios, [])
                self.assertEqual(pagina.controles, [])
                self.assertTrue(any(
                    enlace["contenido"]
                    and enlace["atributos"].get("href") == reverse("energia:planificador")
                    for enlace in pagina.enlaces
                ))

        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_paginas_en_desarrollo_no_interpretan_parametros_de_busqueda(self, consulta):
        """Los parámetros del planificador no activan cálculos en páginas futuras."""
        for nombre in ["energia:consumos", "asistente:chat"]:
            with self.subTest(nombre=nombre):
                respuesta = self.client.get(reverse(nombre), {
                    "fecha": "2026-11-15",
                    "inicio": "18",
                    "fin": "22",
                })

                self.assertEqual(respuesta.status_code, 200)
                if nombre == "asistente:chat":
                    self.assertContains(respuesta, "Entrar para usar el chat")
                else:
                    self.assertContains(respuesta, "Entrar para analizar")
                pagina = AnalizadorPagina(respuesta.content.decode())
                self.assertEqual(pagina.formularios, [])
                self.assertEqual(pagina.controles, [])

        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_menu_marca_la_pagina_actual_y_la_marca_lleva_a_portada(self, consulta):
        """El menú enlaza tres secciones y marca la abierta; el asistente va en «Preguntar».

        «Mis consumos» no está en el menú: cuelga de «Mi factura», que se marca en su página.
        """
        portada = reverse("web:portada")
        planificador = reverse("energia:planificador")
        factura = reverse("energia:factura")
        consumos = reverse("energia:consumos")
        asistente = reverse("asistente:chat")
        self.assertEqual(portada, "/")
        self.assertEqual(planificador, "/planificador/")
        self.assertEqual(consumos, "/consumos/")
        self.assertEqual(asistente, "/asistente/")
        enlaces_esperados = [
            ("Inicio", portada),
            ("Horas baratas", planificador),
            ("Mi factura", factura),
        ]

        for ruta in [portada, planificador, factura, consumos, asistente]:
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta)
                self.assertEqual(respuesta.status_code, 200)
                pagina = AnalizadorPagina(respuesta.content.decode())
                enlaces_menu = [
                    enlace for enlace in pagina.enlaces if enlace["navegacion"]
                ]
                self.assertCountEqual([
                    (enlace["texto"].strip(), enlace["atributos"].get("href"))
                    for enlace in enlaces_menu
                ], enlaces_esperados)
                enlaces_actuales = [
                    enlace for enlace in enlaces_menu
                    if "aria-current" in enlace["atributos"]
                ]
                if ruta == asistente:
                    # El asistente no está en el menú: lo abre el botón «Preguntar».
                    self.assertEqual(enlaces_actuales, [])
                else:
                    self.assertEqual(len(enlaces_actuales), 1)
                    self.assertEqual(enlaces_actuales[0]["atributos"]["aria-current"], "page")
                    esperada = factura if ruta == consumos else ruta
                    self.assertEqual(enlaces_actuales[0]["atributos"]["href"], esperada)
                preguntar = [
                    enlace for enlace in pagina.enlaces
                    if not enlace["navegacion"] and not enlace["contenido"]
                    and enlace["atributos"].get("href") == asistente
                ]
                self.assertEqual(len(preguntar), 1)
                self.assertEqual(preguntar[0]["texto"].strip(), "Preguntar")
                marcas = [
                    enlace for enlace in pagina.enlaces
                    if "brand" in enlace["atributos"].get("class", "").split()
                ]
                self.assertEqual(len(marcas), 1)
                self.assertEqual(marcas[0]["atributos"].get("href"), portada)

        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_planificador_conserva_formulario_get_y_ayudas_en_su_pagina(self, consulta):
        """El formulario apunta al planificador y sus ayudas quedan en el contenido."""
        ruta = reverse("energia:planificador")
        respuesta = self.client.get(ruta)

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "energia/planner.html")
        pagina = AnalizadorPagina(respuesta.content.decode())
        self.assertEqual(len(pagina.formularios), 1)
        self.assertEqual(pagina.formularios[0].get("method", "").lower(), "get")
        self.assertEqual(pagina.formularios[0].get("action"), ruta)
        texto_contenido = " ".join(" ".join(pagina.texto_contenido).split())
        self.assertIn("PVPC · España peninsular", texto_contenido)
        self.assertTrue(any(
            enlace["contenido"]
            and enlace["atributos"].get("href") == "#como-funciona"
            and "Cómo funciona" in enlace["texto"]
            for enlace in pagina.enlaces
        ))
        self.assertIn("como-funciona", pagina.identificadores_contenido)
        consulta.assert_not_called()


# Precio = (hora + 10) / 100: la hora 0 es la más barata y la 23 la más cara.
PRECIOS_HOY = {h: Decimal(h + 10) / 100 for h in range(24)}
LAS_DIEZ = datetime(2026, 12, 23, 10, 15, tzinfo=ZoneInfo("Europe/Madrid"))


@patch("web.views.timezone.localtime", return_value=LAS_DIEZ)
class TestPortadaHoy(SimpleTestCase):
    """La portada da la respuesta de hoy sin pedir nada, con precios simulados."""

    @patch("web.views.obtener_precios_con_cache", return_value=PRECIOS_HOY)
    def test_muestra_la_franja_la_tira_y_los_datos_de_hoy(self, consulta, _):
        """Lo más barato para 2 horas, la tira de 24 horas y ahora / más barata / más cara."""
        respuesta = self.client.get(reverse("web:portada"))

        consulta.assert_called_once_with("2026-12-23")
        self.assertContains(respuesta, "de 00:00 a 02:00")
        self.assertContains(respuesta, 'class="price-hour', count=24)
        self.assertContains(respuesta, "is-marked", count=2)
        self.assertContains(respuesta, "is-now", count=1)
        self.assertContains(respuesta, "Ahora (10:00)")
        self.assertContains(respuesta, "0,200 €/kWh")   # las 10:00
        self.assertContains(respuesta, "23:00 <small>0,330 €/kWh</small>")
        self.assertContains(respuesta, "Fuente: <a href=\"https://www.ree.es/es/datos/mercados\">Red Eléctrica</a>", html=False)

    @patch("web.views.obtener_precios_con_cache", side_effect=httpx.ConnectError("sin red"))
    def test_sin_red_ensena_la_portada_sin_cifras(self, consulta, _):
        """Si Red Eléctrica falla, la portada sigue y no inventa precios."""
        respuesta = self.client.get(reverse("web:portada"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "no podemos enseñarte los precios de hoy")
        self.assertNotContains(respuesta, "price-hour")
        self.assertNotContains(respuesta, "€/kWh")

    @patch("web.views.obtener_precios_con_cache", return_value={h: Decimal("0.1") for h in range(23)})
    def test_dia_con_cambio_de_hora_no_se_resume(self, consulta, _):
        """Un día de 23 horas no se pinta a medias."""
        respuesta = self.client.get(reverse("web:portada"))
        self.assertContains(respuesta, "no podemos enseñarte los precios de hoy")

    @patch("web.views.obtener_precios_con_cache", return_value=PRECIOS_HOY)
    def test_lleva_a_las_tres_tareas(self, consulta, _):
        """Horas baratas, factura y asistente, más el archivo de consumos aparte."""
        pagina = AnalizadorPagina(self.client.get(reverse("web:portada")).content.decode())
        destinos = {e["atributos"].get("href") for e in pagina.enlaces if e["contenido"]}
        for nombre in ["energia:planificador", "energia:factura", "asistente:chat", "energia:consumos"]:
            with self.subTest(nombre):
                self.assertIn(reverse(nombre), destinos)
