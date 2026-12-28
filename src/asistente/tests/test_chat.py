"""Pruebas del recorrido modelo-herramienta con respuestas y precios simulados."""

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
from django.test import SimpleTestCase
from openai import OpenAI
from openai.types.responses import Response

from asistente.chat import (
    ErrorChat, actualizar_historial, responder_pregunta, responder_pregunta_en_stream,
)


def respuesta_simulada(texto=None, elementos=None, estado="completed", uso=None):
    """Construye una respuesta del SDK sin consultar un modelo real.

    uso es (tokens_entrada, tokens_salida); sin él, la respuesta no trae usage.
    """
    salida = list(elementos or [])
    if texto is not None:
        salida.append({
            "id": "msg_prueba", "type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": texto, "annotations": []}],
        })
    return Response.model_validate({
        "id": "resp_prueba", "object": "response", "created_at": 0,
        "model": "gpt-4o-mini", "status": estado, "output": salida,
        "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
        **({"usage": {
            "input_tokens": uso[0], "output_tokens": uso[1], "total_tokens": sum(uso),
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        }} if uso else {}),
    })


def llamada_simulada(nombre="buscar_franja_barata", argumentos=None):
    """Representa la petición estructurada que podría devolver el modelo."""
    if argumentos is None:
        argumentos = json.dumps({"fecha": "2026-11-15", "inicio": 18, "fin": 22,
                                 "duracion": 2, "potencia_kw": 1, "hora_elegida": None})
    return {
        "type": "function_call", "id": "fc_prueba", "call_id": "call_prueba",
        "name": nombre, "arguments": argumentos, "status": "completed",
    }


