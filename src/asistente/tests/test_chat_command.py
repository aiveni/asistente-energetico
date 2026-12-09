"""Pruebas del comando de demostración sin credenciales ni consultas reales."""

import os
from io import StringIO
from unittest.mock import patch

import httpx2
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase
from openai import APIConnectionError, APIStatusError

from asistente.chat import ErrorChat


class TestComandoChat(SimpleTestCase):
    """Comprueba configuración privada, salida y errores seguros de la consola."""

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    @patch("asistente.management.commands.chat_demo.OpenAI")
    def test_sin_clave_no_crea_cliente_ni_consulta(self, cliente):
        """Explica cómo configurar la clave sin solicitar ni mostrar su valor."""
        with self.assertRaisesMessage(CommandError, "Falta OPENAI_API_KEY"):
            call_command("chat_demo", "Busca dos horas baratas.", stdout=StringIO())
        cliente.assert_not_called()

    @patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia", "OPENAI_MODEL": "modelo-prueba"})
    @patch("asistente.management.commands.chat_demo.responder_pregunta")
    @patch("asistente.management.commands.chat_demo.OpenAI")
    def test_muestra_python_y_modelo_por_separado_sin_revelar_clave(self, cliente, responder):
        """Permite revisar las cifras originales y conserva límites explícitos del cliente."""
        responder.return_value = {
            "llamada": {"resultado": {"coste_referencia_eur": "0.20"}},
            "respuesta": "La referencia es 0,20 €.",
        }
        salida = StringIO()
        call_command("chat_demo", "Pregunta de prueba", stdout=salida)
        cliente.assert_called_once_with(api_key="clave-ficticia", timeout=30.0, max_retries=0)
        responder.assert_called_once_with("Pregunta de prueba", cliente.return_value.__enter__.return_value, "modelo-prueba")
        self.assertIn('"coste_referencia_eur": "0.20"', salida.getvalue())
        self.assertIn("Respuesta del modelo:", salida.getvalue())
        self.assertNotIn("clave-ficticia", salida.getvalue())

    @patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia", "OPENAI_MODEL": "modelo-prueba"})
    @patch("asistente.management.commands.chat_demo.responder_pregunta")
    @patch("asistente.management.commands.chat_demo.OpenAI")
    def test_errores_api_y_chat_se_explican_sin_detalles_privados(self, cliente, responder):
        """La conexión fallida no vuelca cabeceras, credenciales ni respuestas internas."""
        responder.side_effect = APIConnectionError(
            message="detalle-interno-clave-ficticia", request=httpx2.Request("POST", "https://example.test"),
        )
        with self.assertRaises(CommandError) as capturado:
            call_command("chat_demo", "Pregunta", stdout=StringIO())
        self.assertNotIn("detalle-interno", str(capturado.exception))
        self.assertNotIn("clave-ficticia", str(capturado.exception))
        responder.side_effect = ErrorChat("El modelo no ha terminado la respuesta.")
        with self.assertRaisesMessage(CommandError, "no ha terminado"):
            call_command("chat_demo", "Pregunta", stdout=StringIO())

    @patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia", "OPENAI_MODEL": "gpt-4o-mini"})
    @patch("asistente.management.commands.chat_demo.responder_pregunta")
    @patch("asistente.management.commands.chat_demo.OpenAI")
    def test_errores_http_distinguen_parametros_clave_modelo_y_cuota(self, cliente, responder):
        """El diagnóstico es útil sin mostrar el mensaje privado que devuelve la API."""
        casos = [
            (400, "unsupported_parameter", "reasoning", "Parámetro: reasoning"),
            (401, "invalid_api_key", "clave-ficticia", "rechazado la clave"),
            (403, None, None, "no tiene permiso"),
            (404, "model_not_found", "model", "OPENAI_MODEL"),
            (429, "insufficient_quota", None, "saldo de la API"),
            (429, "rate_limit_exceeded", None, "límite de uso"),
            (500, None, None, "error del servicio"),
        ]
        for estado, codigo, parametro, esperado in casos:
            with self.subTest(estado=estado, codigo=codigo):
                responder.side_effect = APIStatusError(
                    "detalle-interno-clave-ficticia",
                    response=httpx2.Response(estado, request=httpx2.Request("POST", "https://example.test")),
                    body={"code": codigo, "param": parametro},
                )
                with self.assertRaises(CommandError) as capturado:
                    call_command("chat_demo", "Pregunta", stdout=StringIO())
                mensaje = str(capturado.exception)
                self.assertIn(f"HTTP {estado}", mensaje)
                self.assertIn(esperado, mensaje)
                self.assertNotIn("detalle-interno", mensaje)
                self.assertNotIn("clave-ficticia", mensaje)

    @patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia", "OPENAI_MODEL": ""})
    @patch("asistente.management.commands.chat_demo.OpenAI")
    def test_modelo_vacio_no_consulta(self, cliente):
        """Una variable configurada sin modelo se detecta antes de usar la API."""
        with self.assertRaisesMessage(CommandError, "OPENAI_MODEL no puede estar vacío"):
            call_command("chat_demo", "Pregunta", stdout=StringIO())
        cliente.assert_not_called()
