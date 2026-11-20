# Estructura de la aplicación web

Estado: **propuesta aprobada por Aitor el 20-11-2026, todavía sin implementar.**
Aitor aprueba las secciones; cada una puede llegar ahora o con su hito. La
implementación la hace Aitor por pasos (sección 10), con un commit por paso
cuando lo autorice.

Este documento explica cómo pasar de una única plantilla a una aplicación web
con plantilla base, menú y varias secciones, sin cambiar la lógica del
planificador ni los servicios.

## 1. Punto de partida

- Una sola vista, `energia.views.inicio`, en `/` (nombre de ruta `inicio`).
- Una plantilla completa, `energia/templates/energia/inicio.html`, que contiene
  todo: `<html>`, cabecera, formulario, resultado, "Cómo funciona" y pie.
- Un único CSS, `energia/static/energia/estilos.css`, que mezcla estilos
  generales (variables, cabecera, pie) con los del planificador.

Problema: para añadir otra página habría que copiar la cabecera, el pie y el CSS.
La solución estándar de Django es una **plantilla base** que todas las páginas
extienden (`{% extends %}`) y unos **parciales** reutilizables (`{% include %}`).

## 2. Mapa del sitio

| Sección | URL | Nombre de ruta | App | Contenido | Cuándo |
| --- | --- | --- | --- | --- | --- |
| Portada | `/` | `web:portada` | `web` | Qué es el asistente, qué herramientas tiene, enlaces y límites generales. | Ahora |
| Planificador | `/planificador/` | `energia:planificador` | `energia` | El planificador actual, sin cambios funcionales. | Ahora (se mueve de `/`) |
| Análisis de consumos | `/consumos/` | `energia:consumos` | `energia` | Primero, una página que explica qué hará y el CSV previsto. Después, la subida y el resumen del bloque 5. | Página ahora; función en el hito 5 |
| Asistente | `/asistente/` | `asistente:chat` | `asistente` | Primero, una página explicativa. Después, el chat con function calling del bloque 6. | Página ahora; chat después |
| Cuentas | `/cuentas/login/`, `/cuentas/logout/` | `login`, `logout` | `cuentas` + `django.contrib.auth` | Entrar y salir. | Cuando haya datos por usuario; el modelo de usuario conviene crearlo antes (sección 8) |
| Administración | `/admin/` | — | Django | Ya existe. | Ya existe |
| Errores | — | — | `templates/` | Páginas `404.html` y `500.html` propias. | Ahora |

## 3. Aplicaciones y responsabilidades

| App | Responsabilidad | No debe contener |
| --- | --- | --- |
| `config/` | Ajustes y rutas raíz. | Lógica. |
| `web/` | Portada y páginas generales (más adelante: "acerca de", privacidad). | Cálculos de energía. |
| `energia/` | Dominio: servicios (motor, precios y, en el hito 5, consumos) y sus páginas (planificador y consumos). | Llamadas al modelo de IA. |
| `asistente/` | Chat: vista, cliente del modelo, definición y registro de herramientas. | Cálculos propios: llama a `energia.servicios`. |
| `cuentas/` | Modelo de usuario propio y acceso. | Datos de energía. |

Se mantiene la decisión vigente de **una sola app de dominio** (`energia`). Los
consumos van dentro de `energia` (servicio `energia/servicios/consumos.py`,
datos de prueba en `energia/tests/datos/`, como ya prevé el bloque 5).

Reglas que se conservan o se añaden:

1. Los servicios no importan Django (ya vigente).
2. Las vistas son finas: validan la entrada, llaman a los servicios y preparan
   el contexto de la plantilla.
3. El chat no calcula ni redacta cifras propias: **toda cifra sale de una
   herramienta Python probada**.
4. Cada app guarda sus plantillas en `app/templates/app/` y sus estáticos en
   `app/static/app/`. Lo común del sitio va en `templates/` (raíz) y en
   `web/static/web/`.

## 4. Árbol de carpetas objetivo

```text
config/
    settings.py              + DIRS de plantillas, nuevas apps, AUTH_USER_MODEL, LOGIN_*
    urls.py                  incluye web, energia, asistente, cuentas y admin
templates/                   plantillas compartidas del sitio
    base.html
    parciales/
        _cabecera.html
        _pie.html
        _mensajes.html
    404.html
    500.html
    registration/
        login.html
web/
    views.py                 portada
    urls.py                  app_name = "web"
    static/web/base.css      estilos comunes
    templates/web/portada.html
    tests/test_paginas.py
energia/
    servicios/               sin cambios; consumos.py en el hito 5
    views.py                 planificador (la vista actual) y consumos
    urls.py                  app_name = "energia"
    static/energia/planificador.css
    templates/energia/planificador.html
    templates/energia/consumos.html
    tests/                   pruebas actuales + datos/consumos_ejemplo.csv (bloque 5)
asistente/
    views.py
    urls.py                  app_name = "asistente"
    templates/asistente/chat.html
    tests/
cuentas/
    models.py                Usuario(AbstractUser)
    admin.py
    tests/
```

