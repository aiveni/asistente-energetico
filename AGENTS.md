# Instrucciones para asistentes de IA

Asistente energético: proyecto personal de aprendizaje y portfolio con Python
3.12+ y Django 6.1. Codex lee este archivo directamente y Claude Code lo lee a
través de `CLAUDE.md`. Las reglas son las mismas para los dos.

## Forma de trabajo

- Aitor escribe el código y avanza paso a paso. Explica el porqué de cada paso.
- No modifiques archivos salvo que Aitor lo pida expresamente.
- No crees commits ni hagas push sin autorización expresa de Aitor.
- Una tarea cada vez. Marca `[x]` en TASKS solo cuando el resultado esté comprobado.
- Varios asistentes editan los mismos archivos. Relee cada archivo justo antes de
  editarlo, cambia solo la parte necesaria y nunca lo reescribas entero desde
  una copia anterior.
- No muestres ni copies los valores de `.env`.

## Dónde está cada cosa

- `_local/TASKS.md`: tareas y registro de avances. Está excluido de Git: no lo
  añadas a commits.
- `docs/alcance.md`: qué falta, en qué orden y cuándo se da por terminado
  (alcance corto, medio y largo). Manda sobre cualquier otra lista de pendientes.
- `docs/decisiones.md`: decisiones tomadas y sus motivos.
- `docs/estructura-web.md`: bloque 4b completo, incluidas cuentas; el siguiente hito es el análisis de CSV.
- `docs/revision-2026-11-20.md`: revisión del proyecto y recomendaciones.
- `README.md`: qué hace el proyecto, cómo prepararlo y cómo arrancarlo.
- `docs/manual.md`: el detalle de cada parte, con ejemplos desde la terminal.

## Reglas de arquitectura

- `src/energia/servicios/` no importa Django ni hace peticiones HTTP al importarse.
- Las vistas son finas: validan la entrada, llaman a los servicios y preparan el
  contexto.
- Precios y costes con `Decimal`. Horas en Europe/Madrid. Unidades explícitas
  (€/kWh, kWh).
- El chat, cuando exista, no calcula: toda cifra sale de una herramienta Python
  probada.
- No añadas dependencias sin acordarlo. Se gestionan con uv (`pyproject.toml` y
  `uv.lock`).

## Comandos

```powershell
uv sync
uv run python manage.py collectstatic --noinput
uv run python manage.py test
uv run python manage.py runserver
```

Con DEBUG desactivado (como en CI), las pruebas necesitan `collectstatic` antes.
`manage.py` sigue en la raíz e incorpora `src/` a la ruta de importación.
Los ejemplos de módulos se ejecutan con `uv run --directory src python -m ...`.

## Estilo

- Nombres de archivos nuevos en inglés: `partials`, `_header.html`, `test_runner.py`.
  Los módulos existentes conservan sus nombres durante esta reorganización.
- Identificadores propios, docstrings, mensajes y documentación en español.
- Docstrings en módulos, clases y funciones.
- Las pruebas no usan la red: simula `httpx`. Cada cambio de comportamiento
  lleva su prueba.
- Mensajes de commit en español y en imperativo, describiendo el avance (por
  ejemplo: "Preparar archivos estáticos con WhiteNoise").

## Al cerrar un paso

1. Comprueba que `collectstatic` y las pruebas pasan.
2. En `_local/TASKS.md`, marca la casilla y añade una entrada al registro de avances.
3. Actualiza README y `docs/decisiones.md` si cambia el uso o una decisión.
4. Propón el mensaje de commit y espera la autorización de Aitor.
