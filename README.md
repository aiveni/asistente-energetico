# Asistente energético

Una web que te dice a qué hora sale más barato poner la lavadora, cuánto de tu
factura se va en horas caras y qué significa cada línea de esa factura. Está
pensada para hogares de la España peninsular con la tarifa regulada (PVPC), en
la que el precio de la luz cambia cada hora.

**Pruébala en https://aiveni.pythonanywhere.com/**

![Portada: lo más barato de hoy y una tira con el precio de cada hora](docs/img/home.jpg)

## Qué se puede hacer

- **Horas baratas.** Eliges el aparato, cuánto dura y entre qué horas puedes
  ponerlo. La web busca las horas seguidas más baratas con los precios de Red
  Eléctrica y te dice cuánto ahorras frente a la hora que tenías pensada.
- **Mi factura.** Copias los kWh de punta, llano y valle de tu factura y ves qué
  parte gastas en horas caras y cuánto ahorrarías pasando un 10, 20 o 30 % a
  valle.
- **Mis consumos.** Subes un CSV con tu consumo hora a hora (hasta una semana) y
  ves cuándo gastas más, cuánto te costó y qué pasaría si movieras una parte.
  Pide cuenta, pero el archivo no se guarda.
- **El chat.** Preguntas con tus palabras («¿cuándo pongo el lavavajillas esta
  noche?», «¿qué es el término de potencia?») y el asistente usa esas mismas
  calculadoras o busca en unos apuntes sacados de la CNMC y el BOE. También
  pide cuenta.

Horas baratas y Mi factura no piden cuenta ni guardan nada.

<p>
  <img src="docs/img/planner.jpg" width="49%" alt="Horas baratas: la franja recomendada y lo que ahorras frente a tu hora">
  <img src="docs/img/bill.jpg" width="49%" alt="Mi factura: qué parte de la energía gastas en punta, llano y valle">
</p>

## La regla principal: la IA no hace cuentas

Un modelo de lenguaje puede escribir «0,18 €» con toda seguridad y equivocarse.
Por eso aquí ninguna cifra sale del modelo. Los precios vienen de Red Eléctrica,
las cuentas se hacen en Python con `Decimal` y tienen pruebas, y el chat solo
decide qué calculadora usar y explica lo que le devuelve. Si le falta un dato,
como el día, el horario o la tarifa, lo pregunta en vez de suponerlo.

## Cómo funciona el chat

```mermaid
flowchart LR
    P[Tu pregunta] --> M[gpt-4o-mini]
    M -->|elige una herramienta| H1[buscar_franja_barata]
    M --> H2[revisar_factura]
    M --> H3[buscar_en_apuntes]
    H1 --> REE[(Precios de Red Eléctrica)]
    H2 --> REE
    H3 --> A[(15 apuntes con embeddings)]
    H1 & H2 & H3 -->|resultado en JSON| M
    M -->|respuesta por partes| R[Pantalla]
```

1. La pregunta llega a gpt-4o-mini (API Responses de OpenAI) junto con las
   instrucciones y los últimos 10 mensajes de la conversación.
2. El modelo elige una de las tres herramientas y rellena sus datos. Python los
   comprueba antes de usarlos: una fecha imposible o un horario al revés vuelven
   al modelo como error, no se calculan.
3. La herramienta devuelve un JSON, el modelo lo cuenta con palabras y la
   respuesta aparece en pantalla según se escribe (streaming).

Para las dudas hay 15 apuntes cortos escritos a partir de la CNMC, el BOE y el
Ministerio para la Transición Ecológica, cada uno con su fuente y la fecha en
que se revisó. Están convertidos en vectores con `text-embedding-3-small` y
guardados en un JSON. La búsqueda es híbrida y está hecha en Python, sin
librerías de RAG:

- **Por sentido:** la pregunta también se convierte en vector y se compara con
  cada apunte por similitud coseno.
- **Por palabras:** se puntúa cada apunte con BM25, la fórmula clásica de los
  buscadores, según las palabras de la pregunta que contiene.
- **Mezcla:** las dos listas se combinan por puestos (Reciprocal Rank Fusion) y
  el modelo recibe los 3 primeros. Un apunte que no se parece nada a la
  pregunta (coseno por debajo de 0,3) se descarta aunque comparta alguna
  palabra; si no queda ninguno, el chat dice que no lo sabe en lugar de
  inventar.

Para que el gasto no se dispare, cada usuario tiene 20 preguntas al día y cada
respuesta guarda en la base de datos los tokens que usó y lo que costó.

