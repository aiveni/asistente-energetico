# Alcance del proyecto

Definido con Aitor el 09-12-2026. Este documento manda: dice qué falta, en qué
orden y cuándo paramos. Las tareas pequeñas del día a día siguen en
`_local/TASKS.md`.

**Para qué es:** una web que ayuda a pagar menos luz con tarifa por horas (PVPC)
y, a la vez, el proyecto donde Aitor aprende a escribir el núcleo de una IA
(llamada al modelo, memoria, streaming, herramientas, evals y RAG).

**Regla para no perderse:** una idea nueva va a «Ideas sueltas», al final. Solo
entra en el alcance si Aitor decide cambiarla por otra cosa de la lista.

---

## Alcance corto: versión 1, «terminado y publicado»

Cuando esto esté hecho, **el proyecto está terminado**. Lo que venga después es
ampliación, no obligación.

### Casos de uso

| # | El usuario quiere… | Qué hace la web | Estado |
|---|---|---|---|
| 1 | «¿Cuándo enciendo la lavadora?» | Día, horario y **cuántas horas** dura el aparato → cuándo es más barato. | Hecho para 2 h; falta elegir la duración |
| 2 | «¿Gasto mucho en horas caras?» | Los 3 números de la **factura** (kWh en punta, llano y valle) → qué parte gastas en horas caras y cuánto ahorrarías pasándola a valle. | Por hacer |
| 3 | «¿Cuánto me costó y qué pasa si cambio hábitos?» | Subir el CSV hora a hora → coste y simulación de un cambio. | Hecho (con el formato propio) |
| 4 | «Lo pregunto con mis palabras» | El chat usa las herramientas de los casos 1 y 2 y elige cuál necesita. | A medias: solo usa la 1 |

### Pasos, en orden

1. **Factura** (caso 2): formulario, cálculo en Python con pruebas y página de resultado.
2. **Duración** (caso 1): el motor busca la franja de N horas (1 a 8), no solo 2.
   Se adaptan formulario y herramienta del chat.
3. **Chat con dos herramientas** (caso 4): añadir la de la factura. El examen
   (evals) pasa a unas 20 preguntas, incluidas algunas de varios turnos («¿y
   el 16?»).
4. **Límites antes de publicar:** tope de uso del chat por usuario y día,
   tiempo máximo y respuestas claras fuera de alcance.
5. **Publicar en internet:**
   - configuración de producción (secretos, DEBUG, hosts, HTTPS);
   - elegir alojamiento y coste;
   - Gunicorn, PostgreSQL y caché compartida;
   - revisar las condiciones de uso y la atribución de los datos de Red Eléctrica;
   - comprobar que funciona desde fuera del ordenador.
6. **Portfolio:** README con capturas, enlace y decisiones principales.

### Está terminado cuando…

- [ ] Los casos 1 a 4 funcionan de principio a fin en la web.
- [ ] Toda cifra sale de Python con pruebas, nunca de la IA.
- [ ] El chat saca al menos 18 de 20 en el examen (evals).
- [ ] Aitor ha escrito el núcleo de IA: llamada, memoria, streaming, varias herramientas y evals.
- [ ] La web está publicada y el README sirve como pieza de portfolio.

### Tareas de oficio que se hacen por el camino

- Ramas `feature/...` y pull requests hacia `development`; de `development` a `main` para publicar.
- Proteger `main` y `development` en GitHub.
- `ruff` en CI y los detalles menores de `docs/revision-2026-11-20.md`.
- Pruebas de límites del horario (fuera de 0–24, invertido, fin a las 24).
- Aitor explica con sus palabras el algoritmo del planificador (repaso).

---

## Alcance medio: versión 2, «más útil»

Se empieza solo cuando la versión 1 esté terminada.

1. **Archivo de la distribuidora:** aceptar el CSV tal cual lo descargas de la
   web de tu distribuidora o de Datadis, sin retocarlo.
2. **«Nada a mano»:** estimar con los aparatos que usas y a qué hora, con
   consumos típicos y los supuestos a la vista.
3. **Chat sobre tus consumos:** herramienta para preguntar por el resumen y por
   los escenarios del caso 3; decidir qué datos mínimos recibe la IA.
4. **RAG, dudas de la factura:** «¿qué es el término de potencia?», respondido
   a partir de unos pocos documentos oficiales (IDAE, MITECO, CNMC), con citas,
   fecha y «no lo sé» cuando no haya información. Comparar búsqueda sencilla con
   embeddings y evaluarlo.
5. **Horarios reales de aparatos:** por ejemplo, «cargar el coche 3 horas antes
   de las 7», cruzando la medianoche; también comparar el coste de dos horarios
   para el mismo aparato.
6. **Fecha inteligente:** después de las 20:30 proponer mañana, que es cuando
   salen esos precios.

---

## Alcance largo: ideas grandes, sin compromiso

Se decide una por una y solo si apetece. No hacen falta para dar el proyecto por bueno.

- **Potencia contratada:** calcular si te sobra potencia con tus datos de consumo.
- **Autoconsumo y placas solares:** estimar producción con PVGIS y compararla
  con tu consumo (autoconsumo, excedentes, compensación).
- **Empresas:** tarifa 3.0TD con seis periodos.
- **Días con cambio de hora** (23 o 25 horas) en todos los cálculos.
- **Frameworks de IA:** comparar el SDK directo con LangChain y, si hace falta
  controlar varios pasos, LangGraph.
- **Frontal moderno:** React y Tailwind.
- **Historial guardado:** conversaciones y consumos en la base de datos, cifrados.
- **Skills propias** si repetimos procedimientos a menudo.

---

## Ideas sueltas

(Aquí van las ideas nuevas mientras se trabaja. Se revisan al terminar cada alcance.)
