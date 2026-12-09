# Estructura de la aplicación web

Estado: **bloque 4b completado: pasos 1, 1b, 2, 3, 4, 5 y 6 implementados y
comprobados.** El recorrido local del bloque 5 está comprobado por Aitor:
CSV, análisis, coste PVPC y comparación. Integración en CI pendiente.
Actualizado el 09-12-2026.
Aitor aprueba las secciones; cada una puede llegar ahora o con su
hito. Se avanza por pasos (sección 10), con cambios del asistente cuando Aitor
los pide y commits únicamente cuando los autorice. La reorganización en `src/`
está guardada en el commit `e445e7c`, el paso 2 en `be1044d` y el paso 3 en
`b86a72e`, el paso 4 en `f444c97` y el paso 5 en `a5105b7`.

Este documento explica cómo pasar de una única plantilla a una aplicación web
con plantilla base, menú y varias secciones, sin cambiar la lógica del
planificador ni los servicios.

## 1. Estado actual

- La portada usa `web.views.portada`, en `/` (`web:portada`), con la plantilla
  `src/web/templates/web/home.html`.
- El planificador usa `energia.views.planificador`, en `/planificador/`
  (`energia:planificador`), con `src/energia/templates/energia/planner.html`.
- Consumos usa `energia.views.consumos`, en `/consumos/` (`energia:consumos`),
  con `src/energia/templates/energia/consumption.html`.
- Asistente usa `asistente.views.chat`, en `/asistente/` (`asistente:chat`),
  con `src/asistente/templates/asistente/chat.html`. Su app está registrada con
  `asistente.apps.ConfiguracionAsistente`.
- Las cuatro páginas extienden `templates/base.html`. La base contiene el HTML
  general e incluye `partials/_header.html`,
  `partials/_footer.html` y `partials/_messages.html`.
- El menú común enlaza Inicio, Planificador, Consumos y Asistente, con
  `aria-current="page"` en la sección actual. La portada también enlaza las
  páginas preparadas. La etiqueta PVPC y «Cómo funciona» están en el planificador.
- Las acciones de cuenta están fuera del menú principal: «Entrar» para visitas
  anónimas y nombre de usuario más un formulario POST «Salir» para sesiones
  autenticadas. Las cuatro secciones siguen siendo públicas en ambos estados.
- `src/web/static/web/base.css` contiene los estilos comunes (variables,
  cabecera, menú y pie); `src/energia/static/energia/planner.css`, los propios
  del planificador. El archivo original `estilos.css` se ha eliminado.
  `src/web/static/web/home.css` contiene los estilos propios de la portada.
  `src/web/static/web/info.css` se comparte entre Consumos y Asistente.
- Consumos recibe CSV UTF-8 de hasta 64 KiB y 168 horas reales, con sesión y
  CSRF para subir, y muestra total, cobertura, máximo y tablas horarias/diarias.
  Una opción permite estimar el coste con PVPC peninsular y conserva el resumen
  si falla la consulta. `consumption_prices.py` coordina caché y motor de coste.
  Tras estimar el coste, un formulario permite elegir un desplazamiento entre
  dos horas. `scenario_context.py` conserva la consulta firmada en la página
  durante 15 minutos, sin historial en el servidor y con los mismos precios.
  Conserva su GET público y añade `energia/consumption.css` a `web/info.css`.
  Asistente mantiene «En desarrollo»; todavía no hay chat ni llamadas a IA.
- Las páginas de error están en `templates/404.html` y `templates/500.html`.
  La 404 reutiliza la base y `web/errors.css`; la 500 es HTML autónomo con
  estilos incluidos, para responder aunque falle el contexto de la aplicación.
  Las gestionan los handlers predeterminados de Django con DEBUG desactivado.
- La app `cuentas` define `Usuario(AbstractUser)`, registrado con `UserAdmin`.
  `/cuentas/login/` y `/cuentas/logout/` usan las vistas de Django; el acceso
  utiliza `templates/registration/login.html` y `cuentas/accounts.css`.
  Las migraciones ya están aplicadas sobre SQLite, sin borrar la base ni crear
  usuarios reales. No hay registro público.
- `manage.py` sigue en la raíz del repositorio; `config/`, `energia/`, `web/`,
  `asistente/` y `cuentas/` están dentro de `src/`. Las pruebas se descubren
  y pasan desde la raíz, incluida la subida y el resumen del bloque 5.

