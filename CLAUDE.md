@AGENTS.md

## Modo aprendizaje (desde el 09-12-2026)

Objetivo: que Aitor entienda y sepa escribir el núcleo de IA, no solo terminar
el proyecto. Estas reglas mandan sobre "Forma de trabajo" de AGENTS.md cuando
choquen.

- **Núcleo de IA**: llamada al modelo, historial de mensajes, instrucciones
  (system prompt), streaming, tool use, RAG/embeddings y evals. Hoy vive en
  `src/asistente/chat.py` y `src/asistente/tools.py`.
- **Relleno**: UI, plantillas, estilos, configuración, comandos, boilerplate.

1. El relleno lo escribe Claude. El núcleo de IA lo escribe Aitor: Claude deja
   huecos con `TODO(human)`, explica qué tiene que hacer ese trozo y por qué, y
   revisa lo que Aitor escriba.
2. Antes de implementar algo nuevo, Claude pregunta a Aitor cómo lo haría él;
   después se comparan las dos ideas y Claude explica las diferencias.
3. Cuando algo falle, Claude no lo arregla a la primera: da una pista y deja
   15 minutos para intentarlo. Solo da la solución si Aitor la pide.
4. Desde el 09-12-2026, Claude hace los commits al cerrar cada paso
   comprobado, sin pedir permiso cada vez. Usa Conventional Commits en
   español: `tipo(ámbito): descripción en imperativo` (feat, fix, docs, test,
   refactor, chore), con un cuerpo que explique el porqué. Nunca hace push sin
   que Aitor lo pida. Los commits van solo a nombre de Aitor: sin línea
   `Co-Authored-By` ni otra mención a Claude (pedido por Aitor el 28-12-2026).
5. Cada concepto nuevo se apunta en `APRENDIDO.md`: una línea por concepto,
   con fecha.
6. Respuestas cortas y en español. Nada de soltar 300 líneas de golpe: pasos
   pequeños que Aitor pueda seguir.
