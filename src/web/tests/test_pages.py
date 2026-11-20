"""Comprueba la portada, el menú y el acceso al planificador sin usar la red."""

from html.parser import HTMLParser
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse


class AnalizadorPagina(HTMLParser):
    """Recoge enlaces y formularios, distinguiendo el menú y el contenido."""

    def __init__(self, contenido):
        """Analiza el HTML conservando los atributos relevantes de cada enlace."""
        super().__init__()
        self.enlaces = []
        self.formularios = []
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
    """Verifica que portada y planificador tengan rutas y navegación propias."""

    @patch("energia.views.obtener_precios_con_cache")
    def test_portada_presenta_el_sitio_sin_formulario_ni_consulta(self, consulta):
        """La portada presenta un acceso al planificador sin ejecutar búsquedas."""
        respuesta = self.client.get(reverse("web:portada"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "web/home.html")
        self.assertTemplateUsed(respuesta, "base.html")
        pagina = AnalizadorPagina(respuesta.content.decode())
        self.assertEqual(pagina.formularios, [])
        self.assertTrue(any(
            enlace["contenido"]
            and enlace["atributos"].get("href") == reverse("energia:planificador")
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
    def test_menu_marca_la_pagina_actual_y_la_marca_lleva_a_portada(self, consulta):
        """El menú enlaza ambas páginas y solo identifica como actual la abierta."""
        portada = reverse("web:portada")
        planificador = reverse("energia:planificador")
        self.assertEqual(portada, "/")
        self.assertEqual(planificador, "/planificador/")

        for ruta in [portada, planificador]:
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
                ], [("Inicio", portada), ("Planificador", planificador)])
                enlaces_actuales = [
                    enlace for enlace in enlaces_menu
                    if "aria-current" in enlace["atributos"]
                ]
                self.assertEqual(len(enlaces_actuales), 1)
                self.assertEqual(enlaces_actuales[0]["atributos"]["aria-current"], "page")
                self.assertEqual(enlaces_actuales[0]["atributos"]["href"], ruta)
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
