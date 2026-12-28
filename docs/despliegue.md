# Publicar la web en PythonAnywhere (plan gratuito)

Coste: 0 €. OpenAI se paga aparte y solo cuando se use el chat; sin clave, la
web funciona entera menos el asistente, que avisa de que aún no está listo.

Por qué este alojamiento está en [decisiones.md](decisiones.md), en «Publicar
gratis en PythonAnywhere».

## Lo que da el plan gratuito (comprobado el 23-12-2026)

- Una web en `TU_USUARIO.pythonanywhere.com`, con HTTPS y un proceso.
- 512 MiB de disco y CPU limitada al día. Sobra para un portfolio.
- Solo puede conectarse a webs de su lista: están `apidatos.ree.es` (precios) y
  `api.openai.com` (chat).
- La web se apaga si nadie la renueva: **una vez al mes** hay que pulsar el
  botón de la pestaña *Web* (ver «Cada mes»).
- No hay dominio propio ni tareas programadas. Tampoco hacen falta.

SQLite vale aquí: hay un solo proceso y el disco no se borra al reiniciar. Por
lo mismo, la caché en memoria de cada proceso (`LocMemCache`) también vale.

## 0. Antes de empezar (en tu ordenador)

1. Los cambios tienen que estar en GitHub, en `main`.
2. Si el repositorio es privado, PythonAnywhere no puede clonarlo sin un token.
   Lo más sencillo es que sea público: comprueba antes que no hay `.env` ni
   `db.sqlite3` en el historial (`git log --all -- .env db.sqlite3` no debe
   mostrar nada).

## 1. Crear la cuenta

Hazlo tú en pythonanywhere.com, plan **Beginner** (gratis). El nombre de usuario
sale en la dirección de la web: elige uno que no sea tu nombre real.

## 2. Bajar el código

En la pestaña *Consoles*, abre una consola **Bash**:

```bash
git clone https://github.com/aiveni/asistente-energetico.git
cd asistente-energetico
ls /usr/bin/python3.1*        # mira qué versiones hay: hace falta 3.12 o más
```

## 3. Entorno virtual y dependencias

PythonAnywhere no trae uv; usa el `requirements.txt` que genera uv
(`uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt`).

```bash
mkvirtualenv --python=/usr/bin/python3.13 energia   # o python3.12 si no hay 3.13
pip install -r requirements.txt
```

## 4. Secretos: el `.env` del servidor

Crea el archivo `~/asistente-energetico/.env` con el editor de la pestaña
*Files*. Escríbelo tú y no lo copies en ningún chat:

```
DJANGO_DEBUG=false
DJANGO_HTTPS=true
DJANGO_ALLOWED_HOSTS=TU_USUARIO.pythonanywhere.com
DJANGO_SECRET_KEY=...
```

Para la clave secreta, genera una nueva (no uses la de tu ordenador):

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

`OPENAI_API_KEY` se añade el día que tengas saldo; sin ella el chat avisa y lo
demás funciona.

## 5. Base de datos y archivos estáticos

```bash
cd ~/asistente-energetico
python manage.py check --deploy     # no debe salir ningún aviso
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser    # opcional: para entrar en /admin/
```

## 6. Configurar la web

En la pestaña *Web*: **Add a new web app** → **Manual configuration** → la misma
versión de Python del paso 3. Después, en esa página:

- **Virtualenv**: `/home/TU_USUARIO/.virtualenvs/energia`
- **Static files**: URL `/static/` → directorio
  `/home/TU_USUARIO/asistente-energetico/staticfiles`. Así los sirve
  PythonAnywhere sin gastar CPU de Django (WhiteNoise queda de respaldo).
- **Force HTTPS**: activado.
- **WSGI configuration file**: borra todo su contenido y deja solo esto:

```python
import sys
from pathlib import Path

# manage.py añade src/ a la ruta; aquí hay que hacerlo a mano.
sys.path.insert(0, str(Path.home() / "asistente-energetico" / "src"))

from config.wsgi import application  # noqa: E402
```

Pulsa **Reload** y abre `https://TU_USUARIO.pythonanywhere.com/`.

## 7. Comprobar desde fuera

Desde el móvil con datos (no con el wifi de casa):

- La portada muestra los precios de hoy y la tira de colores.
- Horas baratas y Mi factura dan resultado.
- Entrar funciona; «Mis consumos» acepta un CSV. No hay registro público: las
  cuentas se crean con `python manage.py createsuperuser` o desde `/admin/`.
- Sin clave, el chat dice que aún no está configurado; con clave, responde.

Si algo falla, mira el *Error log* de la pestaña *Web*.

## Cada mes

Pestaña *Web* → **Run until 1 month from today**. Si se olvida, la web se apaga;
los datos no se pierden y se vuelve a encender con el mismo botón.

## Publicar cambios

```bash
cd ~/asistente-energetico
git pull
workon energia
pip install -r requirements.txt     # solo si cambió
python manage.py migrate
python manage.py collectstatic --noinput
```

Y **Reload** en la pestaña *Web*.

## Volver a la versión anterior si algo falla

```bash
cd ~/asistente-energetico
git log --oneline -5          # busca el último commit que funcionaba
git checkout <commit>         # la web queda en esa versión
python manage.py collectstatic --noinput
```

**Reload** en la pestaña *Web*. Cuando esté arreglado, `git checkout main` y
`git pull`. Si el commit malo traía una migración, no vuelvas atrás sin
mirarla antes: la base ya está cambiada.

## El día que actives el chat

*(Hecho el 28-12-2026: el chat funciona en la web publicada.)*

1. Añade `OPENAI_API_KEY=...` al `.env` del servidor.
2. Los embeddings ya vienen en el repositorio (`src/asistente/data/embeddings.json`).
   Solo si cambias algún apunte: `python manage.py crear_embeddings` (céntimos).
3. **Reload**. Cada usuario tiene un tope de 20 preguntas al día.