class TestChat(SimpleTestCase):
    """Comprueba el protocolo, las cifras originales y los límites sin red real."""

    def setUp(self):
        """Prepara un cliente sustituible para los casos de error y aclaración."""
        self.cliente = Mock()
        self.pregunta = "Busca dos horas baratas el 15 de noviembre de 2026 entre las 18 y las 22."

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_sdk_envia_la_llamada_y_las_cifras_reales_del_motor(self, consulta):
        """El SDK serializa el historial completo y entrega 19–21 y 0,20 € sin alterar datos."""
        consulta.return_value = {
            18: Decimal("0.20"), 19: Decimal("0.12"),
            20: Decimal("0.08"), 21: Decimal("0.15"),
        }
        razonamiento = {
            "id": "rs_prueba", "type": "reasoning", "summary": [],
            "encrypted_content": "razonamiento-cifrado-de-prueba",
        }
        respuestas = iter([
            respuesta_simulada(elementos=[razonamiento, llamada_simulada()]),
            respuesta_simulada("La franja es 19:00–21:00; referencia de 0,20 € para 1 kW."),
        ])
        peticiones = []

        def simular_http(peticion):
            """Devuelve JSON del SDK y captura lo enviado sin salir a internet."""
            peticiones.append(json.loads(peticion.content))
            return httpx2.Response(200, json=next(respuestas).model_dump(mode="json"))

        with OpenAI(
            api_key="clave-ficticia-de-prueba", max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(simular_http)),
        ) as cliente:
            resultado = responder_pregunta(self.pregunta, cliente, "gpt-4o-mini")

        self.assertEqual(len(peticiones), 2)
        primera, segunda = peticiones
        self.assertTrue(primera["tools"][0]["strict"])
        self.assertEqual(primera["tools"][0]["type"], "function")
        self.assertFalse(primera["store"])
        # Temperatura 0 en las dos llamadas: respuestas estables, no creativas.
        self.assertEqual(primera["temperature"], 0)
        self.assertEqual(segunda["temperature"], 0)
        self.assertFalse(primera["parallel_tool_calls"])
        self.assertEqual(primera["tool_choice"], "auto")
        self.assertEqual(segunda["tool_choice"], "none")
        self.assertEqual(segunda["instructions"], primera["instructions"])
        self.assertEqual(segunda["input"][1]["encrypted_content"], razonamiento["encrypted_content"])
        salida = segunda["input"][-1]
        self.assertEqual(salida["type"], "function_call_output")
        self.assertEqual(salida["call_id"], "call_prueba")
        datos = json.loads(salida["output"])
        self.assertEqual(datos["resultado"]["coste_eur"], "0.20")
        self.assertEqual((datos["resultado"]["inicio"], datos["resultado"]["fin"]), (19, 21))
        self.assertEqual(resultado["llamada"]["resultado"], datos)
        self.assertIn("0,20", resultado["respuesta"])
        consulta.assert_called_once_with("2026-11-15")

    def test_no_envia_opciones_especificas_de_modelos_de_razonamiento(self):
        """GPT-4o mini recibe una petición sin reasoning ni include de razonamiento."""
        peticiones = []

        def simular_http(peticion):
            """Rechaza en el transporte simulado las opciones incompatibles."""
            datos = json.loads(peticion.content)
            peticiones.append(datos)
            self.assertEqual(datos["model"], "gpt-4o-mini")
            self.assertNotIn("reasoning", datos)
            self.assertNotIn("include", datos)
            return httpx2.Response(200, json=respuesta_simulada("¿Para qué fecha?").model_dump(mode="json"))

        with OpenAI(
            api_key="clave-ficticia-de-prueba", max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(simular_http)),
        ) as cliente:
            resultado = responder_pregunta("Busca dos horas baratas.", cliente, "gpt-4o-mini")
        self.assertEqual(len(peticiones), 1)
        self.assertIsNone(resultado["llamada"])

    @patch("asistente.chat.ejecutar_herramienta")
    def test_puede_pedir_aclaracion_sin_ejecutar_python(self, ejecutar):
        """Una pregunta incompleta puede terminar con una aclaración y una sola petición."""
        self.cliente.responses.create.return_value = respuesta_simulada("¿Para qué fecha y horario?")
        resultado = responder_pregunta("Quiero dos horas baratas.", self.cliente, "modelo-prueba")
        self.assertIsNone(resultado["llamada"])
        self.assertIn("fecha", resultado["respuesta"])
        self.cliente.responses.create.assert_called_once()
        ejecutar.assert_not_called()

    def test_preguntas_invalidas_no_consultan_al_modelo(self):
        """Rechaza entrada vacía, tipos ajenos y texto excesivo antes de cualquier petición."""
        for pregunta in [None, [], "", "  ", "x" * 4001]:
            with self.subTest(pregunta=type(pregunta).__name__):
                with self.assertRaises(ErrorChat):
                    responder_pregunta(pregunta, self.cliente, "modelo-prueba")
        self.cliente.responses.create.assert_not_called()

    @patch("asistente.chat.ejecutar_herramienta")
    def test_json_roto_no_ejecuta_la_herramienta(self, ejecutar):
        """Una llamada mal formada se detiene antes de consultar precios."""
        self.cliente.responses.create.return_value = respuesta_simulada(
            elementos=[llamada_simulada(argumentos="{roto")],
        )
        with self.assertRaisesMessage(ErrorChat, "JSON no válido"):
            responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
        ejecutar.assert_not_called()
        self.cliente.responses.create.assert_called_once()

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_nombres_y_argumentos_invalidos_devuelven_error_al_modelo(self, consulta):
        """El ejecutor comprueba también las llamadas recibidas del modelo."""
        casos = [
            (llamada_simulada(nombre="leer_archivo"), "herramienta_no_disponible"),
            (llamada_simulada(argumentos='{"fecha":"2026-11-15","inicio":true,"fin":22,"duracion":2,"potencia_kw":1,"hora_elegida":null}'), "argumentos_invalidos"),
        ]
        for llamada, codigo in casos:
            with self.subTest(codigo=codigo):
                self.cliente.responses.create.side_effect = [
                    respuesta_simulada(elementos=[llamada]),
                    respuesta_simulada("No se ha podido realizar esa consulta."),
                ]
                resultado = responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
                self.assertEqual(resultado["llamada"]["resultado"]["codigo"], codigo)
        consulta.assert_not_called()

    @patch("asistente.tools.obtener_precios_con_cache", side_effect=ValueError("detalle-interno"))
    def test_fallo_de_precios_se_envia_como_error_sin_cifras(self, consulta):
        """El segundo mensaje recibe el problema controlado, sin inventar costes."""
        self.cliente.responses.create.side_effect = [
            respuesta_simulada(elementos=[llamada_simulada()]),
            respuesta_simulada("No hay precios disponibles para ese horario."),
        ]
        resultado = responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
        salida = self.cliente.responses.create.call_args.kwargs["input"][-1]["output"]
        self.assertEqual(json.loads(salida)["estado"], "error")
        self.assertNotIn("detalle-interno", salida)
        self.assertNotIn("coste_eur", salida)
        self.assertEqual(resultado["llamada"]["resultado"]["codigo"], "precios_no_disponibles")

    @patch("asistente.chat.ejecutar_herramienta")
    def test_multiples_llamadas_no_ejecutan_ninguna(self, ejecutar):
        """Incluso si el proveedor incumple la opción, solo se permite una llamada."""
        self.cliente.responses.create.return_value = respuesta_simulada(
            elementos=[llamada_simulada(), llamada_simulada()],
        )
        with self.assertRaisesMessage(ErrorChat, "una sola llamada"):
            responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
        ejecutar.assert_not_called()

    @patch("asistente.chat.ejecutar_herramienta", return_value={"estado": "error"})
    def test_no_hay_tercera_peticion_ni_segunda_ejecucion(self, ejecutar):
        """Una nueva llamada tras devolver el resultado se detiene, sin formar un bucle."""
        self.cliente.responses.create.side_effect = [
            respuesta_simulada(elementos=[llamada_simulada()]),
            respuesta_simulada(elementos=[llamada_simulada()]),
        ]
        with self.assertRaisesMessage(ErrorChat, "más herramientas"):
            responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
        self.assertEqual(self.cliente.responses.create.call_count, 2)
        ejecutar.assert_called_once()

    @patch("asistente.chat.ejecutar_herramienta")
    def test_respuestas_incompletas_o_vacias_no_se_presentan_como_resultado(self, ejecutar):
        """No se ejecutan llamadas truncadas ni se acepta texto vacío."""
        for respuesta in [
            respuesta_simulada(elementos=[llamada_simulada()], estado="incomplete"),
            respuesta_simulada(estado="failed"), respuesta_simulada("  "),
        ]:
            with self.subTest(estado=respuesta.status):
                self.cliente.responses.create.return_value = respuesta
                with self.assertRaises(ErrorChat):
                    responder_pregunta(self.pregunta, self.cliente, "modelo-prueba")
        ejecutar.assert_not_called()

    def test_envia_la_memoria_antes_de_la_pregunta_sin_modificarla(self):
        """Los turnos anteriores van delante de la pregunta nueva y no se alteran."""
        self.cliente.responses.create.return_value = respuesta_simulada("Para el 16, ¿qué horario?")
        previo = [
            {"role": "user", "content": "Dos horas baratas el 15 de noviembre de 2026 de 18 a 22."},
            {"role": "assistant", "content": "De 19:00 a 21:00."},
        ]
        copia = [dict(mensaje) for mensaje in previo]

        responder_pregunta("¿Y el 16?", self.cliente, "modelo-prueba", previo)

        enviado = self.cliente.responses.create.call_args.kwargs["input"]
        self.assertEqual(enviado, [*copia, {"role": "user", "content": "¿Y el 16?"}])
        self.assertEqual(previo, copia)


