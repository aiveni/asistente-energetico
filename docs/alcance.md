# Alcance del proyecto

Definido con Aitor el 09-12-2026. Este documento manda: dice hacia dónde vamos,
qué falta, en qué orden y cuándo paramos. Las tareas pequeñas del día a día
siguen en `_local/TASKS.md`.

**Regla para no perderse:** una idea nueva va a «Ideas sueltas», al final. Solo
entra en el alcance si Aitor decide cambiarla por otra cosa de la lista.

---

## Objetivo general

**Ayudar a los hogares a entender su consumo eléctrico y a decidir qué cambiar
para pagar menos.**

El proyecto tiene dos objetivos a la vez:

1. **Producto:** que sea útil de verdad a personas reales.
2. **Empleo:** que Aitor aprenda, escribiéndolo él (modo aprendizaje), las
   habilidades de IA que piden las ofertas de trabajo, y pueda enseñarlas en su
   portfolio.

- **Para quién:** hogares de la España peninsular con contador inteligente. Las
  empresas quedan fuera (ver alcance largo).
- **Principio:** toda cifra sale de cálculos en Python con pruebas y supuestos a
  la vista. La IA explica y elige herramientas; nunca inventa números.
- **Cómo crece:** cada ampliación tiene que tener una utilidad que se pueda
  comprobar con personas reales antes de pasar a la siguiente.

### Habilidades de IA para el empleo y dónde se aprenden

| Habilidad (como aparece en las ofertas) | Dónde | Alcance |
|---|---|---|
| Llamar a un LLM por API, memoria y streaming | Chat actual | Hecho |
| Tool use / function calling | Chat con varias herramientas | Corto |
| Evals (examen del modelo) | `evals/`, ampliado | Corto |
| RAG: embeddings y búsqueda por similitud | Dudas de la factura, hecho a mano | Corto |
| Control de coste y límites (tokens, topes) | Antes de publicar | Corto |
| LangChain: extracción de documentos con structured output | «Lee mi factura» (PDF o foto) | Medio |
| LangChain: RAG con loaders, splitters, retrievers y fallbacks | RAG sobre PDF oficiales; si un proveedor falla, responde otro | Medio |
| Observabilidad: trazas, coste y evals (LangSmith o Langfuse) | Junto a LangChain | Medio |
| LangGraph: agente con estado, confirmación humana y persistencia | «Asesor»: lee, confirma, calcula, propone y explica | Medio |
| MCP (Model Context Protocol) | Ofrecer nuestras herramientas a otros asistentes | Medio |
| Varios proveedores de modelos | Comparar dos modelos con las mismas evals | Medio |
| Base vectorial en producción (pgvector) | RAG con PostgreSQL al publicar o ampliar | Medio |

### Qué sabrá hacer el asistente

| Capacidad | Ejemplo de uso | Alcance |
|---|---|---|
| Planificar consumos | «Tengo que poner la lavadora; ¿a qué hora es más barato?» | Corto (hecho: 1 a 8 h y potencia) |
| Estimar y comparar costes | «¿Cuánto cambia si pongo el lavavajillas ahora o esta noche?» | Corto |
| Entender tu factura | «¿Gasto mucho en horas caras?» | Corto |
| Leer tu factura sola | «Te subo el PDF (o una foto) y sácame tú los datos» | Medio |
| Resolver dudas con fuentes oficiales | «¿Qué es el término de potencia?» | Corto (factura); medio (autoconsumo) |
| Analizar tu consumo real | «¿Cuándo consumo más y qué podría mover?» | Corto (hecho); medio (más formatos) |
| Preguntar con tus palabras | «¿Qué puedo cambiar para gastar menos?» | Corto (básico); medio (Asesor con LangGraph) |
| Elegir tarifa | «Con mi consumo, ¿me conviene PVPC, precio fijo o indexada?» | Medio |
| Consumir en la hora más limpia | «¿Cuándo hay menos CO₂ en la red?» | Medio |
| Planificar con horarios reales | «Tengo que cargar el coche 3 horas antes de las 7; ¿cuándo empiezo?» | Medio |
| Autoconsumo con placas | «¿Encajan mis consumos con lo que producen mis placas?» | Largo |
| Simular una instalación solar | «¿Qué me aportaría poner placas?» | Largo |