En `config/settings.py`, `TEMPLATES[0]["DIRS"]` pasa de `[]` a
`[BASE_DIR / "templates"]` para que Django encuentre las plantillas comunes.

## 5. Plantilla base y parciales

Esqueleto orientativo de `templates/base.html`:

```django
{% load static %}
<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block titulo %}Asistente energético{% endblock %}</title>
    <meta name="description" content="{% block descripcion %}Asistente energético con cálculos y supuestos comprobables.{% endblock %}">
    <link rel="stylesheet" href="{% static 'web/base.css' %}">
    {% block estilos %}{% endblock %}
</head>
<body>
    <a class="skip-link" href="#contenido">Ir al contenido</a>
    {% include "parciales/_cabecera.html" %}
    <main id="contenido" class="page-width">
        {% include "parciales/_mensajes.html" %}
        {% block contenido %}{% endblock %}
    </main>
    {% include "parciales/_pie.html" %}
    {% block scripts %}{% endblock %}
</body>
</html>
```

Cada página solo rellena los bloques:

```django
{% extends "base.html" %}
{% load static %}
{% block titulo %}Planificador · Asistente energético{% endblock %}
{% block estilos %}<link rel="stylesheet" href="{% static 'energia/planificador.css' %}">{% endblock %}
{% block contenido %}
    ... intro, formulario, resultado y "Cómo funciona" que hoy están en inicio.html ...
{% endblock %}
```

**Menú con la página actual marcada** (`_cabecera.html`). Se usa
`request.resolver_match.view_name`, que vale por ejemplo `"energia:planificador"`:

```django
{% with actual=request.resolver_match.view_name %}
<nav aria-label="Principal">
    <a href="{% url 'energia:planificador' %}"{% if actual == "energia:planificador" %} aria-current="page"{% endif %}>Planificador</a>
    <a href="{% url 'energia:consumos' %}"{% if actual == "energia:consumos" %} aria-current="page"{% endif %}>Consumos</a>
    <a href="{% url 'asistente:chat' %}"{% if actual == "asistente:chat" %} aria-current="page"{% endif %}>Asistente</a>
</nav>
{% endwith %}
```

Notas sobre lo que se mueve de `inicio.html`:

- La etiqueta "PVPC · España peninsular" de la cabecera actual es propia del
  planificador: pasa a su página, no a la cabecera común.
- El enlace para saltar al contenido pasa a apuntar a `#contenido`, que existe en
  todas las páginas, en lugar de a `#planificador`.
- `_mensajes.html` muestra los mensajes de `django.contrib.messages`, que ya
  están activos en `INSTALLED_APPS` y en los procesadores de contexto.

## 6. CSS

| Archivo | Contenido (sale de `estilos.css`) |
| --- | --- |
| `web/static/web/base.css` | Variables `:root`, reinicio, `.page-width`, `.sr-only`, `.skip-link`, `:focus-visible`, cabecera, `.brand`, menú, pie, `.eyebrow`, `h1` y botones genéricos. |
| `energia/static/energia/planificador.css` | `.intro`, `.workspace`, `.search-card`, campos del formulario, `.result-card`, `.prices-card`, `.empty-result` y `.how-it-works`. |

Con DEBUG desactivado (también en las pruebas y en CI), `{% static %}` lanza
`ValueError` si un CSS no está en el manifiesto. Por eso, tras crear un CSS nuevo,
hay que ejecutar `collectstatic` antes de las pruebas. CI ya lo hace. Es útil:
detecta enlaces a estáticos rotos.

## 7. Páginas preparadas (consumos y asistente)

Mientras su función no exista, estas páginas explican con honestidad qué harán:
estado "en desarrollo", qué datos pedirán y un enlace al planificador. **Sin
formularios falsos ni resultados de ejemplo presentados como reales.**

- **Consumos:** puede mostrar el formato previsto del bloque 5 (CSV UTF-8 con
  columnas `fecha_hora` y `consumo_kwh`). Cuando se implemente la subida: un
  formulario POST con `{% csrf_token %}`, `enctype="multipart/form-data"`,
  `forms.FileField` y `request.FILES`. También límites de tamaño y no guardar el
  archivo si no hace falta (ver el tratamiento mínimo en el bloque 5).