class TestActualizarHistorial(SimpleTestCase):
    """Fija el contrato de la memoria: turnos completos, lista nueva y ventana limitada."""

    def test_anade_pregunta_y_respuesta_como_dos_mensajes(self):
        """Un turno añade primero la pregunta del usuario y después la respuesta."""
        historial = actualizar_historial([], "Hola", "¡Hola! ¿En qué te ayudo?")
        self.assertEqual(historial, [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "¡Hola! ¿En qué te ayudo?"},
        ])

    def test_no_modifica_la_lista_recibida(self):
        """Devuelve una lista nueva: la memoria anterior sigue intacta."""
        previo = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
        nuevo = actualizar_historial(previo, "c", "d")
        self.assertEqual(len(previo), 2)
        self.assertIsNot(nuevo, previo)

    def test_conserva_solo_los_mensajes_mas_recientes(self):
        """Con la ventana llena se descarta el turno más antiguo, nunca medio turno."""
        historial = []
        for numero in range(1, 5):
            historial = actualizar_historial(historial, f"p{numero}", f"r{numero}", maximo=4)
        self.assertEqual([mensaje["content"] for mensaje in historial], ["p3", "r3", "p4", "r4"])
        self.assertEqual(historial[0]["role"], "user")


def eventos_simulados(*trozos, final=None):
    """Representa el stream de la API: deltas de texto y, si hay, el evento final."""
    eventos = [SimpleNamespace(type="response.created")]
    eventos += [SimpleNamespace(type="response.output_text.delta", delta=trozo) for trozo in trozos]
    if final is not None:
        eventos.append(SimpleNamespace(type="response.completed", response=final))
    return iter(eventos)