### APIs externas que aportan valor

| API | Para qué | Coste y acceso | Alcance |
|---|---|---|---|
| REData (Red Eléctrica) | Precios PVPC | Gratis, sin clave. Ya la usamos | Hecho |
| REData, generación y emisiones | La hora más limpia (menos CO₂) | Gratis, sin clave | Medio |
| OMIE | Precio del mercado mayorista para las tarifas indexadas | Archivos públicos gratuitos | Medio |
| Festivos nacionales (librería `holidays` o API Nager.Date) | En los tramos horarios, sábados, domingos y festivos nacionales son valle todo el día | Gratis | Medio |
| PVGIS (Comisión Europea) | Producción solar estimada según ubicación e instalación | Gratis, sin clave | Largo |
| Open-Meteo | Previsión de sol y temperatura: «mañana hará sol, pon la lavadora con tus placas a mediodía» | Gratis, sin clave para uso no comercial | Largo |
| Datadis | Traer los consumos del usuario sin descargar archivos | Necesita la autorización del usuario: nunca pedir ni guardar su contraseña | Largo |

### El recorrido completo, cuando todo esté hecho

1. La persona entra y elige qué tiene a mano: su factura, su archivo de consumos o nada.
2. Indica su tarifa: PVPC, precio fijo, tramos horarios o indexada.
3. Recibe un análisis: cuánto gasta, cuándo, cuánto le cuesta y qué parte cae en horas caras.
4. Pregunta «¿qué puedo cambiar para gastar menos?».
5. El asistente compara escenarios con esos datos (mover la lavadora, cambiar de
   tarifa…) y explica cada resultado con sus supuestos y fuentes.
6. Si tiene placas, ve también cómo encaja su consumo con su producción.

---

## Alcance corto: versión 1, «terminado y publicado»

✅ **Terminado el 28-12-2026.** Recorrido completo comprobado en la web publicada: planificador con comparación de costes, factura, análisis del CSV y una duda respondida con los apuntes.

Cuando esto esté hecho, **el proyecto está terminado**. Lo que venga después es
ampliación, no obligación.

1. ✅ *(14-12-2026)* **Factura:** con los 3 números de la factura (kWh en punta, llano y valle), la
   web dice qué parte gastas en horas caras y cuánto ahorrarías pasando una
   parte a valle. Incluye formulario, cálculo en Python con pruebas y página de
   resultado.
2. ✅ *(28-12-2026: embeddings creados, búsqueda híbrida (BM25 + vectores con Reciprocal Rank Fusion) y umbral 0,3; todos los casos de búsqueda de las evals aciertan)* **RAG hecho a mano, dudas de la factura:** «¿qué es el término de potencia?»,
   «¿qué son los peajes?». Usa unos pocos documentos oficiales (CNMC, IDAE,
   MITECO) troceados y convertidos en embeddings, con búsqueda por similitud sin
   frameworks. Responde con cita y fecha, dice «no lo sé» si no hay información
   y no obedece instrucciones escondidas en los documentos.
3. ✅ *(21-12-2026)* **Horas baratas, completo:**
   - duración de 1 a 8 horas, no solo 2;
   - potencia del aparato (1 kW por defecto), para que el coste sea el del aparato;
   - comparar la mejor hora con la hora que elijas («ahora te cuesta X; a las 3:00, Y»).
4. ✅ *(28-12-2026: 30/31 en dos pasadas seguidas con temperatura 0 y búsqueda híbrida; empezó en 24/31)* **Chat con tres herramientas:** horas baratas, factura y buscar en los
   documentos; la IA elige cuál necesita. El examen (evals) pasa a unas 20
   preguntas: varios turnos («¿y el 16?») y dudas de RAG.
