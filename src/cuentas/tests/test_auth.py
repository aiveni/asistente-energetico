"""Comprueba acceso, salida y navegación con usuarios ficticios de la base de pruebas."""

from unittest.mock import patch

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import AbstractUser
from django.test import Client, TestCase
from django.urls import reverse

from web.tests.test_pages import AnalizadorPagina


class AnalizadorAutenticacion(AnalizadorPagina):
    """Detecta formularios que se hayan introducido en la navegación principal."""

    def __init__(self, contenido):
        """Prepara el registro de formularios antes de analizar la página."""
        self.formularios_en_navegacion = []
        super().__init__(contenido)

    def handle_starttag(self, etiqueta, atributos):
        """Conserva el análisis compartido y registra formularios dentro del menú."""
        super().handle_starttag(etiqueta, atributos)
        if etiqueta == "form" and self._en_navegacion:
            self.formularios_en_navegacion.append(dict(atributos))


class TestAutenticacion(TestCase):
    """Verifica las sesiones sin crear usuarios ni datos fuera de las pruebas."""

    CLAVE_FICTICIA = "ClaveFicticia-SoloPruebas-2026!"
    MENU = (
        ("Inicio", "web:portada"),
        ("Horas baratas", "energia:planificador"),
        ("Mi factura", "energia:factura"),
    )
    # El asistente es público, pero se abre con «Preguntar», fuera del menú.
    PAGINAS_PUBLICAS = (*MENU, ("Asistente", "asistente:chat"))

    @classmethod
    def setUpTestData(cls):
        """Crea un usuario ficticio únicamente en la base de datos de pruebas."""
        cls.usuario = get_user_model().objects.create_user(
            username="usuario_de_prueba",
            password=cls.CLAVE_FICTICIA,
        )

    def _credenciales(self, **campos):
        """Prepara los campos del acceso y permite variar los datos de cada caso."""
        return {
            "username": self.usuario.get_username(),
            "password": self.CLAVE_FICTICIA,
            **campos,
        }

    def _token_csrf(self, respuesta, esperados=1):
        """Obtiene el token oculto del formulario realmente presentado al usuario."""
        pagina = AnalizadorPagina(respuesta.content.decode())
        tokens = [
            atributos.get("value", "")
            for etiqueta, atributos in pagina.controles
            if etiqueta == "input" and atributos.get("name") == "csrfmiddlewaretoken"
        ]
        self.assertEqual(len(tokens), esperados)
        self.assertTrue(tokens[0])
        return tokens[0]

    def _comprobar_menu_publico(self, pagina, ruta):
        """Exige las tres secciones y, si la página está en el menú, que sea la única actual."""
        enlaces = [enlace for enlace in pagina.enlaces if enlace["navegacion"]]
        self.assertCountEqual([
            (enlace["texto"].strip(), enlace["atributos"].get("href"))
            for enlace in enlaces
        ], [(texto, reverse(nombre)) for texto, nombre in self.MENU])
        actuales = [enlace for enlace in enlaces if "aria-current" in enlace["atributos"]]
        if ruta not in [reverse(nombre) for _, nombre in self.MENU]:
            self.assertEqual(actuales, [])
            return
        self.assertEqual(len(actuales), 1)
        self.assertEqual(actuales[0]["atributos"]["aria-current"], "page")
        self.assertEqual(actuales[0]["atributos"]["href"], ruta)

    def test_modelo_propio_y_registro_en_administracion(self):
        """Django utiliza Usuario y permite administrarlo mediante UserAdmin."""
        modelo = get_user_model()

        self.assertEqual(settings.AUTH_USER_MODEL, "cuentas.Usuario")
        self.assertEqual(modelo._meta.label, "cuentas.Usuario")
        self.assertTrue(issubclass(modelo, AbstractUser))
        self.assertTrue(admin.site.is_registered(modelo))
        self.assertIsInstance(admin.site._registry[modelo], UserAdmin)
        self.assertNotEqual(self.usuario.password, self.CLAVE_FICTICIA)

    def test_login_presenta_formulario_post_con_csrf_y_clave_oculta(self):
        """La página de acceso usa la base común y no rellena ni revela la contraseña."""
        ruta = reverse("login")
        respuesta = self.client.get(ruta)

        self.assertEqual(ruta, "/cuentas/login/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "registration/login.html")
        self.assertTemplateUsed(respuesta, "base.html")
        pagina = AnalizadorPagina(respuesta.content.decode())
        self.assertEqual(len(pagina.formularios), 1)
        self.assertEqual(pagina.formularios[0].get("method", "").lower(), "post")
        self.assertEqual(pagina.formularios[0].get("action"), ruta)
        claves = [
            atributos for etiqueta, atributos in pagina.controles
            if etiqueta == "input" and atributos.get("name") == "password"
        ]
        self.assertEqual(len(claves), 1)
        self.assertEqual(claves[0].get("type"), "password")
        self.assertFalse(claves[0].get("value"))
        self._token_csrf(respuesta)
        self.assertNotContains(respuesta, self.CLAVE_FICTICIA)

    def test_login_valido_inicia_sesion_y_redirige_a_portada(self):
        """Las credenciales correctas abren una sesión y regresan a la portada."""
        respuesta = self.client.post(reverse("login"), self._credenciales())

        self.assertRedirects(
            respuesta, reverse("web:portada"), fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session["_auth_user_id"], str(self.usuario.pk))

    def test_login_invalido_muestra_error_sin_sesion_ni_clave_en_html(self):
        """Una contraseña incorrecta conserva el formulario y no autentica al usuario."""
        clave_incorrecta = "ClaveIncorrecta-SoloPruebas!"
        respuesta = self.client.post(
            reverse("login"), self._credenciales(password=clave_incorrecta),
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "registration/login.html")
        self.assertTrue(respuesta.context["form"].non_field_errors())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertNotContains(respuesta, clave_incorrecta)

    def test_login_conserva_next_interno_y_lo_utiliza_tras_autenticar(self):
        """El destino interno se conserva en un campo oculto y se respeta al entrar."""
        destino = reverse("energia:planificador")
        respuesta = self.client.get(reverse("login"), {"next": destino})
        pagina = AnalizadorPagina(respuesta.content.decode())
        siguientes = [
            atributos for etiqueta, atributos in pagina.controles
            if etiqueta == "input" and atributos.get("name") == "next"
        ]
        self.assertEqual(len(siguientes), 1)
        self.assertEqual(siguientes[0].get("type"), "hidden")
        self.assertEqual(siguientes[0].get("value"), destino)

        respuesta = self.client.post(
            reverse("login"), self._credenciales(next=destino),
        )

        self.assertRedirects(respuesta, destino, fetch_redirect_response=False)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.usuario.pk))

    def test_login_descarta_next_externo_y_utiliza_portada(self):
        """Los destinos de otro dominio no desvían al usuario fuera del sitio."""
        for destino in ["https://example.invalid/externo/", "//example.invalid/externo/"]:
            with self.subTest(destino=destino):
                cliente = Client()
                respuesta = cliente.post(
                    reverse("login"), self._credenciales(next=destino),
                )

                self.assertRedirects(
                    respuesta, reverse("web:portada"), fetch_redirect_response=False,
                )
                self.assertEqual(cliente.session["_auth_user_id"], str(self.usuario.pk))

    def test_logout_por_get_no_cierra_la_sesion(self):
        """Abrir la dirección de salida mediante GET devuelve 405 y mantiene la sesión."""
        self.client.force_login(self.usuario)
        with self.assertLogs("django.request", level="WARNING"):
            respuesta = self.client.get(reverse("logout"))

        self.assertEqual(respuesta.status_code, 405)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.usuario.pk))

    def test_logout_por_post_cierra_sesion_y_redirige_a_portada(self):
        """La salida mediante POST borra la autenticación y regresa a la portada."""
        self.client.force_login(self.usuario)
        self.assertEqual(reverse("logout"), "/cuentas/logout/")

        respuesta = self.client.post(reverse("logout"))

        self.assertRedirects(
            respuesta, reverse("web:portada"), fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_exige_csrf_y_acepta_el_token_del_formulario(self):
        """El acceso real rechaza un POST sin token y acepta el token presentado en HTML."""
        cliente = Client(enforce_csrf_checks=True)
        formulario = cliente.get(reverse("login"))
        token = self._token_csrf(formulario)
        self.assertIn(settings.CSRF_COOKIE_NAME, cliente.cookies)
        with self.assertLogs("django.security.csrf", level="WARNING"):
            rechazada = cliente.post(reverse("login"), self._credenciales())

        self.assertEqual(rechazada.status_code, 403)
        self.assertNotIn("_auth_user_id", cliente.session)
        aceptada = cliente.post(
            reverse("login"), self._credenciales(csrfmiddlewaretoken=token),
        )

        self.assertRedirects(
            aceptada, reverse("web:portada"), fetch_redirect_response=False,
        )
        self.assertEqual(cliente.session["_auth_user_id"], str(self.usuario.pk))

    def test_logout_exige_csrf_y_acepta_el_token_del_formulario(self):
        """Una salida sin token conserva la sesión y el formulario válido permite cerrarla."""
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)
        token = self._token_csrf(cliente.get(reverse("web:portada")))
        with self.assertLogs("django.security.csrf", level="WARNING"):
            rechazada = cliente.post(reverse("logout"))

        self.assertEqual(rechazada.status_code, 403)
        self.assertEqual(cliente.session["_auth_user_id"], str(self.usuario.pk))
        aceptada = cliente.post(reverse("logout"), {"csrfmiddlewaretoken": token})

        self.assertRedirects(
            aceptada, reverse("web:portada"), fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", cliente.session)

    @patch("energia.views.obtener_precios_con_cache")
    def test_paginas_publicas_muestran_acceso_fuera_del_menu(self, consulta):
        """Las cuatro páginas siguen abiertas y ofrecen acceso sin alterar el menú principal."""
        for _, nombre in self.PAGINAS_PUBLICAS:
            with self.subTest(nombre=nombre):
                ruta = reverse(nombre)
                respuesta = self.client.get(ruta)

                self.assertEqual(respuesta.status_code, 200)
                self.assertFalse(respuesta.wsgi_request.user.is_authenticated)
                pagina = AnalizadorPagina(respuesta.content.decode())
                self._comprobar_menu_publico(pagina, ruta)
                accesos = [
                    enlace for enlace in pagina.enlaces
                    if enlace["atributos"].get("href") == reverse("login")
                ]
                self.assertEqual(len(accesos), 1)
                self.assertFalse(accesos[0]["navegacion"])

        consulta.assert_not_called()

    @patch("energia.views.obtener_precios_con_cache")
    def test_paginas_autenticadas_muestran_salida_post_y_menu_sin_cambios(self, consulta):
        """La cabecera autenticada ofrece salida con CSRF fuera de las cuatro secciones."""
        self.client.force_login(self.usuario)
        for _, nombre in self.PAGINAS_PUBLICAS:
            with self.subTest(nombre=nombre):
                ruta = reverse(nombre)
                respuesta = self.client.get(ruta)

                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.wsgi_request.user.is_authenticated)
                pagina = AnalizadorAutenticacion(respuesta.content.decode())
                self._comprobar_menu_publico(pagina, ruta)
                self.assertEqual(pagina.formularios_en_navegacion, [])
                salidas = [
                    formulario for formulario in pagina.formularios
                    if formulario.get("action") == reverse("logout")
                ]
                self.assertEqual(len(salidas), 1)
                self.assertEqual(salidas[0].get("method", "").lower(), "post")
                con_formulario = {"energia:consumos", "energia:factura", "asistente:chat"}
                self._token_csrf(respuesta, esperados=2 if nombre in con_formulario else 1)
                destinos = [enlace["atributos"].get("href") for enlace in pagina.enlaces]
                self.assertNotIn(reverse("login"), destinos)
                self.assertNotIn(reverse("logout"), destinos)

        consulta.assert_not_called()
