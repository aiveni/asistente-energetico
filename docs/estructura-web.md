# Estructura de la aplicación web

Estado: **pasos 1 y 1b implementados; pasos 2 a 6 pendientes.** Actualizado el
20-11-2026. Aitor aprueba las secciones; cada una puede llegar ahora o con su
hito. Se avanza por pasos (sección 10), con cambios del asistente cuando Aitor
los pide y commits únicamente cuando los autorice. La reorganización en `src/`
queda sin commit por petición de Aitor.

Este documento explica cómo pasar de una única plantilla a una aplicación web
con plantilla base, menú y varias secciones, sin cambiar la lógica del
planificador ni los servicios.

## 1. Estado actual

- Una sola vista, `energia.views.inicio`, en `/` (nombre de ruta `inicio`).
- `src/energia/templates/energia/inicio.html` extiende `templates/base.html`.
  La base contiene el HTML general e incluye `partials/_header.html`,
  `partials/_footer.html` y `partials/_messages.html`.
- Un único CSS, `src/energia/static/energia/estilos.css`, que mezcla estilos
  generales (variables, cabecera, pie) con los del planificador.
- `manage.py` sigue en la raíz del repositorio; `config/` y `energia/` están
  dentro de `src/`. Las 64 pruebas se descubren y pasan desde la raíz.

La extracción de la **plantilla base** y los **partials** reutilizables ya evita
copiar la cabecera y el pie al añadir páginas. Quedan el menú, las nuevas páginas
y la separación del CSS.

Los nombres nuevos de archivo se escribirán en inglés. Se conservan los módulos
existentes; los renombrados de `inicio.html` a `planner.html` y de `estilos.css`
a `planner.css` se harán en sus pasos, junto con sus referencias y pruebas.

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
| `src/config/` | Ajustes y rutas raíz. | Lógica. |
| `src/web/` | Portada y páginas generales (más adelante: "acerca de", privacidad). | Cálculos de energía. |
| `src/energia/` | Dominio: servicios (motor, precios y, en el hito 5, consumos) y sus páginas (planificador y consumos). | Llamadas al modelo de IA. |
| `src/asistente/` | Chat: vista, cliente del modelo, definición y registro de herramientas. | Cálculos propios: llama a `energia.servicios`. |
| `src/cuentas/` | Modelo de usuario propio y acceso. | Datos de energía. |

Se mantiene la decisión vigente de **una sola app de dominio** (`energia`). Los
consumos van dentro de `energia` (servicio futuro
`src/energia/servicios/consumption.py`, datos de prueba en
`src/energia/tests/data/consumption_example.csv`, como prevé el bloque 5).

Reglas que se conservan o se añaden:

1. Los servicios no importan Django (ya vigente).
2. Las vistas son finas: validan la entrada, llaman a los servicios y preparan
   el contexto de la plantilla.
3. El chat no calcula ni redacta cifras propias: **toda cifra sale de una
   herramienta Python probada**.
4. Cada app guarda sus plantillas en `src/app/templates/app/` y sus estáticos en
   `src/app/static/app/`. Lo común del sitio va en `templates/` (raíz) y, tras
   crear `web`, en `src/web/static/web/`.

## 4. Árbol de carpetas objetivo

```text
manage.py                    entrada de comandos desde la raíz
src/                         directorio de código; no es un paquete Python
    config/
        settings.py          BASE_DIR apunta a la raíz; DIRS y TEST_RUNNER
        urls.py              hoy incluye energia y admin; después las nuevas apps
        test_runner.py       descubrimiento de pruebas dentro de src/
        asgi.py
        wsgi.py
    energia/
        servicios/           módulos actuales; consumption.py en el hito 5
        views.py             planificador y, después, consumos
        urls.py              app_name = "energia" en el paso 2
        static/energia/planner.css       paso 3; hoy estilos.css
        templates/energia/planner.html  paso 2; hoy inicio.html
        templates/energia/consumption.html  paso 4
        tests/               pruebas actuales; data/consumption_example.csv en el bloque 5
    web/                     pendiente de crear, paso 2
        views.py             portada
        urls.py              app_name = "web"
        static/web/base.css  paso 3
        templates/web/home.html
        tests/test_pages.py
    asistente/               pendiente de crear, paso 4
        views.py
        urls.py              app_name = "asistente"
        templates/asistente/chat.html
        tests/
    cuentas/                 pendiente de crear, paso 6
        models.py            Usuario(AbstractUser)
        admin.py
        tests/
templates/                   plantillas compartidas del sitio
    base.html
    partials/
        _header.html
        _footer.html
        _messages.html
    404.html                 paso 5
    500.html                 paso 5
    registration/            paso 6
        login.html
docs/
_local/TASKS.md               seguimiento local, excluido de Git
pyproject.toml
uv.lock
.env                         configuración local, excluida de Git
```

En `src/config/settings.py`, `BASE_DIR = Path(__file__).resolve().parents[2]`
apunta a la raíz del repositorio. `TEMPLATES[0]["DIRS"]` utiliza
`[BASE_DIR / "templates"]`. `.env`, SQLite y `staticfiles/` conservan sus rutas
en esa raíz.

`manage.py` añade `src/` a la ruta de importación antes de cargar Django.
Los paquetes siguen llamándose `config` y `energia`, sin prefijo `src.`.
No se crea `src/__init__.py` ni se añaden dependencias.

`TEST_RUNNER` usa `config.test_runner.DescubridorPruebas`: busca por defecto
dentro de `src/` y respeta las etiquetas explícitas. Evita que el descubrimiento
desde la raíz termine con cero pruebas tras mover las apps. Los comandos de
Django y de CI se siguen ejecutando desde la raíz:

