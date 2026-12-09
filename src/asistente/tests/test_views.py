"""Pruebas de la vista del chat con sesión, memoria y errores, sin consultar al modelo."""

import os
from unittest.mock import patch

import httpx2
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openai import APIConnectionError, APIStatusError

from asistente.chat import ErrorChat
from asistente.views import CLAVE_HISTORIAL, CLAVE_PREGUNTAS, MAXIMO_PREGUNTAS

PREGUNTA = "Dos horas baratas el 15 de noviembre de 2026 entre las 18 y las 22."
RESPUESTA = {"respuesta": "La franja más barata es de 19:00 a 21:00.", "llamada": None}


class TestVistaChat(TestCase):
    """Comprueba acceso, memoria en sesión, límites y errores del chat web."""

    @classmethod
    def setUpTestData(cls):
        """Crea un usuario ficticio solo en la base de datos de pruebas."""
        cls.usuario = get_user_model().objects.create_user(
            username="usuario_chat", password="ClaveFicticia-SoloPruebas-2026!",
        )

    def setUp(self):
        """Prepara la ruta del chat; cada prueba decide si inicia sesión."""
        self.url = reverse("asistente:chat")

    def _con_sesion(self, **valores):
        """Inicia sesión y guarda en ella los valores indicados."""
        self.client.force_login(self.usuario)
        if valores:
            sesion = self.client.session
            sesion.update(valores)
            sesion.save()

    @patch("asistente.views._consultar_modelo")
    def test_sin_sesion_es_informativa_y_no_consulta(self, consultar):
        """Sin sesión se ve la página informativa y un POST lleva al acceso."""
        respuesta = self.client.get(self.url)
        self.assertTemplateUsed(respuesta, "asistente/chat.html")
        self.assertContains(respuesta, f"{reverse('login')}?next={self.url}")

        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertRedirects(respuesta, f"{reverse('login')}?next={self.url}", fetch_redirect_response=False)
        consultar.assert_not_called()

    @patch("asistente.views._consultar_modelo")
    def test_con_sesion_muestra_el_formulario_sin_consultar(self, consultar):
        """Abrir el chat no gasta: solo muestra el formulario vacío."""
        self._con_sesion()
        respuesta = self.client.get(self.url)
        self.assertTemplateUsed(respuesta, "asistente/conversation.html")
        self.assertContains(respuesta, 'name="pregunta"')
        self.assertContains(respuesta, f"Te quedan {MAXIMO_PREGUNTAS} preguntas")
        consultar.assert_not_called()

    @patch("asistente.views._consultar_modelo", return_value=RESPUESTA)
    def test_guarda_el_turno_redirige_y_envia_la_memoria_despues(self, consultar):
        """Tras responder se guarda el turno y la siguiente pregunta lo recibe."""
        self._con_sesion()
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertRedirects(respuesta, self.url, fetch_redirect_response=False)
        consultar.assert_called_once_with(PREGUNTA, [])
        turno = [
            {"role": "user", "content": PREGUNTA},
            {"role": "assistant", "content": RESPUESTA["respuesta"]},
        ]
        self.assertEqual(self.client.session[CLAVE_HISTORIAL], turno)
        self.assertEqual(self.client.session[CLAVE_PREGUNTAS], 1)

        pagina = self.client.get(self.url)
        self.assertContains(pagina, "19:00 a 21:00")
        self.assertContains(pagina, "Nueva conversación")

        self.client.post(self.url, {"pregunta": "¿Y el 16?"})
        self.assertEqual(consultar.call_args.args, ("¿Y el 16?", turno))

    @patch("asistente.views._consultar_modelo")
    def test_los_errores_se_explican_sin_tocar_la_memoria(self, consultar):
        """Un fallo muestra un mensaje, conserva la pregunta y no guarda medio turno."""
        previo = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
        self._con_sesion(**{CLAVE_HISTORIAL: previo, CLAVE_PREGUNTAS: 1})
        peticion = httpx2.Request("POST", "https://example.test")
        casos = [
            (ErrorChat("El modelo no ha terminado la respuesta."), "no ha terminado"),
            (APIConnectionError(message="detalle-interno", request=peticion), "conexión con OpenAI"),
            (APIStatusError("detalle-interno", response=httpx2.Response(401, request=peticion),
                            body={"code": "invalid_api_key"}), "HTTP 401"),
        ]
        for fallo, esperado in casos:
            with self.subTest(esperado=esperado):
                consultar.side_effect = fallo
                respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, esperado)
                self.assertNotContains(respuesta, "detalle-interno")
                self.assertContains(respuesta, PREGUNTA)
                self.assertEqual(self.client.session[CLAVE_HISTORIAL], previo)
                self.assertEqual(self.client.session[CLAVE_PREGUNTAS], 1)

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    @patch("asistente.views.OpenAI")
    def test_sin_clave_no_crea_cliente(self, cliente):
        """Sin configuración privada se avisa y no se intenta ninguna conexión."""
        self._con_sesion()
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertContains(respuesta, "no está configurado")
        cliente.assert_not_called()

    @patch("asistente.views._consultar_modelo")
    def test_limite_de_preguntas_y_preguntas_vacias_no_consultan(self, consultar):
        """Ni una pregunta vacía ni una conversación agotada generan gasto."""
        self._con_sesion()
        respuesta = self.client.post(self.url, {"pregunta": "   "})
        self.assertContains(respuesta, "Escribe una pregunta")

        self._con_sesion(**{CLAVE_PREGUNTAS: MAXIMO_PREGUNTAS})
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertContains(respuesta, "máximo de preguntas")
        consultar.assert_not_called()

    def test_nueva_conversacion_borra_la_memoria(self):
        """El botón de nueva conversación vacía la memoria y el contador."""
        self._con_sesion(**{
            CLAVE_HISTORIAL: [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}],
            CLAVE_PREGUNTAS: 3,
        })
        respuesta = self.client.post(self.url, {"reiniciar": "1"})
        self.assertRedirects(respuesta, self.url, fetch_redirect_response=False)
        self.assertNotIn(CLAVE_HISTORIAL, self.client.session)
        self.assertNotIn(CLAVE_PREGUNTAS, self.client.session)