class TestChatEnStream(SimpleTestCase):
    """Comprueba que el texto sale a trozos y que el resultado final es el mismo."""

    def setUp(self):
        """Prepara un cliente sustituible que devuelve eventos en lugar de respuestas."""
        self.cliente = Mock()

    def test_produce_los_trozos_y_al_final_el_resultado(self):
        """Los deltas salen en orden y el último elemento es el diccionario final."""
        self.cliente.responses.create.return_value = eventos_simulados(
            "¿Para qué ", "fecha?", final=respuesta_simulada("¿Para qué fecha?"),
        )
        elementos = list(responder_pregunta_en_stream("Dos horas baratas", self.cliente, "modelo-prueba"))
        self.assertEqual(elementos, [
            "¿Para qué ", "fecha?", {"respuesta": "¿Para qué fecha?", "llamada": None,
                                     "uso": {"peticiones": 1, "tokens_entrada": 0, "tokens_salida": 0}},
        ])
        self.assertTrue(self.cliente.responses.create.call_args.kwargs["stream"])

    def test_sin_evento_final_no_hay_resultado(self):
        """Un stream cortado antes de response.completed no se da por bueno."""
        self.cliente.responses.create.return_value = eventos_simulados("La franja es")
        with self.assertRaisesMessage(ErrorChat, "no ha terminado"):
            list(responder_pregunta_en_stream("Dos horas baratas", self.cliente, "modelo-prueba"))

    @patch("asistente.tools.obtener_precios_con_cache")
    def test_con_herramienta_transmite_la_segunda_respuesta(self, consulta):
        """La primera petición pide la herramienta; el texto llega en la segunda."""
        consulta.return_value = {
            18: Decimal("0.20"), 19: Decimal("0.12"), 20: Decimal("0.08"), 21: Decimal("0.15"),
        }
        self.cliente.responses.create.side_effect = [
            eventos_simulados(final=respuesta_simulada(elementos=[llamada_simulada()])),
            eventos_simulados("De 19:00 ", "a 21:00.", final=respuesta_simulada("De 19:00 a 21:00.")),
        ]
        *trozos, resultado = responder_pregunta_en_stream(
            "Dos horas baratas el 15 de noviembre de 2026 entre las 18 y las 22.",
            self.cliente, "modelo-prueba",
        )
        self.assertEqual(trozos, ["De 19:00 ", "a 21:00."])
        self.assertEqual(resultado["llamada"]["resultado"]["resultado"]["inicio"], 19)
        self.assertEqual(self.cliente.responses.create.call_count, 2)


class TestInstruccionesPlanificador(SimpleTestCase):
    """Paso C: las instrucciones cuentan lo mismo que la herramienta nueva."""

    def setUp(self):
        """Las instrucciones en minúsculas, para no depender de mayúsculas."""
        from asistente.chat import INSTRUCCIONES
        self.texto = INSTRUCCIONES.lower()

    def test_no_queda_el_limite_antiguo_de_dos_horas(self):
        """Lo que ya no es verdad no puede seguir en el prompt."""
        self.assertNotIn("no admites otras duraciones", self.texto)
        self.assertNotIn("1 kw constante durante dos horas", self.texto)

    def test_cuenta_las_capacidades_nuevas(self):
        """Duración de 1 a 8 horas, potencia del aparato y ahorro frente a la hora elegida."""
        self.assertIn("1 a 8", self.texto)
        self.assertIn("potencia", self.texto)
        self.assertIn("ahorro", self.texto)

    def test_dice_que_hacer_si_faltan_datos(self):
        """Igual que la descripción de la herramienta: 2 h y 1 kW como supuestos."""
        self.assertIn("supuesto", self.texto)

    def test_mantiene_las_reglas_de_siempre(self):
        """Sin medianoche, sin cifras inventadas y con fecha, zona y fuente."""
        self.assertIn("medianoche", self.texto)
        self.assertIn("no calcules, estimes ni inventes cifras", self.texto)
        self.assertIn("europe/madrid", self.texto)