```powershell
uv run python manage.py collectstatic --noinput
uv run python manage.py test
uv run python manage.py test energia.tests.test_motor
uv run python manage.py runserver
```

Para ejecutar los ejemplos de servicios como módulos, se usa su directorio de
código: `uv run --directory src python -m energia.servicios.motor`. Un servidor
WSGI o ASGI externo deberá incluir `src/` en su ruta de importación o arrancar
desde ese directorio; se concretará al preparar el despliegue.

## 5. Plantilla base y partials

Esqueleto de `templates/base.html`. El CSS actual se mantiene hasta el paso 3:

```django
{% load static %}
<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block titulo %}Asistente energético{% endblock %}</title>
    <meta name="description" content="{% block descripcion %}Asistente energético con cálculos y supuestos comprobables.{% endblock %}">
    <link rel="stylesheet" href="{% static 'energia/estilos.css' %}">
    {% block estilos %}{% endblock %}
</head>
<body>
    <a class="skip-link" href="#contenido">Ir al contenido</a>
    {% include "partials/_header.html" %}
    <main id="contenido" class="page-width">
        {% include "partials/_messages.html" %}
        {% block contenido %}{% endblock %}
    </main>
    {% include "partials/_footer.html" %}
    {% block scripts %}{% endblock %}
</body>
</html>
```

Cada página solo rellena los bloques. Tras separar el CSS en el paso 3, el
planificador utilizará este enlace específico, y la base usará `web/base.css`:

```django
{% extends "base.html" %}
{% load static %}
{% block titulo %}Planificador · Asistente energético{% endblock %}
{% block estilos %}<link rel="stylesheet" href="{% static 'energia/planner.css' %}">{% endblock %}
{% block contenido %}
    ... intro, formulario, resultado y "Cómo funciona" que hoy están en inicio.html ...
{% endblock %}
```

**Menú previsto con la página actual marcada** (`_header.html`). Se usa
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

Estos enlaces se incorporan cuando existan sus rutas, en los pasos 2 y 4.
Hasta entonces, la cabecera mantiene los enlaces actuales.

Notas sobre lo extraído de `inicio.html`:

- La etiqueta "PVPC · España peninsular" de la cabecera actual es propia del
  planificador: al crear el menú del paso 2 pasará a su página. La primera
  extracción ha conservado su posición para mantener la presentación actual.
- El enlace para saltar al contenido ya apunta a `#contenido`, que existe en
  la base de todas las páginas.
- `_messages.html` muestra los mensajes de `django.contrib.messages`, que ya
  están activos en `INSTALLED_APPS` y en los procesadores de contexto.

## 6. CSS

| Archivo | Contenido (sale de `estilos.css`) |
| --- | --- |
| `src/web/static/web/base.css` | Variables `:root`, reinicio, `.page-width`, `.sr-only`, `.skip-link`, `:focus-visible`, cabecera, `.brand`, menú, pie, `.eyebrow`, `h1` y botones genéricos. |
| `src/energia/static/energia/planner.css` | `.intro`, `.workspace`, `.search-card`, campos del formulario, `.result-card`, `.prices-card`, `.empty-result` y `.how-it-works`. |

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

- Servicios, motor, caché y validaciones de `src/energia/servicios/`.
- El formulario GET del planificador y su comportamiento ante errores.
- CI: solo aumenta el número de pruebas.

## 10. Orden de implementación

Pasos pequeños, cada uno comprobable. Los commits requieren autorización
expresa; la migración del paso 1b permanece sin commit por petición de Aitor.

| Paso | Estado | Qué se hace | Cómo se comprueba |
| --- | --- | --- | --- |
| 1 | Hecho | `templates/base.html` y `partials`; `DIRS` en settings; el planificador extiende la base **sin cambiar de URL**. | Pasan las 64 pruebas; estructura HTML única y presentación revisada por Aitor. |
| 1b | Hecho, sin commit | `src/config/` y `src/energia/`; `manage.py` y plantillas comunes en raíz; rutas y descubrimiento de pruebas ajustados. | `check`, `collectstatic` y las 64 pruebas desde la raíz con DEBUG desactivado; una etiqueta explícita ejecuta las seis pruebas del motor. |
| 2 | Pendiente | App `web` con la portada en `/`; el planificador pasa a `/planificador/`; `app_name` en las URLs. | En `src/energia/tests/test_views.py` se cambian las llamadas `reverse("inicio")` por `reverse("energia:planificador")` y la plantilla esperada por `energia/planner.html`. Pruebas nuevas de la portada: 200, plantilla y enlaces del menú. |
| 3 | Pendiente | Separar el CSS (sección 6). | `collectstatic`, pruebas y revisión visual a 320 y 390 px. |
| 4 | Pendiente | Páginas preparadas `/consumos/` y `/asistente/` (crear la app `asistente`). | Pruebas de respuesta 200 y de `aria-current` en el menú. |
| 5 | Pendiente | `404.html` y `500.html`. La de 500 debe ser sencilla y no depender del contexto, porque Django la renderiza sin él. | Prueba: con DEBUG desactivado, una URL inexistente devuelve 404 con `404.html`. |
| 6 | Pendiente | App `cuentas`: modelo de usuario, login y logout (sección 8). | Pruebas de acceso, salida por POST y redirección de las páginas protegidas. |

Después vienen las funciones reales en sus páginas: el CSV del bloque 5 en
`/consumos/` y el chat del bloque 6 en `/asistente/`.

## 11. Documentación que actualizar al implementar

- README: URL del planificador (`/planificador/`), árbol de "Estructura" y
  recuento de pruebas.
- `docs/decisiones.md`: lo que cambie respecto a esta propuesta.
- `_local/TASKS.md`: casillas del bloque 4b.
