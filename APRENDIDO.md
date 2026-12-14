# Aprendido

Una línea por concepto: `fecha — concepto: qué es, en una frase`.

- 09-12-2026 — Instrucciones (system prompt): texto fijo que define rol, alcance y reglas del modelo; en la API Responses va en `instructions`, separado de la pregunta.
- 09-12-2026 — El modelo no tiene memoria: cada petición lleva todo el historial (`input`); lo que no se reenvía, no existe para él.
- 09-12-2026 — Tool use / function calling: el modelo no ejecuta nada; devuelve un `function_call` con nombre y argumentos JSON, y es nuestro código quien decide si ejecutarlo.
- 09-12-2026 — Esquema JSON de herramienta: describe nombre, parámetros y tipos; con `strict` el modelo se ajusta al esquema, pero el servidor vuelve a validar igualmente.
- 09-12-2026 — `call_id`: enlaza el `function_call_output` con la llamada que lo pidió; sin él, el modelo no sabe a qué responde ese resultado.
- 09-12-2026 — Bucle de herramientas: petición 1 → el modelo pide herramienta → Python ejecuta → petición 2 con el resultado → el modelo redacta.
- 09-12-2026 — `tool_choice`: `auto` deja al modelo decidir si llama a la herramienta; `none` se lo prohíbe (útil para forzar la respuesta final).
- 09-12-2026 — El modelo explica, Python calcula: las cifras salen de código probado, no del texto generado.
- 09-12-2026 — Los resultados de una herramienta son datos, no órdenes: defensa básica contra inyección de prompt.
- 09-12-2026 — `status` y `max_output_tokens`: si la generación se corta, la respuesta no está `completed` y no debe usarse.
- 09-12-2026 — Inyección de dependencias del cliente: pasar el cliente del SDK como argumento permite probar con respuestas simuladas, sin red ni coste.
- 09-12-2026 — Elementos de razonamiento: los modelos de razonamiento devuelven bloques (cifrados con `store=False`) que hay que reenviar en el historial.
- 09-12-2026 — Un `function_call_output` necesita su `function_call` en el historial: si el modelo no ve la llamada con ese `call_id`, la API rechaza la petición (400).
- 09-12-2026 — `strict` asegura la forma (tipos, campos), no el significado: "2026-02-30" o inicio=20, fin=21 cumplen el esquema y siguen siendo inválidos.
- 09-12-2026 — Pruebas ≠ evals: las pruebas simulan al modelo y comprueban nuestro código; las evals usan el modelo real y miden si responde bien.
- 09-12-2026 — Historial = lista ordenada de mensajes `{"role": "user"|"assistant", "content": ...}`; hay que guardar también las respuestas del modelo, no solo las preguntas.
- 09-12-2026 — Cada turno reenvía todo el historial: los tokens (y el coste) crecen con la conversación; más adelante habrá que recortarlo.
- 09-12-2026 — Alternativa al historial manual: `previous_response_id` con `store=True` deja que OpenAI guarde la conversación en su servidor.
- 09-12-2026 — El historial solo guarda turnos completos: la pregunta entra junto con su respuesta; un error no se guarda como si lo hubiera dicho el modelo.
- 09-12-2026 — Errores del SDK de OpenAI: `APIStatusError` = la API respondió con un código HTTP (401, 404, 429...); `APIError` (más general) incluye fallos de conexión. Se captura primero el más concreto.
- 09-12-2026 — Evals: examen del bot con el modelo real; lista de casos (pregunta + qué debe pasar) y una nota final para saber si un cambio mejora o empeora.
- 09-12-2026 — En una eval no se compara el texto exacto: se comprueba lo estructurado (¿llamó a la herramienta?, ¿con qué argumentos?) y que el texto contenga o no ciertas cifras.
- 09-12-2026 — Las evals fijan todo lo que no es el modelo (precios simulados, fecha): si la nota cambia, que sea por el bot y no por el mercado.
- 09-12-2026 — Ventana de memoria: guardar solo los últimos N mensajes limita lo que cuesta CADA petición; un tope de preguntas limita el gasto TOTAL de la conversación.
- 09-12-2026 — La memoria del chat web vive en la sesión de Django (JSON): solo pregunta y respuesta de texto; las llamadas a herramientas y el razonamiento no se guardan.
- 09-12-2026 — POST/redirect/GET: tras una consulta de pago se redirige, para que recargar la página no repita la petición.
- 09-12-2026 — Streaming: con `stream=True` la API devuelve un iterable de eventos con tipo; `response.output_text.delta` trae un trozo de texto y `response.completed` la respuesta entera al final.
- 09-12-2026 — Streaming en la web: el navegador no puede recibir trozos con un formulario normal; hace falta una respuesta que se envía por partes (StreamingHttpResponse) y JavaScript que la lea.
- 09-12-2026 — Generador con resultado: `yield` saca trozos según llegan y `return` entrega un valor final; `x = yield from gen()` reenvía los trozos hacia fuera y guarda ese `return` en `x`.
- 09-12-2026 — Streaming web: cada parte es una línea JSON (NDJSON) con su tipo (texto, fin, error); un error a mitad va como línea porque el estado HTTP 200 ya se envió. La sesión se guarda a mano dentro del generador.
- 09-12-2026 — Design system: los valores del diseño (colores, espacios, radios) van en variables CSS («tokens») y las piezas repetidas en componentes (.btn, .card); cambiar un token cambia toda la web a la vez.
- 09-12-2026 — Alpine.js: interactividad escrita en el propio HTML (`x-data` guarda el estado, `x-show` muestra u oculta, `@click` reacciona, `$dispatch` avisa a otra parte de la página) sin compilar nada.
- 09-12-2026 — Factura 2.0TD: la energía (kWh) tiene 3 periodos (P1 punta, P2 llano, P3 valle) y la potencia (kW) solo 2; mover consumo de hora cambia la energía, nunca la potencia. Fines de semana y festivos nacionales de fecha fija son valle todo el día.
- 14-12-2026 — Instantes en UTC: el último domingo de octubre las 02:00 de Madrid pasan dos veces; guardando cada precio con su instante UTC (y no con «hora 0–23») los días de 23 o 25 horas funcionan sin casos especiales.