La extracción de la **plantilla base** y los **partials** reutilizables ya evita
copiar la cabecera y el pie al añadir páginas. El menú, la portada y la URL
propia del planificador, la separación del CSS y las páginas informativas de
consumos y asistente, las páginas de error y las cuentas ya están implementados.
El recorrido local del bloque 5 queda comprobado el 09-12-2026;
la muestra CSV ya se puede analizar desde la web. Después llegará el chat.

Los nombres nuevos de archivo se escribirán en inglés. Se conservan los módulos
existentes. La plantilla del planificador se llama `planner.html` y los estilos
se han separado en `base.css` y `planner.css`, con sus referencias actualizadas.

## 2. Mapa del sitio

| Sección | URL | Nombre de ruta | App | Contenido | Cuándo |
| --- | --- | --- | --- | --- | --- |
| Portada | `/` | `web:portada` | `web` | Qué es el asistente, qué herramientas tiene, enlaces y límites generales. | Implementada |
| Planificador | `/planificador/` | `energia:planificador` | `energia` | El planificador actual, sin cambios funcionales. | Implementado en su URL propia |
| Análisis de consumos | `/consumos/` | `energia:consumos` | `energia` | GET público, subida con sesión, resumen, desglose, coste PVPC y comparación de un desplazamiento. | Recorrido local comprobado por Aitor; CI pendiente |
| Asistente | `/asistente/` | `asistente:chat` | `asistente` | Página «En desarrollo» con preguntas previstas, criterios de respuesta y enlace al planificador. | Página implementada; chat real en el bloque 6 |
| Cuentas | `/cuentas/login/`, `/cuentas/logout/` | `login`, `logout` (globales) | `cuentas` + `django.contrib.auth` | Acceso y salida por POST, sin registro público. | Implementadas y comprobadas |
| Administración | `/admin/` | — | Django | Ya existe. | Ya existe |
| Errores | Según la petición fallida; sin ruta pública propia | — | `templates/` | `404.html` con base común y `500.html` autónoma; handlers predeterminados con DEBUG desactivado. | Implementadas y comprobadas |

## 3. Aplicaciones y responsabilidades

| App | Responsabilidad | No debe contener |
| --- | --- | --- |
| `src/config/` | Ajustes y rutas raíz. | Lógica. |
| `src/web/` | Portada y páginas generales (más adelante: "acerca de", privacidad). | Cálculos de energía. |
| `src/energia/` | Dominio: servicios (motor, precios y, en el hito 5, consumos) y sus páginas (planificador y consumos). | Llamadas al modelo de IA. |
| `src/asistente/` | Hoy, página informativa; después, vista de chat, cliente del modelo, definición y registro de herramientas. | Cálculos propios: llama a `energia.servicios`. |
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
   `src/app/static/app/`. Lo común del sitio va en `templates/` (raíz) y en
   `src/web/static/web/base.css`.

## 4. Árbol de carpetas objetivo