## Cómo sé que funciona

- **Pruebas automáticas** de los cálculos, los formularios, las vistas y el
  chat. Ninguna usa internet: las respuestas de Red Eléctrica y de OpenAI se
  simulan. GitHub Actions las pasa con Python 3.13 y 3.15 cada vez que se sube
  algo a `development` o `main`.
- **Un examen para el chat** (`evals/`): 31 preguntas con precios ficticios
  fijos. Comprueba qué herramienta elige el modelo, con qué datos y si la
  respuesta trae las cifras correctas. Con gpt-4o-mini saca 30 de 31, y cada
  pasada cuesta unos 5 céntimos. Cómo se llegó ahí (empezó en 24) está en
  [docs/decisiones.md](docs/decisiones.md).

## Cosas que aprendí por el camino

- Casi todos los fallos del chat se arreglaban cambiando texto (las
  instrucciones o la descripción de una herramienta), no código. Ver qué
  herramienta llamó el modelo y con qué datos ayuda más que la nota final.
- gpt-4o-mini no contestaba igual dos veces: el mismo examen dio 28 en una
  pasada y 26 en la siguiente. La API usa temperatura 1 si no le dices nada;
  con 0 el modelo es más estable (no más listo).
- Los embeddings no lo entienden todo. «¿Por qué me cobran si no he estado en
  casa?» no encontraba el apunte del término de potencia, ni «ayudas para pagar
  la luz» el del bono social. Añadir la búsqueda por palabras subió el examen
  de 27 a 30 de 31. A veces el fallo era del apunte: el del bono social no
  decía en ningún sitio que es una ayuda para pagar la luz.
- La API de Red Eléctrica dice que admite 744 horas por petición, pero rechaza
  cualquier bloque que llegue a un mes. Las facturas largas se piden en trozos.

## Ejecutarlo en tu ordenador

Hace falta Python 3.12 o superior y [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env
```

En `.env` pon `DJANGO_DEBUG=true`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1` y
una clave propia en `DJANGO_SECRET_KEY`, que puedes generar con
`uv run python -c "import secrets; print(secrets.token_urlsafe(50))"`. El chat
necesita además `OPENAI_API_KEY`; sin ella avisa y el resto de la web funciona
igual.

```bash
uv run python manage.py migrate
uv run python manage.py createsuperuser   # una cuenta para usar el chat
uv run python manage.py runserver
```

La web queda en http://127.0.0.1:8000/.

Pruebas y examen del chat:

```bash
uv run python manage.py collectstatic --noinput
uv run python manage.py test
uv run python evals/ejecutar.py           # las 31 preguntas; pide confirmación porque cuesta dinero
uv run python evals/ejecutar.py rag       # solo un grupo: rag, horas o factura
uv run python evals/ejecutar.py rag_averia   # solo una pregunta, por su id
```

## Cómo está organizado

```
src/
  energia/      precios de Red Eléctrica, horas baratas, factura y consumos
    servicios/  los cálculos, en Python sin Django, para probarlos aparte
  asistente/    chat, herramientas, apuntes (RAG) y control de gasto
  web/          portada
  cuentas/      usuarios y acceso
evals/          examen del chat con el modelo real
docs/           decisiones, alcance, despliegue y el manual completo
```

Está hecho con Python, Django 6.1, la API de OpenAI (`gpt-4o-mini` y
`text-embedding-3-small`), httpx para pedir los precios, WhiteNoise para los
archivos estáticos y SQLite. Está publicado gratis en PythonAnywhere.

## Más detalle

- [docs/manual.md](docs/manual.md): cada parte paso a paso, con ejemplos desde
  la terminal.
- [docs/decisiones.md](docs/decisiones.md): por qué se hizo cada cosa así.
- [docs/alcance.md](docs/alcance.md): qué falta y en qué orden.
- [docs/despliegue.md](docs/despliegue.md): cómo se publicó y cómo se actualiza.

## Datos y límites

Los precios son el PVPC peninsular de Red Eléctrica (REData), usados con fines
informativos y no comerciales, citando la fuente y la fecha de actualización en
cada página. Las cifras son solo de energía: no incluyen la potencia, los
impuestos ni el alquiler del contador, así que no equivalen a una factura
completa. Tampoco es asesoramiento: sirve para hacerse una idea.

Es un proyecto personal para aprender a construir aplicaciones con IA. Para la
interfaz, las pruebas y la documentación he trabajado con asistentes de código
(Claude Code y Codex); las reglas que siguen están en [AGENTS.md](AGENTS.md).
