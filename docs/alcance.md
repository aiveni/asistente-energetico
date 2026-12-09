# Alcance del proyecto

Definido con Aitor el 09-12-2026. Este documento manda: dice hacia dónde vamos,
qué falta, en qué orden y cuándo paramos. Las tareas pequeñas del día a día
siguen en `_local/TASKS.md`.

**Regla para no perderse:** una idea nueva va a «Ideas sueltas», al final. Solo
entra en el alcance si Aitor decide cambiarla por otra cosa de la lista.

---

## Objetivo general

**Ayudar a los hogares a entender su consumo eléctrico y a decidir qué cambiar
para pagar menos.** Es también el proyecto donde Aitor aprende a escribir el
núcleo de una IA: llamada al modelo, memoria, streaming, herramientas, evals y RAG.

- **Para quién:** hogares de la España peninsular con contador inteligente. Las
  empresas quedan fuera (ver alcance largo).
- **Principio:** toda cifra sale de cálculos en Python con pruebas y supuestos a
  la vista. La IA explica y elige herramientas; nunca inventa números.
- **Cómo crece:** cada ampliación tiene que tener una utilidad que se pueda
  comprobar con personas reales antes de pasar a la siguiente.

### Qué sabrá hacer el asistente

| Capacidad | Ejemplo de uso | Alcance |
|---|---|---|
| Planificar consumos | «Tengo que poner la lavadora; ¿a qué hora es más barato?» | Corto (hecho para 2 h) |
| Estimar y comparar costes | «¿Cuánto cambia si pongo el lavavajillas ahora o esta noche?» | Corto |
| Entender tu factura | «¿Gasto mucho en horas caras?» | Corto |
| Analizar tu consumo real | «¿Cuándo consumo más y qué podría mover?» | Corto (hecho); medio (más formatos) |
| Preguntar con tus palabras | «¿Qué puedo cambiar para gastar menos?» | Corto (básico); medio (completo) |
| Elegir tarifa | «Con mi consumo, ¿me conviene PVPC o precio fijo?» | Medio |
| Resolver dudas con fuentes oficiales | «¿Qué es el término de potencia?», «¿cómo funciona la compensación de excedentes?» | Medio (RAG) |
| Planificar con horarios reales | «Tengo que cargar el coche 3 horas antes de las 7; ¿cuándo empiezo?» | Medio |
| Autoconsumo con placas | «¿Encajan mis consumos con lo que producen mis placas?» | Largo |
| Simular una instalación solar | «¿Qué me aportaría poner placas?» | Largo |

### El recorrido completo, cuando todo esté hecho

1. La persona entra y elige qué tiene a mano: su factura, su archivo de consumos o nada.
2. Indica su tarifa: PVPC, precio fijo o tramos horarios.
3. Recibe un análisis: cuánto gasta, cuándo, cuánto le cuesta y qué parte cae en horas caras.
4. Pregunta «¿qué puedo cambiar para gastar menos?».
5. El asistente compara escenarios con esos datos (mover la lavadora, cambiar de
   tarifa…) y explica cada resultado con sus supuestos.
6. Si tiene placas, ve también cómo encaja su consumo con su producción.

La versión 1 cubre los pasos 1, 3 y una parte del 4 y del 5. Las demás se reparten
entre los alcances medio y largo.

---

## Alcance corto: versión 1, «terminado y publicado»

Cuando esto esté hecho, **el proyecto está terminado**. Lo que venga después es
ampliación, no obligación.

### Pasos, en orden

1. **Factura:** con los 3 números de la factura (kWh en punta, llano y valle), la
   web dice qué parte gastas en horas caras y cuánto ahorrarías pasando una
   parte a valle. Incluye formulario, cálculo en Python con pruebas y página de
   resultado.
2. **Horas baratas, completo:**
   - duración de 1 a 8 horas, no solo 2;
   - potencia del aparato (1 kW por defecto), para que el coste sea el del aparato y no una referencia;
   - **comparar** la mejor hora con la hora que elijas («si lo pones ahora te cuesta X; a las 3:00, Y»).
3. **Chat con dos herramientas:** horas baratas y factura; la IA elige cuál
   necesita. El examen (evals) pasa a unas 20 preguntas, incluidas algunas de
   varios turnos («¿y el 16?»).
4. **Límites antes de publicar:** tope de uso del chat por usuario y día, tiempo
   máximo y respuestas claras cuando algo esté fuera de alcance.
5. **Probar con personas:** 2 o 3 personas (familia o amigos) usan la web sin
   ayuda. Se apunta en qué se atascan y se arregla lo importante.