```text
manage.py                    entrada de comandos desde la raíz
src/                         directorio de código; no es un paquete Python
    config/
        settings.py          BASE_DIR, DIRS, TEST_RUNNER, AUTH_USER_MODEL y LOGIN_*
        urls.py              incluye cuentas, web, energia, asistente y admin
        test_runner.py       descubrimiento de pruebas dentro de src/
        asgi.py
        wsgi.py
    energia/
        servicios/           módulos actuales; consumption.py en el hito 5
        views.py             planificador y página informativa de consumos
        urls.py              app_name = "energia"; /planificador/ y /consumos/
        static/energia/planner.css       estilos propios del planificador
        templates/energia/planner.html  plantilla actual del planificador
        templates/energia/consumption.html  página informativa ya implementada
        tests/               pruebas actuales; data/consumption_example.csv en el bloque 5
    web/                     portada implementada en el paso 2
        apps.py
        views.py             portada
        urls.py              app_name = "web"
        static/web/base.css  estilos comunes del sitio
        static/web/home.css  estilos propios de la portada, ya implementados
        static/web/info.css  estilos compartidos de las páginas informativas
        static/web/errors.css  estilos de la página 404
        templates/web/home.html
        tests/test_pages.py
        tests/test_error_pages.py  tres pruebas de 404 y 500
    asistente/               página informativa implementada en el paso 4
        apps.py              ConfiguracionAsistente
        views.py             chat: muestra el alcance previsto
        urls.py              app_name = "asistente"; ruta /asistente/
        templates/asistente/chat.html  sin formulario ni conexión a un modelo
    cuentas/                 acceso implementado en el paso 6
        apps.py              ConfiguracionCuentas
        models.py            Usuario(AbstractUser)
        admin.py             AdministracionUsuario(UserAdmin)
        urls.py              LoginView y LogoutView; nombres login y logout
        migrations/0001_initial.py  ya aplicada
        static/cuentas/accounts.css  estilos del formulario de acceso
        tests/test_auth.py   12 pruebas de autenticación y páginas públicas
templates/                   plantillas compartidas del sitio
    base.html
    partials/
        _header.html
        _footer.html
        _messages.html
    404.html                 implementada; extiende base.html y carga web/errors.css
    500.html                 implementada; HTML autónomo y estilos incluidos
    registration/
        login.html           formulario POST de acceso, ya implementado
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
Los paquetes se importan como `config`, `energia`, `web`, `asistente` y `cuentas`,
sin prefijo `src.`.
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

Esqueleto de `templates/base.html`, que carga los estilos comunes del sitio:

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

Cada página rellena los bloques y añade únicamente sus estilos propios. El
planificador ya utiliza este enlace específico:

```django
{% extends "base.html" %}
{% load static %}
{% block titulo %}Planificador · Asistente energético{% endblock %}
{% block estilos %}<link rel="stylesheet" href="{% static 'energia/planner.css' %}">{% endblock %}
{% block contenido %}
    ... contexto PVPC, intro, formulario, resultado y "Cómo funciona" de planner.html ...
{% endblock %}
```

**Menú actual con la página marcada** (`_header.html`). Se usa
`request.resolver_match.view_name`, que vale por ejemplo `"energia:planificador"`:

```django
{% with actual=request.resolver_match.view_name %}
<nav class="site-nav" aria-label="Principal">
    <a href="{% url 'web:portada' %}"{% if actual == "web:portada" %} aria-current="page"{% endif %}>Inicio</a>
    <a href="{% url 'energia:planificador' %}"{% if actual == "energia:planificador" %} aria-current="page"{% endif %}>Planificador</a>
    <a href="{% url 'energia:consumos' %}"{% if actual == "energia:consumos" %} aria-current="page"{% endif %}>Consumos</a>
    <a href="{% url 'asistente:chat' %}"{% if actual == "asistente:chat" %} aria-current="page"{% endif %}>Asistente</a>
</nav>
{% endwith %}
<div class="account-actions">
    {% if user.is_authenticated %}
        <span class="account-user">{{ user.get_username }}</span>
        <form class="account-logout" method="post" action="{% url 'logout' %}">
            {% csrf_token %}
            <button class="account-button" type="submit">Salir</button>
        </form>
    {% else %}
        <a class="account-button" href="{% url 'login' %}"{% if request.resolver_match.view_name == "login" %} aria-current="page"{% endif %}>Entrar</a>
    {% endif %}
</div>
```

Las cuatro rutas ya existen. La marca del sitio enlaza a `web:portada` y cada
sección marca únicamente su propio enlace como página actual. Las acciones de
cuenta son hermanas de `<nav>`, no una quinta sección del menú principal.

Notas sobre la separación de responsabilidades:

- La etiqueta "PVPC · España peninsular" y el enlace «Cómo funciona» están
  dentro del contenido de `planner.html`, fuera de la cabecera común.
- El enlace para saltar al contenido ya apunta a `#contenido`, que existe en
  la base de todas las páginas.
- `_messages.html` muestra los mensajes de `django.contrib.messages`, que ya
  están activos en `INSTALLED_APPS` y en los procesadores de contexto.

### Páginas de error

Con DEBUG desactivado, los handlers predeterminados de Django utilizan las
plantillas `404.html` y `500.html` de la raíz de `templates/`. No se han definido
handlers propios ni una ruta pública para provocar errores.

- `404.html` extiende `base.html`, carga `web/errors.css` y ofrece enlaces a
  Inicio y Planificador. Una dirección que no coincide con las rutas del sitio
  produce esta respuesta 404.
- `500.html` no extiende la base: es un documento HTML autónomo, con estilos
  incluidos y un enlace literal a `/`. No utiliza variables, procesadores de
  contexto, `{% static %}`, `{% url %}` ni includes. Así puede mostrarse aunque
  falle la preparación del contexto. No expone la excepción interna.