class TestInstruccionesFactura(SimpleTestCase):
    """Paso 4: las instrucciones cuentan la tercera herramienta y cómo elegir."""

    def setUp(self):
        """Las instrucciones en minúsculas, para no depender de mayúsculas."""
        from asistente.chat import INSTRUCCIONES
        self.texto = INSTRUCCIONES.lower()

    def test_nombra_las_tres_herramientas(self):
        """El modelo ve las tres en las instrucciones, no solo en el esquema."""
        for nombre in ("buscar_franja_barata", "revisar_factura", "buscar_en_apuntes"):
            with self.subTest(nombre):
                self.assertIn(nombre, self.texto)

    def test_dice_como_elegir_entre_factura_y_apuntes(self):
        """«¿Cuánto gasto en punta?» va a la factura; «¿qué es la punta?», a los apuntes."""
        self.assertIn("cómo elegir", self.texto)
        self.assertIn("aunque antes hayáis hablado de su factura", self.texto)

    def test_pregunta_la_tarifa_y_no_la_supone(self):
        """Suponer PVPC daría euros que no son los suyos."""
        self.assertIn("no la supongas", self.texto)
        self.assertIn("no_se", self.texto)

    def test_porcentaje_por_defecto_y_alcance(self):
        """20 % avisando, y solo energía: ni potencia ni impuestos."""
        self.assertIn("20 %", self.texto)
        self.assertIn("no incluye potencia, impuestos", self.texto)

    def test_usa_los_datos_de_turnos_anteriores(self):
        """«¿Y con un 30 %?» no debe volver a pedir los kWh."""
        self.assertIn("mensajes anteriores", self.texto)


class TestUsoDeTokens(SimpleTestCase):
    """Paso 5: cada pregunta devuelve cuántas peticiones y tokens ha gastado (parte de Aitor)."""

    def setUp(self):
        """Un cliente sustituible: no hay red ni gasto."""
        self.cliente = Mock()

    def test_sin_herramienta_una_peticion(self):
        """Los tokens son los de la única respuesta."""
        self.cliente.responses.create.return_value = respuesta_simulada("Hola", uso=(900, 40))
        resultado = responder_pregunta("Hola", self.cliente, "gpt-4o-mini")
        self.assertEqual(resultado["uso"], {"peticiones": 1, "tokens_entrada": 900, "tokens_salida": 40})

    @patch("asistente.chat.ejecutar_herramienta", return_value={"estado": "ok", "resultado": {}})
    def test_con_herramienta_suma_las_dos_peticiones(self, _):
        """La segunda petición reenvía todo: su entrada también se paga."""
        self.cliente.responses.create.side_effect = [
            respuesta_simulada(elementos=[llamada_simulada()], uso=(1200, 30)),
            respuesta_simulada("De 19:00 a 21:00.", uso=(1500, 80)),
        ]
        resultado = responder_pregunta("Horas baratas", self.cliente, "gpt-4o-mini")
        self.assertEqual(resultado["uso"], {"peticiones": 2, "tokens_entrada": 2700, "tokens_salida": 110})

    def test_sin_usage_cuenta_cero_tokens_pero_la_peticion(self):
        """Si la API no manda usage, no se rompe: 0 tokens, pero la petición sí se hizo."""
        self.cliente.responses.create.return_value = respuesta_simulada("Hola")
        resultado = responder_pregunta("Hola", self.cliente, "gpt-4o-mini")
        self.assertEqual(resultado["uso"], {"peticiones": 1, "tokens_entrada": 0, "tokens_salida": 0})

    def test_en_stream_tambien(self):
        """El uso llega en el evento final del stream; el resultado es el mismo."""
        self.cliente.responses.create.return_value = eventos_simulados(
            "Ho", "la", final=respuesta_simulada("Hola", uso=(900, 40)))
        *_, resultado = responder_pregunta_en_stream("Hola", self.cliente, "gpt-4o-mini")
        self.assertEqual(resultado["uso"], {"peticiones": 1, "tokens_entrada": 900, "tokens_salida": 40})
