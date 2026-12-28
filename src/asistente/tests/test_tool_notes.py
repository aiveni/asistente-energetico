"""Pruebas de la herramienta buscar_en_apuntes (RAG en el chat), sin red ni saldo."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
from django.test import SimpleTestCase
from openai import APIConnectionError

from asistente import tools
from asistente.chat import INSTRUCCIONES, responder_pregunta
from asistente.rag import UMBRAL_SIMILITUD

from .test_chat import llamada_simulada, respuesta_simulada


def _fragmento(id_):
    """Un fragmento como los del archivo real."""
    return {"id": id_, "titulo": f"Título {id_}", "texto": f"Texto {id_}",
            "fuente": "CNMC", "url": "https://www.cnmc.es", "revisado": "2026-12-17"}


def _cliente(vector_pregunta):
    """Cliente falso cuya API de embeddings devuelve el vector indicado."""
    cliente = Mock()
    cliente.embeddings.create.return_value = SimpleNamespace(
        data=[SimpleNamespace(embedding=vector_pregunta)]
    )
    return cliente


# Vectores de juguete: la pregunta [1, 0] se parece mucho a «potencia»,
# algo a «mezcla» y nada a «cups».
APUNTES = [
    (_fragmento("potencia"), [1.0, 0.05]),
    (_fragmento("mezcla"), [0.5, 0.5]),
    (_fragmento("cups"), [0.0, 1.0]),
]


class TestEsquemaApuntes(SimpleTestCase):
    """La descripción que lee la IA (parte de Aitor)."""

    def test_descripcion_escrita(self):
        """La IA decide cuándo usarla leyendo la descripción: no puede quedar vacía."""
        descripcion = tools.HERRAMIENTA_APUNTES["description"]
        self.assertNotIn("TODO", descripcion)
        self.assertGreater(len(descripcion), 40)

    def test_un_parametro_pregunta_en_modo_strict(self):
        """Solo «pregunta», obligatoria y sin campos extra (lo exige strict)."""
        parametros = tools.HERRAMIENTA_APUNTES["parameters"]
        self.assertEqual(set(parametros["properties"]), {"pregunta"})
        self.assertEqual(parametros["properties"]["pregunta"]["type"], "string")
        self.assertIn("description", parametros["properties"]["pregunta"])
        self.assertEqual(parametros["required"], ["pregunta"])
        self.assertFalse(parametros["additionalProperties"])

    def test_instrucciones_mencionan_la_herramienta(self):
        """Sin decirlo en las instrucciones, la IA respondería de memoria."""
        self.assertIn("buscar_en_apuntes", INSTRUCCIONES)

    def test_instrucciones_piden_citar_la_fecha_de_revision(self):
        """El alcance pide «cita y fecha»: la IA debe decir cuándo se revisó la fuente."""
        self.assertIn("revisado", INSTRUCCIONES)


class TestBuscarEnApuntes(SimpleTestCase):
    """El umbral y el formato del resultado (parte de Aitor)."""

    def test_devuelve_los_que_llegan_al_umbral_con_su_fuente(self):
        """«potencia» y «mezcla» pasan el umbral; «cups» (0) no."""
        resultado = tools.buscar_en_apuntes(_cliente([1.0, 0.0]), {"pregunta": "¿Qué pago fijo?"}, APUNTES)

        self.assertEqual(resultado["estado"], "ok")
        self.assertEqual([f["titulo"] for f in resultado["fragmentos"]],
                         ["Título potencia", "Título mezcla"])
        for fragmento in resultado["fragmentos"]:
            self.assertEqual(set(fragmento), {"titulo", "texto", "fuente", "url", "revisado"})
            self.assertEqual(fragmento["revisado"], "2026-12-17")

    def test_sin_resultados_si_nada_llega_al_umbral(self):
        """Una pregunta que no tiene que ver (fútbol) no devuelve trozos."""
        resultado = tools.buscar_en_apuntes(_cliente([-1.0, -1.0]), {"pregunta": "¿Quién ganó la liga?"}, APUNTES)
        self.assertEqual(resultado["estado"], "sin_resultados")
        self.assertIn("mensaje", resultado)
        self.assertNotIn("fragmentos", resultado)

    def test_el_umbral_es_el_de_rag(self):
        """Justo en el umbral cuenta; justo por debajo, no."""
        cliente = _cliente([1.0, 0.0])
        with patch("asistente.tools.buscar_fragmentos_hibrida",
                   return_value=[(_fragmento("a"), UMBRAL_SIMILITUD),
                                 (_fragmento("b"), UMBRAL_SIMILITUD - 0.01)]):
            resultado = tools.buscar_en_apuntes(cliente, {"pregunta": "x"}, APUNTES)
        self.assertEqual([f["titulo"] for f in resultado["fragmentos"]], ["Título a"])

    def test_argumentos_invalidos_no_llaman_a_la_api(self):
        """La IA podría pedirla mal: se rechaza antes de pagar un embedding."""
        cliente = _cliente([1.0, 0.0])
        for argumentos in [{}, {"pregunta": ""}, {"pregunta": "   "}, {"pregunta": 5},
                           {"pregunta": "x", "otra": 1}, None, []]:
            with self.subTest(argumentos=argumentos):
                resultado = tools.buscar_en_apuntes(cliente, argumentos, APUNTES)
                self.assertEqual(resultado["codigo"], "argumentos_invalidos")
        cliente.embeddings.create.assert_not_called()


class TestFontaneria(SimpleTestCase):
    """Cómo llega la herramienta al chat (parte de Claude)."""

    def test_el_chat_ofrece_las_tres_herramientas(self):
        """La IA ve las tres y elige; todas en modo strict."""
        cliente = Mock()
        cliente.responses.create.return_value = respuesta_simulada("Hola")
        responder_pregunta("Hola", cliente, "gpt-4o-mini")
        herramientas = cliente.responses.create.call_args.kwargs["tools"]
        self.assertEqual([h["name"] for h in herramientas], ["buscar_franja_barata", "buscar_en_apuntes", "revisar_factura"])
        self.assertTrue(all(h["strict"] for h in herramientas))

    @patch("asistente.chat.ejecutar_herramienta", return_value={"estado": "sin_resultados", "mensaje": "-"})
    def test_el_chat_pasa_el_cliente_a_la_herramienta(self, ejecutar):
        """Los apuntes necesitan el cliente para el embedding de la pregunta."""
        cliente = Mock()
        cliente.responses.create.side_effect = [
            respuesta_simulada(elementos=[llamada_simulada(
                "buscar_en_apuntes", json.dumps({"pregunta": "¿Qué es el CUPS?"}))]),
            respuesta_simulada("No tengo información oficial sobre eso."),
        ]
        responder_pregunta("¿Qué es el CUPS?", cliente, "gpt-4o-mini")
        ejecutar.assert_called_once_with("buscar_en_apuntes", {"pregunta": "¿Qué es el CUPS?"}, cliente)

    def test_sin_cliente_no_disponible(self):
        """Fuera del chat (sin cliente) la herramienta lo explica en vez de romper."""
        resultado = tools.ejecutar_herramienta("buscar_en_apuntes", {"pregunta": "x"})
        self.assertEqual(resultado["codigo"], "apuntes_no_disponibles")

    @patch("asistente.tools._apuntes", side_effect=ValueError("Aún no hay embeddings."))
    def test_sin_embeddings_lo_explica(self, _):
        """Si nadie ha ejecutado crear_embeddings, la IA recibe un error claro."""
        resultado = tools.ejecutar_herramienta("buscar_en_apuntes", {"pregunta": "x"}, Mock())
        self.assertEqual(resultado["codigo"], "apuntes_no_disponibles")

    @patch("asistente.tools._apuntes", return_value=APUNTES)
    @patch("asistente.tools.buscar_en_apuntes")
    def test_fallo_de_la_api_se_explica(self, buscar, _):
        """Sin saldo o sin conexión, la IA recibe consulta_fallida, no una excepción."""
        buscar.side_effect = APIConnectionError(request=httpx2.Request("POST", "https://example.test"))
        resultado = tools.ejecutar_herramienta("buscar_en_apuntes", {"pregunta": "x"}, Mock())
        self.assertEqual(resultado["codigo"], "consulta_fallida")

    @patch("asistente.tools._apuntes", return_value=APUNTES)
    @patch("asistente.tools.buscar_en_apuntes", return_value={"estado": "sin_resultados"})
    def test_llama_a_buscar_con_los_apuntes_cargados(self, buscar, _):
        """La fontanería entrega a la parte de Aitor el cliente, los argumentos y los apuntes."""
        cliente = Mock()
        tools.ejecutar_herramienta("buscar_en_apuntes", {"pregunta": "x"}, cliente)
        buscar.assert_called_once_with(cliente, {"pregunta": "x"}, APUNTES)