`src/web/tests/test_error_pages.py` comprueba tres recorridos: una URL inexistente
real devuelve la 404; una excepción provocada exclusivamente en el URLConf de
pruebas devuelve la 500; y la 500 sigue disponible si falla un procesador de
contexto. Pasan `check`, `collectstatic` y las 73 pruebas con DEBUG desactivado.
Las respuestas conservan los estados HTTP 404 y 500. El CSS de la 404 responde
con HTTP 200 y coincide con su fuente; la 500 solo utiliza sus estilos incluidos.
La revisión de Edge comprende seis capturas a 1280, 390 y 320 px, sin
desbordamiento horizontal. Se han inspeccionado las imágenes de escritorio y
móvil para comprobar la legibilidad y los enlaces de recuperación.

## 6. CSS

La separación del CSS está implementada. La base carga `web/base.css`;
el planificador añade `energia/planner.css`, la portada añade `web/home.css` y
las páginas de Consumos y Asistente añaden `web/info.css` mediante el bloque
`estilos`. La 404 añade `web/errors.css` y el acceso añade `cuentas/accounts.css`;
la 500 incluye sus estilos en el propio HTML y no depende de la base ni de
archivos estáticos.

| Archivo | Contenido |
| --- | --- |
| `src/web/static/web/base.css` | Variables `:root`, reinicio, `.page-width`, `.sr-only`, `.skip-link`, `:focus-visible`, cabecera, `.brand`, menú, pie, `.eyebrow`, `h1` y botones genéricos. |
| `src/energia/static/energia/planner.css` | `.planner-context`, `.intro`, `.workspace`, `.search-card`, campos del formulario, `.result-card`, `.prices-card`, `.empty-result` y `.how-it-works`. |
| `src/web/static/web/home.css` | Estilos propios de la portada, ya existentes; permanecen en la app `web`. |
| `src/web/static/web/info.css` | Presentación compartida de las páginas informativas de Consumos y Asistente. |
| `src/web/static/web/errors.css` | Presentación de la 404 dentro de la base común. La 500 no lo necesita. |
| `src/cuentas/static/cuentas/accounts.css` | Formulario de acceso, campos, ayudas y mensajes de error. Las acciones de la cabecera usan `web/base.css`. |

Las 159 reglas del archivo original se han repartido entre las 39 comunes de
`base.css` y las 120 propias de `planner.css`, conservando todas las reglas y
declaraciones, sin duplicarlas ni omitirlas. El archivo original `estilos.css`
se ha retirado y las plantillas ya no lo referencian.

La comprobación con DEBUG desactivado incluye `check`, `collectstatic`, las
68 pruebas y respuestas HTTP 200 del HTML y los CSS. Las seis capturas de Edge
de portada y planificador, a 1280, 390 y 320 px, son idénticas por SHA256 a las
tomadas antes de separar los estilos.

Con DEBUG desactivado (también en las pruebas y en CI), `{% static %}` lanza
`ValueError` si un CSS no está en el manifiesto. Por eso, tras crear un CSS nuevo,
hay que ejecutar `collectstatic` antes de las pruebas. CI ya lo hace. Es útil:
detecta enlaces a estáticos rotos.

## 7. Páginas preparadas (consumos y asistente)

Las dos páginas se prepararon en el bloque 4b. Asistente continúa informativa;
Consumos ya ofrece subida y resumen en el bloque 5. Comparten `web/info.css`.

- **Consumos, estado actual:** `energia.views.consumos` muestra
  `energia/consumption.html` en `/consumos/`. `ConsumosForm` valida el archivo y
  llama al lector y al resumen; la vista controla el acceso y prepara contexto.
  Los datos se procesan solo para la petición, sin historial; la respuesta usa
  no-store. Incluye tablas horarias/diarias, coste PVPC y comparación de un cambio
  elegido entre dos horas, conservando el consumo total y la referencia de precios.
- **Asistente, estado actual:** `asistente.views.chat` muestra
  `asistente/chat.html` en `/asistente/`. Explica las preguntas previstas y que
  las cifras deberán proceder de herramientas probadas. Todavía no hay
  formulario de conversación ni llamadas a un modelo.

