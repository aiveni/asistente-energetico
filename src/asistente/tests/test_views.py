"""Pruebas de la vista del chat con sesión, memoria y errores, sin consultar al modelo."""

import json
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
        self.assertContains(pagina, "Empezar una conversación nueva")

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


@patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia", "OPENAI_MODEL": "modelo-prueba"})
@patch("asistente.views.OpenAI")
class TestVistaChatEnStream(TestCase):
    """Comprueba la ruta que envía la respuesta en partes, sin consultar al modelo."""

    @classmethod
    def setUpTestData(cls):
        """Crea un usuario ficticio solo en la base de datos de pruebas."""
        cls.usuario = get_user_model().objects.create_user(
            username="usuario_stream", password="ClaveFicticia-SoloPruebas-2026!",
        )

    def setUp(self):
        """Prepara la ruta en partes; cada prueba decide si inicia sesión."""
        self.url = reverse("asistente:chat_stream")

    def _lineas(self, respuesta):
        """Lee todas las partes enviadas y las convierte de JSON a diccionarios."""
        contenido = b"".join(respuesta.streaming_content).decode()
        return [json.loads(linea) for linea in contenido.splitlines() if linea]

    @patch("asistente.views.responder_pregunta_en_stream")
    def test_sin_sesion_no_consulta(self, stream, cliente):
        """Sin sesión se responde 401 y no se crea ningún cliente."""
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertEqual(respuesta.status_code, 401)
        stream.assert_not_called()
        cliente.assert_not_called()

    @patch("asistente.views.responder_pregunta_en_stream")
    def test_envia_los_trozos_y_guarda_el_turno_al_final(self, stream, cliente):
        """El texto sale línea a línea y el turno se guarda solo tras la última parte."""
        stream.return_value = iter(["De 19:00 ", "a 21:00.", {"respuesta": "De 19:00 a 21:00.", "llamada": None}])
        self.client.force_login(self.usuario)

        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertEqual(respuesta["Content-Type"], "application/x-ndjson; charset=utf-8")
        self.assertEqual(self._lineas(respuesta), [
            {"tipo": "texto", "texto": "De 19:00 "},
            {"tipo": "texto", "texto": "a 21:00."},
            {"tipo": "fin"},
        ])
        self.assertEqual(self.client.session[CLAVE_HISTORIAL], [
            {"role": "user", "content": PREGUNTA},
            {"role": "assistant", "content": "De 19:00 a 21:00."},
        ])
        self.assertEqual(self.client.session[CLAVE_PREGUNTAS], 1)

    @patch("asistente.views.responder_pregunta_en_stream")
    def test_un_fallo_a_mitad_se_explica_y_no_guarda(self, stream, cliente):
        """Si el stream falla, se envía una línea de error y la memoria no cambia."""
        def trozos_y_fallo(*argumentos):
            yield "De 19"
            raise ErrorChat("El modelo no ha terminado la respuesta.")

        stream.side_effect = trozos_y_fallo
        self.client.force_login(self.usuario)
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        lineas = self._lineas(respuesta)
        self.assertEqual(lineas[-1], {"tipo": "error", "mensaje": "El modelo no ha terminado la respuesta."})
        self.assertNotIn(CLAVE_HISTORIAL, self.client.session)

    @patch("asistente.views.responder_pregunta_en_stream")
    def test_errores_previos_no_abren_el_stream(self, stream, cliente):
        """Pregunta vacía, límite alcanzado o falta de clave responden 400 sin consultar."""
        self.client.force_login(self.usuario)
        respuesta = self.client.post(self.url, {"pregunta": "  "})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("Escribe una pregunta", respuesta.json()["mensaje"])

        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertIn("no está configurado", respuesta.json()["mensaje"])

        sesion = self.client.session
        sesion[CLAVE_PREGUNTAS] = MAXIMO_PREGUNTAS
        sesion.save()
        respuesta = self.client.post(self.url, {"pregunta": PREGUNTA})
        self.assertIn("máximo de preguntas", respuesta.json()["mensaje"])
        stream.assert_not_called()
        cliente.assert_not_called()

    def test_la_pagina_enlaza_el_stream_y_el_script(self, cliente):
        """La conversación indica la ruta en partes y carga el JavaScript."""
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse("asistente:chat"))
        self.assertContains(respuesta, f'data-stream="{self.url}"')
        self.assertContains(respuesta, "data-chat-page")
        self.assertContains(respuesta, "asistente/chat")


class TestPanelChat(TestCase):
    """Comprueba el trozo de HTML que se carga en el panel lateral del chat."""

    @classmethod
    def setUpTestData(cls):
        """Crea un usuario ficticio solo en la base de datos de pruebas."""
        cls.usuario = get_user_model().objects.create_user(
            username="usuario_panel", password="ClaveFicticia-SoloPruebas-2026!",
        )

    def setUp(self):
        """Prepara la ruta del panel."""
        self.url = reverse("asistente:panel")

    def test_sin_sesion_invita_a_entrar_y_vuelve_a_la_pagina(self):
        """Sin sesión no hay formulario: solo el acceso, que vuelve a la página de origen."""
        respuesta = self.client.get(self.url, {"desde": "/planificador/"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateNotUsed(respuesta, "base.html")
        self.assertContains(respuesta, f'{reverse("login")}?next=/planificador/')
        self.assertNotContains(respuesta, "<form")
        self.assertNotContains(respuesta, "<textarea")

    def test_con_sesion_muestra_la_conversacion_y_el_formulario(self):
        """Con sesión pinta la memoria guardada y el formulario que usa el stream."""
        self.client.force_login(self.usuario)
        sesion = self.client.session
        sesion[CLAVE_HISTORIAL] = [
            {"role": "user", "content": PREGUNTA},
            {"role": "assistant", "content": RESPUESTA["respuesta"]},
        ]
        sesion[CLAVE_PREGUNTAS] = 1
        sesion.save()

        respuesta = self.client.get(self.url)
        self.assertTemplateNotUsed(respuesta, "base.html")
        self.assertContains(respuesta, RESPUESTA["respuesta"])
        self.assertContains(respuesta, f'data-stream="{reverse("asistente:chat_stream")}"')
        self.assertContains(respuesta, f"Te quedan {MAXIMO_PREGUNTAS - 1} preguntas")
        self.assertContains(respuesta, "Empezar una conversación nueva")
        self.assertNotContains(respuesta, "data-chat-page")
        self.assertIn("no-store", respuesta["Cache-Control"])  # Es privada: no se guarda en caché.

    def test_sin_mensajes_propone_preguntas_de_ejemplo(self):
        """Una conversación vacía ofrece ejemplos para empezar con un clic."""
        self.client.force_login(self.usuario)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'class="chat-suggestion"', count=3)

    def test_solo_admite_get(self):
        """El panel solo se lee; las preguntas van por /asistente/ o el stream."""
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_las_paginas_traen_el_panel_salvo_la_del_asistente(self):
        """Todas las páginas incluyen el panel y Alpine, menos /asistente/, que ya es el chat."""
        for nombre in ["web:portada", "energia:planificador", "energia:consumos"]:
            with self.subTest(nombre=nombre):
                respuesta = self.client.get(reverse(nombre))
                self.assertContains(respuesta, f"panelChat('{self.url}')")
                self.assertContains(respuesta, "web/vendor/alpine-3.17.6")
        respuesta = self.client.get(reverse("asistente:chat"))
        self.assertNotContains(respuesta, "panelChat(")