6. **Publicar en internet:**
   - configuración de producción (secretos, DEBUG, hosts, HTTPS);
   - elegir alojamiento y coste;
   - Gunicorn, PostgreSQL y caché compartida;
   - revisar las condiciones de uso y la atribución de los datos de Red Eléctrica;
   - comprobar que funciona desde fuera del ordenador.
7. **Portfolio:** README con capturas, enlace y decisiones principales.

### Está terminado cuando…

- [ ] Planificar, comparar costes, entender la factura y analizar el archivo funcionan de principio a fin en la web.
- [ ] Toda cifra sale de Python con pruebas, nunca de la IA.
- [ ] El chat saca al menos 18 de 20 en el examen (evals).
- [ ] Al menos 2 personas han usado la web sin ayuda.
- [ ] Aitor ha escrito el núcleo de IA: llamada, memoria, streaming, varias herramientas y evals.
- [ ] La web está publicada y el README sirve como pieza de portfolio.

### Tareas de oficio que se hacen por el camino

- Ramas `feature/...` y pull requests hacia `development`; de `development` a `main` para publicar.
- Proteger `main` y `development` en GitHub.
- `ruff` en CI y los detalles menores de `docs/revision-2026-11-20.md`.
- Pruebas de límites del horario (fuera de 0–24, invertido, fin a las 24).
- Revisar la antigüedad de los precios publicados, que no es lo mismo que la caducidad de la caché.
- Aitor explica con sus palabras el algoritmo del planificador (repaso).

---

## Alcance medio: versión 2, «un asistente que entiende tu caso»

Se empieza solo cuando la versión 1 esté terminada. El objetivo es completar el
recorrido: tus datos, tu tarifa y «¿qué puedo cambiar?».

1. **Archivo de la distribuidora:** aceptar el CSV tal cual lo descargas de la
   web de tu distribuidora o de Datadis, sin retocarlo. Admitir periodos más
   largos (un mes o un año) y no solo 7 días.
2. **«No tengo nada a mano»:** estimar con los aparatos que usas y a qué hora,
   con consumos típicos y los supuestos a la vista.
3. **Tu tarifa:** indicar si tienes PVPC, precio fijo o tramos horarios, con los
   precios de tu contrato. Todo el análisis usa esa tarifa.
4. **¿Qué tarifa me conviene?:** comparar tu consumo real con PVPC, precio fijo
   y tramos horarios, y explicar la diferencia y sus supuestos.
5. **«¿Qué puedo cambiar para gastar menos?»:** el chat consulta tu análisis,
   prueba escenarios (mover aparatos, cambiar de tarifa) con las herramientas y
   ordena las propuestas por ahorro. Se decide qué datos mínimos recibe la IA.
6. **RAG, dudas con fuentes oficiales:** la factura (término de potencia,
   peajes, impuestos) y el autoconsumo (compensación de excedentes), a partir de
   unos pocos documentos de IDAE, MITECO y CNMC. Respuestas con citas y fecha, y
   «no lo sé» si no hay información. Comparar búsqueda sencilla con embeddings y
   evaluarlo con su propio examen.
7. **Horarios reales de aparatos:** por ejemplo, «cargar el coche 3 horas antes
   de las 7», aunque cruce la medianoche.
8. **Fecha inteligente:** después de las 20:30 proponer mañana, que es cuando
   salen esos precios.
9. **Probar con personas otra vez,** ahora con sus propios datos.

---

## Alcance largo: ideas grandes, sin compromiso

Se decide una por una y solo si apetece. No hacen falta para dar el proyecto por bueno.

- **Autoconsumo con placas:** para quien ya las tiene, cruzar su consumo con su
  producción (autoconsumo, excedentes, energía de la red) en las mismas horas.
- **Simular una instalación solar:** estimar la producción con PVGIS (ubicación,
  potencia, orientación e inclinación) y compararla con tu consumo. Es una
  estimación con datos históricos, no una predicción del tiempo.
- **Potencia contratada:** calcular si te sobra potencia con tus datos de consumo.
- **Empresas:** tarifa 3.0TD con seis periodos.
- **Días con cambio de hora** (23 o 25 horas) en todos los cálculos.
- **Frameworks de IA:** comparar el SDK directo con LangChain y, si hace falta
  controlar varios pasos, LangGraph.
- **Frontal moderno:** React y Tailwind.
- **Historial guardado:** conversaciones, consumos y tarifa en la base de datos, cifrados.
- **Skills propias** si repetimos procedimientos a menudo.

---

## Ideas sueltas

(Aquí van las ideas nuevas mientras se trabaja. Se revisan al terminar cada alcance.)