La comprobación funcional del paso 4 incluye `check`, `collectstatic` y las
70 pruebas con DEBUG desactivado: respuestas 200, contenido informativo, ausencia
de formularios y consultas de precios en estas páginas y navegación con
`aria-current`. El HTML y los CSS de las cuatro secciones devuelven HTTP 200 y
los estilos servidos coinciden con sus fuentes. La revisión de Edge comprende
12 capturas (cuatro páginas a 1280, 390 y 320 px), sin desbordamiento horizontal;
se han inspeccionado las imágenes de escritorio y móvil para comprobar la
legibilidad y el menú de cuatro enlaces.

Funciones posteriores, fuera de esta entrega:

- **Consumos:** el bloque 5 implementará el formato CSV UTF-8 previsto, con
  columnas `fecha_hora` y `consumo_kwh`. Cuando se implemente la subida: un
  formulario POST con `{% csrf_token %}`, `enctype="multipart/form-data"`,
  `forms.FileField` y `request.FILES`. También límites de tamaño y no guardar el
  archivo si no hace falta (ver el tratamiento mínimo en el bloque 5).
- **Asistente:** en el bloque 6, la primera versión del chat podrá funcionar sin JavaScript. Un
  formulario POST envía el mensaje, la vista llama al modelo con las herramientas
  y la página muestra la conversación. El historial va en la sesión, o en la base
  de datos si hay login. El streaming queda para más adelante.

## 8. Cuentas de usuario

El modelo `cuentas.Usuario(AbstractUser)` está implementado y registrado en el
admin mediante `AdministracionUsuario(UserAdmin)`. `AUTH_USER_MODEL` se definió
antes de generar `cuentas/migrations/0001_initial.py` y de aplicar las primeras
migraciones del proyecto, para conservar la posibilidad de ampliar el usuario.

Antes de migrar se comprobó que la SQLite local tenía 0 bytes y ninguna tabla.
Se aplicaron las migraciones sobre esa base **sin borrarla**. Ahora contiene el
esquema de Django y de `cuentas`. La implementación no crea cuentas
automáticamente; la administración se prepara manualmente desde la terminal.

Configuración y rutas actuales:

1. `src/config/urls.py` monta `path("cuentas/", include("cuentas.urls"))`.
   `cuentas.urls` publica explícitamente `LoginView` y `LogoutView` con los
   nombres globales `login` y `logout`. No se incluye todo
   `django.contrib.auth.urls`, para no publicar cambios o recuperaciones de
   contraseña cuyas plantillas aún no existen.
2. `LOGIN_URL = "login"`, `LOGIN_REDIRECT_URL = "web:portada"` y
   `LOGOUT_REDIRECT_URL = "web:portada"`.
3. La plantilla de acceso es `templates/registration/login.html`: formulario
   POST con CSRF, campos y errores de autenticación. Carga
   `src/cuentas/static/cuentas/accounts.css`.
4. La cabecera muestra «Entrar» a las visitas anónimas y, a usuarios
   autenticados, su nombre y un formulario POST «Salir» con CSRF. Estas acciones
   quedan fuera del menú Principal, que conserva sus cuatro enlaces.
5. No hay registro público. El administrador se crea de forma privada
   mediante `uv run python manage.py createsuperuser`.

Inicio, Planificador, Consumos y Asistente siguen siendo públicos para visitas
anónimas y autenticadas para GET. El POST de consumos comprueba autenticación
y redirige al acceso antes de analizar archivos. Asistente mantiene su página
informativa pública hasta incorporar funciones privadas o llamadas al modelo.

Las 12 pruebas de `src/cuentas/tests/test_auth.py` heredan de `TestCase` y usan
una base de pruebas separada. Comprueban el modelo y el admin, acceso válido e
inválido, redirecciones internas y rechazo de `next` externo, CSRF, salida solo
por POST y las cuatro secciones públicas en ambos estados de sesión. Pasan
`check`, `collectstatic` y las 85 pruebas con DEBUG desactivado;
`makemigrations --check --dry-run` no detecta cambios pendientes y
`migrate --check` confirma que las migraciones están aplicadas. La base local
mantiene cero usuarios después de las comprobaciones.

La revisión de Edge comprende 16 capturas: acceso, acceso con error, portada
anónima y portada autenticada a 1280, 768, 390 y 320 px, sin desbordamiento
horizontal. Tras ajustar el espaciado de la cabecera se regeneraron las 16
capturas y se inspeccionaron imágenes representativas para comprobar la
legibilidad, el formulario y las acciones de cuenta.