5. ✅ *(28-12-2026: tokens, coste y tope de 20 al día funcionando; coste real en la página de gastos de OpenAI: 0,10 $ en todo diciembre con gpt-4o-mini y embeddings, por debajo de lo estimado)* **Coste y límites:** guardar tokens y coste de cada respuesta, con tope de
   uso por usuario y día, tiempo máximo y respuestas claras cuando algo esté
   fuera de alcance.
6. ✅ *(28-12-2026: probada por otra persona además de Aitor)* **Probar con personas:** 2 o 3 personas (familia o amigos) usan la web sin
   ayuda. Se apunta en qué se atascan y se arregla lo importante.
7. ✅ *(28-12-2026: publicada en https://aiveni.pythonanywhere.com/ con PythonAnywhere gratis, SQLite y sin Gunicorn ni PostgreSQL; comprobada desde fuera, también desde el móvil; chat activo con clave de OpenAI; condiciones de Red Eléctrica revisadas el 28-12-2026: fuente con enlace y fecha de actualización en cada página)* **Publicar en internet:**
   - configuración de producción (secretos, DEBUG, hosts, HTTPS);
   - elegir alojamiento y coste;
   - Gunicorn, PostgreSQL y caché compartida;
   - revisar las condiciones de uso y la atribución de los datos de Red Eléctrica;
   - comprobar que funciona desde fuera del ordenador.
8. ✅ *(28-12-2026: README nuevo con capturas, diagrama del chat y lo aprendido; el detalle pasa a `docs/manual.md`)* **Portfolio:** README con capturas, enlace, diagrama de cómo funciona el
   chat (herramientas y RAG) y decisiones principales.

### Está terminado cuando…

- [x] Planificar con comparación de costes, factura, dudas con RAG y análisis del archivo funcionan de principio a fin. *(probado en la web publicada, 28-12-2026)*
- [x] Toda cifra sale de Python con pruebas, nunca de la IA.
- [x] El chat saca al menos 18 de 20 en el examen (evals). *(30/31 dos veces, 28-12-2026)*
- [x] Al menos 2 personas han usado la web sin ayuda.
- [x] Aitor ha escrito el núcleo de IA: llamada, memoria, streaming, herramientas, RAG y evals.
- [x] La web está publicada y el README sirve como pieza de portfolio.

### Tareas de oficio que se hacen por el camino

- Ramas `feature/...` y pull requests hacia `development`; de `development` a `main` para publicar.
- Proteger `main` y `development` en GitHub.
- `ruff` en CI y los detalles menores de `docs/revision-2026-11-20.md`.
- Pruebas de límites del horario (fuera de 0–24, invertido, fin a las 24).
- Revisar la antigüedad de los precios publicados, que no es lo mismo que la caducidad de la caché.
- Aitor explica con sus palabras el algoritmo del planificador (repaso).

---

## Alcance medio: versión 2, «un asistente que entiende tu caso»

Se empieza cuando la versión 1 esté terminada. El objetivo es completar el
recorrido (tus datos, tu tarifa y «¿qué puedo cambiar?») y aprender los
frameworks que piden las ofertas.

1. **LangChain, «Lee mi factura»:** subes el PDF o una foto de la factura y la IA
   extrae los datos con structured output (esquema Pydantic): kWh de punta,
   llano y valle, potencia, tarifa, días e importe. Rellena el caso de la
   factura sin teclear. Privacidad: se avisa de que la factura va a OpenAI, solo
   se extraen esos campos y no se guarda el archivo. Lleva evals de extracción
   con facturas de ejemplo ficticias.
2. **LangChain, RAG y chat:** rehacer el RAG con loaders de PDF, splitters y
   retriever con citas, y el chat con LangChain. Añadir respuesta de respaldo:
   si un proveedor falla, responde otro modelo. Comparar con la versión a mano
   (código, pruebas, dependencias y nota en las evals) y apuntar la decisión en
   `docs/decisiones.md`.
3. **Observabilidad:** LangSmith o Langfuse para ver cada paso del chat, su
   coste y los resultados de las evals en un panel.
4. **Archivo de la distribuidora:** aceptar el CSV tal cual lo descargas de la
   web de tu distribuidora o de Datadis, y periodos largos (un mes o un año).
5. **«No tengo nada a mano»:** estimar con los aparatos que usas y a qué hora,
   con consumos típicos y los supuestos a la vista.
6. **Tu tarifa:** indicar si tienes PVPC, precio fijo, tramos horarios (con
   festivos nacionales) o indexada, con los precios de tu contrato. Todo el
   análisis usa esa tarifa.
7. **¿Qué tarifa me conviene?:** comparar tu consumo real con cada tipo de
   tarifa (OMIE para las indexadas) y explicar la diferencia y sus supuestos.
8. **«Asesor» con LangGraph:** el agente de «¿qué puedo cambiar para gastar
   menos?», como un grafo de pasos con estado:
   - **reunir datos:** factura leída, archivo o «no tengo nada»;
   - **confirmar:** el grafo se pausa y te enseña lo que ha entendido para que lo
     corrijas (human-in-the-loop);
   - **analizar** con las herramientas;
   - **proponer** cambios de horario y de tarifa;
   - **comprobar** cada propuesta calculándola, y descartar las que no ahorran;
   - **explicar** las mejores, ordenadas por ahorro y con sus supuestos.

   El estado se guarda (checkpointer) para retomar la conversación otro día, y
   una pregunta simple se desvía a la herramienta o al RAG sin pasar por todo el
   grafo. Lleva sus propias evals.
9. **RAG ampliado:** autoconsumo y compensación de excedentes; base vectorial en
   PostgreSQL (pgvector) y evals de RAG (¿el fragmento es el bueno? ¿la cita
   respalda la respuesta?).
10. **Servidor MCP:** ofrecer las herramientas (horas baratas, factura) para que
   otros asistentes como Claude o ChatGPT puedan usarlas.
11. **Comparar modelos:** pasar las mismas evals con dos modelos (de dos
    proveedores) y elegir por nota, coste y velocidad.
12. **La hora más limpia:** CO₂ de la red por horas (REData), junto al precio.
13. **Horarios reales de aparatos:** por ejemplo, «cargar el coche 3 horas antes
    de las 7», aunque cruce la medianoche.
14. **Fecha inteligente:** después de las 20:30 proponer mañana, que es cuando
    salen esos precios.
15. **Probar con personas otra vez,** ahora con sus propios datos.

---

## Alcance largo: ideas grandes, sin compromiso

Se decide una por una y solo si apetece. No hacen falta para dar el proyecto por bueno.

- **Autoconsumo con placas:** para quien ya las tiene, cruzar su consumo con su
  producción (autoconsumo, excedentes, energía de la red) en las mismas horas.
- **Simular una instalación solar:** estimar la producción con PVGIS (ubicación,
  potencia, orientación e inclinación) y compararla con tu consumo. Es una
  estimación con datos históricos, no una predicción del tiempo.
- **Previsión con el tiempo:** con Open-Meteo, decir cuándo aprovechar tus
  placas mañana.
- **Datadis automático:** traer tus consumos sin descargar archivos, con tu
  autorización y sin pedir ni guardar contraseñas.
- **Potencia contratada:** calcular si te sobra potencia con tus datos de consumo.
- **Empresas:** tarifa 3.0TD con seis periodos.
- **Días con cambio de hora** (23 o 25 horas) en todos los cálculos.
- **Frontal moderno:** React y Tailwind.
- **Historial guardado:** conversaciones, consumos y tarifa en la base de datos, cifrados.
- **Skills propias** si repetimos procedimientos a menudo.

---

## Ideas sueltas

(Aquí van las ideas nuevas mientras se trabaja. Se revisan al terminar cada alcance.)