- **Asistente:** la primera versión del chat puede funcionar sin JavaScript. Un
  formulario POST envía el mensaje, la vista llama al modelo con las herramientas
  y la página muestra la conversación. El historial va en la sesión, o en la base
  de datos si hay login. El streaming queda para más adelante.

## 8. Cuentas de usuario

**Por qué crear el modelo de usuario ya:** Django recomienda definir un modelo de
usuario propio al empezar un proyecto, porque cambiar `AUTH_USER_MODEL` cuando ya
hay migraciones y datos es costoso. Hoy `db.sqlite3` está vacío y no hay
despliegue: es el momento más barato. Si ya se ha ejecutado `migrate`, basta con
borrar el `db.sqlite3` local (no contiene datos propios) antes del cambio.

Pasos:

1. Crear la app `cuentas` con `class Usuario(AbstractUser): pass` en `models.py`.
2. Añadir `AUTH_USER_MODEL = "cuentas.Usuario"` **antes** del primer
   `makemigrations`/`migrate` y registrar el modelo en el admin con `UserAdmin`.
3. Rutas: `path("cuentas/", include("django.contrib.auth.urls"))`. Ofrece
   `/cuentas/login/`, `/cuentas/logout/` y el cambio de contraseña. La plantilla
   de acceso es `templates/registration/login.html`.
4. Ajustes: `LOGIN_URL = "login"`, `LOGIN_REDIRECT_URL = "web:portada"` y
   `LOGOUT_REDIRECT_URL = "web:portada"`.
5. Salir: desde Django 5.0, `LogoutView` solo acepta POST. El botón de salir es
   un `<form method="post">` con `{% csrf_token %}`, no un enlace.
6. Sin registro público al principio: los usuarios se crean con
   `python manage.py createsuperuser` o desde `/admin/`.

Qué se protege con `@login_required`:

- El planificador sigue siendo público.
- `consumos` y `asistente` se protegen cuando guarden datos del usuario o hagan
  llamadas al modelo, que tienen coste. Mientras sean páginas explicativas,
  pueden ser públicas.

Pruebas: el login usa la base de datos, así que esas pruebas heredan de `TestCase`
en lugar de `SimpleTestCase` y pueden usar `self.client.force_login(usuario)`.

Despliegue: con usuarios hace falta una base de datos persistente en producción.
En Cloud Run el disco del contenedor no se conserva, así que SQLite no sirve allí
(por ejemplo, PostgreSQL). Se revisará al retomar la publicación.

## 9. Qué no cambia

- Servicios, motor, caché y validaciones de `energia/servicios/`.
- El formulario GET del planificador y su comportamiento ante errores.
- CI: solo aumenta el número de pruebas.

## 10. Orden de implementación

Pasos pequeños, cada uno comprobable y con su propio commit.

| Paso | Qué se hace | Cómo se comprueba |
| --- | --- | --- |
| 1 | `templates/base.html` y parciales; `DIRS` en settings; el planificador extiende la base **sin cambiar de URL**. | Pasan las 64 pruebas y la página se ve igual en escritorio y móvil. |
| 2 | App `web` con la portada en `/`; el planificador pasa a `/planificador/`; `app_name` en las URLs. | En `energia/tests/test_views.py` se cambian todas las llamadas `reverse("inicio")` por `reverse("energia:planificador")` y la plantilla esperada por `energia/planificador.html`. Pruebas nuevas de la portada: 200, plantilla y enlaces del menú. |
| 3 | Separar el CSS (sección 6). | `collectstatic`, pruebas y revisión visual a 320 y 390 px. |
| 4 | Páginas preparadas `/consumos/` y `/asistente/` (crear la app `asistente`). | Pruebas de respuesta 200 y de `aria-current` en el menú. |
| 5 | `404.html` y `500.html`. La de 500 debe ser sencilla y no depender del contexto, porque Django la renderiza sin él. | Prueba: con DEBUG desactivado, una URL inexistente devuelve 404 con `404.html`. |
| 6 | App `cuentas`: modelo de usuario, login y logout (sección 8). | Pruebas de acceso, salida por POST y redirección de las páginas protegidas. |

Después vienen las funciones reales en sus páginas: el CSV del bloque 5 en
`/consumos/` y el chat del bloque 6 en `/asistente/`.

## 11. Documentación que actualizar al implementar

- README: URL del planificador (`/planificador/`), árbol de "Estructura" y
  recuento de pruebas.
- `docs/decisiones.md`: lo que cambie respecto a esta propuesta.
- `_local/TASKS.md`: casillas del bloque 4b.