El backend local sigue siendo SQLite y el motor de energía sigue siendo
independiente de Django y de la base de datos. La valoración de PostgreSQL se
tratará en una etapa separada antes del despliegue; no se ha instalado en este
paso. El alojamiento necesitará una base persistente: el disco efímero de un
contenedor de Cloud Run no es un destino adecuado para la SQLite de usuarios.

## 9. Qué no cambia

- Servicios, motor, caché y validaciones de `src/energia/servicios/`.
- El formulario GET del planificador y su comportamiento ante errores.
- CI: solo aumenta el número de pruebas.

## 10. Orden de implementación

Pasos pequeños, cada uno comprobable. Los commits requieren autorización
expresa; el paso 1b está guardado en `e445e7c`, el paso 2 en `be1044d` y el paso 3
en `b86a72e`, el paso 4 en `f444c97` y el paso 5 en `a5105b7`.

| Paso | Estado | Qué se hace | Cómo se comprueba |
| --- | --- | --- | --- |
| 1 | Hecho | `templates/base.html` y `partials`; `DIRS` en settings; el planificador extiende la base **sin cambiar de URL**. | Pasan las 64 pruebas; estructura HTML única y presentación revisada por Aitor. |
| 1b | Hecho, commit `e445e7c` | `src/config/` y `src/energia/`; `manage.py` y plantillas comunes en raíz; rutas y descubrimiento de pruebas ajustados. | `check`, `collectstatic` y las 64 pruebas desde la raíz con DEBUG desactivado; una etiqueta explícita ejecuta las seis pruebas del motor. |
| 2 | Hecho, commit `be1044d` | App `web` con la portada en `/`; el planificador en `/planificador/`; espacios de nombres y menú común. | Las pruebas de energía usan `reverse("energia:planificador")` y `energia/planner.html`. Pasan 68 pruebas, incluidas cuatro nuevas de portada, plantilla y navegación con `aria-current`. |
| 3 | Hecho, commit `b86a72e` | Separar las 159 reglas de `estilos.css` en `web/base.css` y `energia/planner.css`; cada plantilla carga los estilos correspondientes. | `check`, `collectstatic` y 68 pruebas con DEBUG desactivado; HTML y CSS con HTTP 200; seis capturas a 1280, 390 y 320 px idénticas por SHA256 a las anteriores. |
| 4 | Hecho, commit `f444c97` | Páginas informativas `/consumos/` y `/asistente/`, nueva app `asistente`, CSS compartido `web/info.css` y menú de cuatro secciones. | `check`, `collectstatic` y 70 pruebas con DEBUG desactivado; HTML y CSS con HTTP 200; navegación con `aria-current`; 12 capturas a 1280, 390 y 320 px sin desbordamiento horizontal y revisión visual de legibilidad y menú. Sin formularios ni llamadas a precios o IA en las páginas informativas. |
| 5 | Hecho, commit `a5105b7` | `404.html` extiende la base y carga `web/errors.css`; `500.html` es autónoma, sin contexto ni recursos externos. Se utilizan los handlers predeterminados de Django. | `check`, `collectstatic` y 73 pruebas con DEBUG desactivado; tres pruebas verifican una 404 real y dos recorridos 500 sin exponer detalles internos; seis capturas a 1280, 390 y 320 px sin desbordamiento horizontal y revisión visual de legibilidad y enlaces. |
| 6 | Hecho | App `cuentas`, usuario propio, migración inicial aplicada, acceso y salida por POST; acciones de cuenta fuera del menú principal. | `check`, `collectstatic`, 85 pruebas con DEBUG desactivado, `makemigrations --check --dry-run` y `migrate --check`; 12 pruebas de autenticación; 16 capturas a 1280, 768, 390 y 320 px sin desbordamiento y revisión visual. SQLite migrada sin borrado ni cuentas creadas automáticamente. |

Después vienen las funciones reales en sus páginas: el CSV del bloque 5 en
`/consumos/` y el chat del bloque 6 en `/asistente/`.

## 11. Documentación que actualizar al implementar

- README: URL del planificador (`/planificador/`), árbol de "Estructura" y
  recuento de pruebas.
- `docs/decisiones.md`: lo que cambie respecto a esta propuesta.
- `_local/TASKS.md`: casillas del bloque 4b.
