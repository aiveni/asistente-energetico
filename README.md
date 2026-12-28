# Asistente energético

Proyecto personal de aprendizaje y portfolio para analizar datos energéticos,
comparar escenarios de consumo y construir un asistente con Python y Django.
El objetivo es desarrollar funciones útiles, cálculos verificables y una base
que permita practicar IA aplicada sobre datos. Actualmente se trabaja en local.

## Objetivo y entregas previstas

El planificador y el recorrido de análisis de consumos y comparación de
escenarios funcionan en local. Aitor confirma el recorrido completo el
09-12-2026 y elige continuar con el chat en local antes de preparar la
publicación en Google Cloud. Autoconsumo y simulación solar quedan para
ampliaciones posteriores. La integración de estos cambios en Git y CI sigue pendiente.

Aitor es quien utiliza y prueba el proyecto durante su desarrollo. El alcance
se guía por casos prácticos y resultados comprobables. Los usos profesionales
servirán de referencia para ampliar la utilidad, sin requerir un cliente ni un
perfil comercial definido para avanzar.

| Entrega | Utilidad prevista | Situación |
| --- | --- | --- |
| Planificador | Elegir de 1 a 8 horas seguidas más baratas para un aparato de la potencia indicada y compararlas con tu hora. | Funcional en local. |
| Análisis de consumos | Subir un archivo admitido, revisar consumos y costes, y comparar un escenario. | Recorrido local comprobado por Aitor; contraste con otros datos e integración en CI pendientes. |
| Chat sobre los datos | Preguntar por los resultados y solicitar comparaciones mediante herramientas Python. | Chat web en `/asistente/` con sesión iniciada, memoria de los últimos turnos y tres herramientas: planificador (de 1 a 8 h, potencia y comparación con tu hora), revisar tu factura y apuntes (RAG); 31 evals con precios ficticios, algunas de varios turnos. |
| Autoconsumo | Resolver dudas con fuentes oficiales y estudiar consumo y producción cuando haya datos compatibles. | Ampliación posterior. |
| Simulación solar | Estimar producción y comparar escenarios de instalación y consumo. | Idea por concretar. |

El recorrido futuro será: aportar consumos → validar los datos y la tarifa →
mostrar el análisis → definir un cambio posible → comparar escenarios → explicar
el resultado. Los consumos que se puedan desplazar y sus límites deberán
confirmarse con el usuario. Cada comparación conservará la misma energía y
explicará qué precios y conceptos de coste utiliza.

## Alcance del recorrido local comprobado

La base actual ofrece un formulario de fecha y horario dentro de un
mismo día, duración del aparato (de 1 a 8 horas), su potencia y, si quieres, la
hora a la que pensabas ponerlo; precios PVPC peninsulares, recomendación de las
horas seguidas más baratas, ahorro frente a tu hora, tabla para comprobarla y
mensajes cuando falten datos o la entrada no sea válida. Sin duración ni
potencia se usan 2 horas y 1 kW.
La interfaz se adapta a móvil y explica las limitaciones de horario y cálculo.

El recorrido implementado de Consumos incluye:

- Importar un formato CSV definido de consumo horario en kWh, de un solo suministro
  y con periodos cortos de hasta una semana para la primera versión.
- Validar fechas, unidades, duplicados y ausencias; explicar los datos no admitidos.
- Mostrar consumo total, distribución por horas y días y periodos de mayor consumo.
- Estimar el coste de la energía con PVPC peninsular para esas fechas,
  reutilizando la consulta existente y explicando su alcance.
- Comparar un desplazamiento de consumo elegido por el usuario, conservando la
  energía total y mostrando horarios, restricciones, supuestos y diferencia de coste.

El 09-12-2026 Aitor confirma que ha probado el recorrido completo en el
navegador: CSV, coste PVPC y comparación de un cambio de horario. La muestra
ficticia y sus cálculos manuales están comprobados. Quedan la integración en
CI y el contraste con datos reales anonimizados o públicos cuando estén disponibles.

Los formatos adicionales, la identificación automática de aparatos, la factura
completa, las duraciones configurables del planificador, RAG y la simulación
solar quedan fuera de este hito. La publicación y la preparación del servidor
se retomarán después; la prioridad elegida es aprender function calling en local.

## Qué hace actualmente

La portada en `/` responde nada más entrar: lo más barato de hoy para 2 horas, una
tira de 24 horas en verde, amarillo y rojo (8 horas de cada, `resumir_dia`), el
precio de ahora y la hora más barata y más cara. Si Red Eléctrica no responde o el
día no tiene 24 horas, se ve la portada sin cifras. Debajo hay tres tarjetas: horas
baratas, revisar mi factura y preguntar al asistente; «Mis consumos» se enlaza
debajo. Después explica a quién le sirve (tarifas que cambian cada hora, como el
PVPC) y da cuatro consejos para pagar menos luz.
El menú tiene tres secciones: Inicio, Horas baratas y Mi factura («Mis consumos»
cuelga de Mi factura). El asistente no
es una pestaña: el botón «Preguntar» de la cabecera abre un panel lateral con el
chat desde cualquier página (sin JavaScript lleva a `/asistente/`).

«Mi factura», en `/factura/`, pide la tarifa y los kWh de punta, llano y valle
(P1, P2 y P3) de tu factura. Devuelve qué parte gastas en cada periodo, su coste
y cuánto ahorrarías moviendo un 10, 20 o 30 % de punta a valle, con el coste
antes y después. Con PVPC usa el precio medio de cada periodo en las fechas de la
factura (Red Eléctrica, 1 o 2 peticiones por factura y caché); con mercado libre,
los tres precios que escribes. Con precio único explica que la hora no cambia el
precio, y «No lo sé» enseña cómo mirarlo en la factura. Solo cuenta la energía:
la potencia, los impuestos y el contador no cambian por usar la luz a otra hora.
El planificador en `/planificador/` recibe fecha y horas mediante un formulario GET, valida la búsqueda,
obtiene precios desde la caché o REData y muestra la franja recomendada. El
formulario va en dos pasos: qué vas a poner (botones Lavadora, Lavavajillas,
Secadora y Coche, que solo fijan una duración típica) y qué día y entre qué horas.
Potencia y hora pensada están en «Más opciones». El resultado enseña la tira de 24
horas con la franja marcada y lo que queda fuera de tu horario apagado. También incluye un ejemplo
ficticio que se puede comprobar a mano y pruebas que funcionan sin internet.

El cálculo supone la potencia indicada constante (1 kW si no se indica). El
coste mostrado corresponde únicamente a la energía consumida durante la franja, sin
representar una factura completa. La web todavía no está publicada.

La pantalla incluye selectores de horas, una tarjeta con la recomendación y una
tabla de precios del horario consultado que destaca los dos intervalos elegidos.
Los estados inicial y de error conservan una explicación sin inventar precios.
La interfaz está en español y se adapta a escritorio y móvil.

Motivos de la estructura y del cálculo:
[docs/decisiones.md](docs/decisiones.md).

## Preparación

Requisitos: Python 3.12 o superior y uv instalado fuera del entorno virtual.
El entorno actual utiliza Python 3.15.2 y Django 6.1.3. Las dependencias se
declaran en `pyproject.toml` y sus versiones resueltas se guardan en `uv.lock`.
`tzdata` se declara como dependencia directa para disponer de los datos de zona
horaria también en Windows.
`python-dotenv` permite cargar la configuración local desde `.env`.
WhiteNoise sirve los archivos estáticos cuando DEBUG está desactivado.

Desde la raíz del repositorio:

```powershell
uv sync
```

Para la primera instalación, crea `.env` en la raíz a partir de `.env.example`.
Si ya tienes un `.env`, conserva sus valores. Para desarrollo local configura
`DJANGO_DEBUG=true`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1` y una
`DJANGO_SECRET_KEY` propia. Puedes generar la clave en tu terminal con:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Guarda el resultado como valor de `DJANGO_SECRET_KEY` en `.env`. Mantén esa clave
entre arranques. `.env` está excluido de Git; `.env.example` es la plantilla
versionada y deja la clave vacía.

La configuración carga `.env` antes de leer las variables, sin sobrescribir las
que ya estén definidas en el entorno. El valor `true` activa DEBUG; por defecto
queda desactivado. El arranque comunica un error si falta la clave o, con DEBUG
desactivado, si faltan los hosts permitidos. Estos se escriben separados por
comas, con nombres de host sin esquema ni puerto.

## Arrancar la web en local

```powershell
uv run python manage.py migrate
uv run python manage.py runserver
```

`migrate` crea las tablas de Django y del usuario propio `cuentas.Usuario`
en la base SQLite local. Todavía no hay modelos propios de consumo o precios.
`db.sqlite3` está excluido de Git.

Abre http://127.0.0.1:8000/ para ver la portada. El enlace «Horas baratas» lleva
a http://127.0.0.1:8000/planificador/, donde eliges fecha y horario del mismo día.
Para detener el servidor, pulsa Ctrl+C. Las descargas y actualizaciones necesitan
internet; una copia vigente permite reutilizar los precios. Las pruebas automáticas
utilizan respuestas simuladas.

## Publicar en internet

La web está publicada en https://aiveni.pythonanywhere.com/, gratis en PythonAnywhere con SQLite y un solo proceso. Cumple las condiciones de uso de Red Eléctrica: cita la fuente con enlace y la fecha de última actualización de los datos («last-update» de REData), con uso informativo y no comercial. Los
pasos (cuenta, `.env` del servidor, WSGI, renovación mensual) están en
[docs/despliegue.md](docs/despliegue.md). En el servidor, `DJANGO_HTTPS=true`
activa las cookies seguras, HSTS y los orígenes CSRF de `DJANGO_ALLOWED_HOSTS`.
`requirements.txt` sale de `uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt`;
hay que regenerarlo cuando cambie `uv.lock`.

## Acceder con una cuenta

El botón «Entrar» abre `/cuentas/login/`. Para crear tu primera cuenta de
administración, ejecuta desde la raíz:

```powershell
uv run python manage.py createsuperuser
```

Introduce tus credenciales en la terminal. Después podrás acceder desde la web
y utilizar `/admin/` para administrar usuarios. No se crea ninguna cuenta
automáticamente ni hay registro público. El botón «Salir» envía un POST con
CSRF y devuelve a la portada.

Las cuatro secciones se pueden visitar sin sesión. La subida de consumos por
POST requiere autenticación; una visita anónima recibe un enlace para entrar
y volver a `/consumos/`.
Las rutas de cuentas publican las vistas de acceso y salida de Django; el
cambio y la recuperación de contraseñas quedan para una entrega posterior.

SQLite se mantiene para desarrollo local. La base persistente del despliegue,
con PostgreSQL como candidato, se preparará como un paso separado.

## Ejecutar los ejemplos desde la terminal

Ejemplo ficticio, sin conexión:

```powershell
uv run --directory src python -m energia.servicios.motor
```

Para el horario 18:00–22:00, el ejemplo devuelve 19:00–21:00
con un coste de 0,20 €.

Ejemplo con consulta real para el 15-11-2026:

```powershell
uv run --directory src python -m energia.servicios.consultar_precios
```

La muestra revisada para 18:00–22:00 da 20:00–22:00 y 0,44651 € a 1 kW.
Este comando consulta REData directamente; la caché se incorpora en la capa web.
Los ejemplos se ejecutan como módulos (`-m`) desde `src/`, donde está el paquete
`energia.servicios`. `--directory src` selecciona esa carpeta; uv encuentra el
`pyproject.toml` y el entorno virtual en la raíz del repositorio.

## Leer el ejemplo de consumos

`energia.servicios.consumption.leer_consumos_csv` recibe un archivo de texto
abierto y devuelve registros con fechas en Europe/Madrid y energía como Decimal
en kWh. Comprueba las columnas, fechas con desplazamiento, horas exactas y
consumos finitos y no negativos. Exige intervalos únicos, ordenados y
consecutivos, hasta un máximo de 168 horas reales. Para probarlo desde
PowerShell en la raíz:

```powershell
@'
from pathlib import Path
from energia.servicios.consumption import leer_consumos_csv, resumir_consumos

ruta = Path("energia/tests/data/consumption_example.csv")
with ruta.open(encoding="utf-8-sig", newline="") as archivo:
    consumos = leer_consumos_csv(archivo)

resumen = resumir_consumos(consumos)
mayor = resumen["mayor_consumo"]
print("Registros:", resumen["numero_intervalos"])
print("Total:", resumen["consumo_total_kwh"], "kWh")
print("Periodo:", resumen["inicio"].isoformat(), "hasta", resumen["fin"].isoformat())
print("Mayor consumo:", mayor["inicio"].isoformat(), "hasta", mayor["fin"].isoformat())
print("Consumo de ese intervalo:", mayor["consumo_kwh"], "kWh")
'@ | uv run --directory src python -
```

El resultado esperado es 4 registros y 2.80 kWh, con un máximo de 1.20 kWh
entre las 19:00 y las 20:00. Cada fecha indica el inicio del intervalo de una
hora; la muestra cubre 18:00–22:00 del 15-11-2026. `resumir_consumos` recibe
la lista ya validada por el lector y devuelve total, número de intervalos,
periodo cubierto y el intervalo de mayor consumo. En empate elige el primero.
Calcula el final de cada intervalo sumando una hora real en UTC y lo devuelve
en Madrid. El lector convierte y valida las filas y su continuidad. Rechaza
intervalos repetidos, desordenados o separados por horas ausentes, indicando
la fila. Las comparaciones se hacen en UTC para respetar los cambios de hora,
y la salida mantiene Europe/Madrid. Se admiten tramos parciales, sin exigir
días completos ni rellenar huecos con cero. La semana se define como 168 horas
reales (7 × 24), incluyendo el intervalo completo de la última fila. Admite
168 registros horarios; al encontrar uno más, rechaza el archivo con un error
que indica la fila.

## Subir y analizar consumos en la web

Con el servidor arrancado, abre `/consumos/`, inicia sesión y selecciona
`src/energia/tests/data/consumption_example.csv`. Pulsa «Analizar consumos».
Verás 2,80 kWh entre 18:00 y 22:00 del 15-11-2026 y un máximo de 1,20 kWh
entre 19:00 y 20:00. El formulario envía un POST multipart con protección CSRF.

Se admiten archivos `.csv` UTF-8 con o sin BOM, de hasta 64 KiB (65.536 bytes)
y 168 horas consecutivas. El contenido se valida además de la extensión;
el MIME declarado por el navegador no se considera prueba de formato.
Ante un error se indica el problema y hay que volver a seleccionar el archivo.
La lectura CSV es estricta para detectar comillas sin cerrar.

El servidor procesa cada petición sin guardar el archivo, su nombre, sus
registros ni el resumen en modelos, sesiones o caché de la aplicación.
Django cierra los archivos de la petición y elimina los temporales que haya
necesitado. La respuesta lleva `Cache-Control: no-store`; un GET nuevo comienza
sin resultados. Las muestras solo contienen fechas y energía, sin identificadores.
El límite de archivo se valida en el formulario; los límites de recepción del
servidor se prepararán al retomar el despliegue. Para repetir comparaciones,
la página conserva durante 15 minutos un contexto firmado con consumos y
precios, ligado a la misma cuenta. No es un historial en el servidor ni un
contenido cifrado: son datos que ya están presentes en la página del usuario.

El resultado incluye «Consumo por día», con energía y horas incluidas por fecha
de Madrid, y «Ver detalle horario», que despliega cada intervalo con inicio,
fin y kWh. Los totales diarios solo representan las horas aportadas. Con la
muestra se muestra un día con 4 horas y 2,80 kWh, y cuatro intervalos con
0,40, 1,20, 0,80 y 0,40 kWh. Los desplazamientos distinguen las horas repetidas
en otoño. La agrupación y los cálculos se realizan en el servicio Python.

## Estimar el coste con precios reales

En `/consumos/`, selecciona el CSV y marca «Estimar también el coste con la
tarifa regulada (PVPC peninsular)». Al pulsar «Analizar consumos», se obtiene
el precio de cada hora de las fechas del archivo y se muestra «Coste estimado
de la energía», con detalle del cálculo. Sin marcar la opción solo se analizan
consumos y no se consulta la API de precios.

Se utiliza el PVPC peninsular como referencia, sin deducir la tarifa del usuario.
El importe cubre la energía con sus peajes y cargos asociados; quedan fuera
potencia contratada, alquiler del contador e impuestos. No es una factura
completa ni el coste de un contrato con otra tarifa. El alcance se contrasta
con [Red Eléctrica](https://www.ree.es/es/operacion/sistema-electrico/pvpc) y
[ESIOS](https://www.esios.ree.es/), enlazado también desde el resultado.

La conexión usa la caché existente: una consulta por fecha de Madrid y hasta
ocho fechas para 168 horas que crucen medianoche. Solo se cachean precios
públicos; consumos y resultados permanecen en la petición. Si falta algún precio
o falla la descarga, se mantiene el análisis y se explica por qué no hay coste.
El conector de precios aún rechaza días de cambio de hora, aunque sus consumos
sí puedan analizarse. El total se redondea una vez a dos decimales para mostrarlo;
el servicio y el detalle conservan sus decimales.

La comprobación manual contra REData del 07-12-2026 con la muestra del
15-11-2026 devuelve 0,6556240 €, mostrado como 0,66 €. La suite de pruebas no
utiliza la red; esta comprobación puntual se realiza aparte.

## Comprobar el coste con precios ficticios

`energia.servicios.costs.estimar_coste_energia` multiplica cada consumo en kWh
por el precio de ese mismo intervalo en €/kWh y devuelve total y detalle como
Decimal, sin redondear a céntimos. Las claves de precios son fechas y horas UTC
para distinguir días y horas repetidas. Exige un precio para cada intervalo;
si falta alguno, devuelve un error. No descarga precios ni añade otros conceptos.

Ejemplo verificable con la misma muestra (todos estos precios son ficticios):

| Hora de Madrid | Consumo (kWh) | Precio ficticio (€/kWh) | Coste (€) |
| --- | ---: | ---: | ---: |
| 18:00–19:00 | 0,40 | 0,20 | 0,0800 |
| 19:00–20:00 | 1,20 | 0,12 | 0,1440 |
| 20:00–21:00 | 0,80 | 0,08 | 0,0640 |
| 21:00–22:00 | 0,40 | 0,15 | 0,0600 |
| Total | 2,80 | | 0,3480 |

Desde la raíz, en PowerShell:

```powershell
@'
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from energia.servicios.consumption import leer_consumos_csv
from energia.servicios.costs import estimar_coste_energia

with Path("energia/tests/data/consumption_example.csv").open(encoding="utf-8-sig", newline="") as archivo:
    consumos = leer_consumos_csv(archivo)
precios = {
    datetime(2026, 11, 15, hora, tzinfo=timezone.utc): Decimal(precio)
    for hora, precio in [(17, "0.20"), (18, "0.12"), (19, "0.08"), (20, "0.15")]
}
resultado = estimar_coste_energia(consumos, precios)
print("Coste con precios ficticios:", resultado["coste_total_eur"], "EUR")
'@ | uv run --directory src python -
```

El resultado es 0.3480 EUR. Representa únicamente la suma de consumo por precio
aportado, sin constituir una factura completa. Son precios ficticios para
comprobar la cuenta manual; la opción web utiliza el mismo servicio con los
precios reales de REData y puede dar otro importe.

## Comparar un cambio de horario con datos ficticios

`energia.servicios.scenarios.comparar_desplazamiento` mueve una cantidad de
energía elegida entre dos intervalos del archivo y compara el coste con los
mismos precios. No cambia la energía total ni modifica los datos originales.
Exige una cantidad Decimal positiva, hasta el consumo del origen, y dos horas
distintas que estén incluidas en el archivo. No identifica aparatos ni supone
que cualquier consumo sea desplazable: esa posibilidad la confirmará el usuario.

Con la muestra y los precios ficticios anteriores, mover 0,40 kWh de las 18:00
a las 20:00 produce esta comparación:

| Caso | Energía total (kWh) | Coste con precios ficticios (€) |
| --- | ---: | ---: |
| Original | 2,80 | 0,3480 |
| Simulado | 2,80 | 0,3000 |

La diferencia es 0,0480 € menos. Si se mueve hacia una hora más cara, el
resultado puede ser un mayor coste. El campo `ahorro_eur` conserva el signo:
positivo significa menor coste, negativo significa mayor coste.

Desde la raíz, en PowerShell:

```powershell
@'
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from energia.servicios.consumption import leer_consumos_csv
from energia.servicios.scenarios import comparar_desplazamiento

with Path("energia/tests/data/consumption_example.csv").open(encoding="utf-8-sig", newline="") as archivo:
    consumos = leer_consumos_csv(archivo)
precios = {
    datetime(2026, 11, 15, hora, tzinfo=timezone.utc): Decimal(precio)
    for hora, precio in [(17, "0.20"), (18, "0.12"), (19, "0.08"), (20, "0.15")]
}
comparacion = comparar_desplazamiento(
    consumos, precios, consumos[0]["fecha_hora"], consumos[2]["fecha_hora"], Decimal("0.40")
)
print("Coste original:", comparacion["coste_actual_eur"], "EUR")
print("Coste simulado:", comparacion["coste_simulado_eur"], "EUR")
print("Diferencia a favor del cambio:", comparacion["ahorro_eur"], "EUR")
print("Energia total:", sum(fila["consumo_kwh"] for fila in comparacion["consumos_simulados"]), "kWh")
'@ | uv run --directory src python -
```

Este comparador se utiliza también desde el formulario web descrito a continuación.
El coste tiene el mismo alcance que los precios aportados; no representa una
factura completa ni una garantía de ahorro real.

## Comparar un cambio de horario en la web

1. Sube la muestra y marca la estimación PVPC para obtener precios reales.
2. En «Prueba un cambio de horario», elige de qué hora mover energía y a cuál.
3. Indica los kWh que podrías mover y marca que esa parte del consumo es flexible.
4. Pulsa «Comparar cambio» para ver costes original/simulado, diferencia y
   consumos de ambas horas antes y después.

Puedes probar varios cambios sin reenviar el CSV. Cada uno parte del archivo
original y de los mismos precios del análisis inicial. No se acumulan cambios.
Las dos horas deben estar en el archivo y la cantidad no puede superar el
consumo del origen. Se admite coma o punto decimal, hasta seis decimales y
seis cifras enteras. Esta versión simula un único movimiento entre dos horas;
no identifica aparatos ni comprueba sus límites de potencia.

Se explican aumentos, empates y reducciones de coste. Las diferencias inferiores
a un céntimo se indican expresamente; la diferencia se calcula antes de redondear
los importes que se muestran. Si un dato no es válido, se conserva el análisis.
Si la consulta caduca a los 15 minutos, hay que volver a subir el archivo.

Comprobación manual con la muestra y la API real del 07-12-2026: mover
0,40 kWh de las 19:00 a las 21:00 mantiene 2,80 kWh y pasa de 0,6556240 €
a 0,6450480 €. En pantalla se ven 0,66 €, 0,65 € y un ahorro de 0,01 €.
Es una simulación bajo la disponibilidad indicada, no una garantía de ahorro.
Solo se ofrece tras una estimación PVPC válida; sigue aplicándose la limitación
del conector de precios para los días de cambio de hora.

## Primera herramienta del chat

El chat busca de 1 a 8 horas seguidas baratas para un aparato de la potencia
indicada, dentro de una fecha y un horario, y puede compararlas con la hora que
el usuario tenía pensada. Si no se dicen duración o potencia, usa 2 h y 1 kW y
lo presenta como supuesto. `asistente/tools.py` contiene la definición
JSON de `buscar_franja_barata` y su ejecutor, que valida los argumentos y llama
a la caché y al motor existentes. Devuelve fecha, horario, zona, fuente,
unidades, coste del aparato y, si hay hora elegida, su coste y el ahorro;
también devuelve errores estructurados.
Solo se permite ese nombre de herramienta. El servidor rechaza argumentos
adicionales, tipos incorrectos y horarios inválidos antes de consultar precios.

La herramienta se conecta con OpenAI mediante el SDK oficial y la API Responses.
`/asistente/` mantiene su página informativa; la primera demostración es por consola.
Probar solo la herramienta Python no requiere una clave ni llamadas al modelo.
El primer chat no recibirá el CSV ni analizará documentos: empieza por fecha
y horario; las herramientas de consumos se incorporarán después.

Para ensayar una petición con precios ficticios desde PowerShell en la raíz:

```powershell
@'
import json
from decimal import Decimal
from unittest.mock import patch
from asistente.tools import ejecutar_herramienta

precios = {18: Decimal("0.20"), 19: Decimal("0.12"), 20: Decimal("0.08"), 21: Decimal("0.15")}
with patch("asistente.tools.obtener_precios_con_cache", return_value=precios):
    respuesta = ejecutar_herramienta("buscar_franja_barata", {
        "fecha": "2026-11-15", "inicio": 18, "fin": 22,
        "duracion": 2, "potencia_kw": 1, "hora_elegida": 18,
    })

print(json.dumps(respuesta, ensure_ascii=False, indent=2))
'@ | uv run python manage.py shell
```

El resultado indica 19:00–21:00 y 0.20 € para 1 kW durante dos horas (2 kWh);
empezar a las 18:00 costaría 0.32 €, un ahorro de 0.12 €. Los precios de este ensayo son ficticios. El JSON
es un contrato interno; el modelo recibe esos datos para explicarlos con lenguaje cotidiano.

### Revisar la factura desde el chat

`revisar_factura` recibe los kWh de punta, llano y valle, la tarifa (`pvpc`,
`periodos`, `unico` o `no_se`), las fechas (solo PVPC), los tres precios (solo
por periodos) y el porcentaje que se movería a valle (10, 20 o 30). El
ejecutor comprueba lo que el esquema no puede impedir (PVPC sin fechas, precios
a medias, fechas futuras o fuera de 7 a 70 días) y llama a
`energia.servicios.bill.analizar_factura`, la misma función que usa
`/factura/`. Con precio único o «no lo sé» devuelve solo el reparto, sin euros.
Si el usuario no dice su tarifa, el chat se la pregunta; si no dice el
porcentaje, usa 20 % y lo avisa.

## Probar function calling desde la consola

Se utiliza el SDK oficial `openai`, declarado en `pyproject.toml` y fijado en
`uv.lock`. En otra copia del repositorio, `uv sync` instala la misma versión.
El 09-12-2026 Aitor aprueba esta integración; la consulta real sigue pendiente.

1. Crea una clave en [OpenAI Platform](https://platform.openai.com/api-keys)
   y comprueba la facturación de tu proyecto. La API se factura por separado
   de ChatGPT, aunque esta aplicación se ejecute en tu ordenador.
2. Añade `OPENAI_API_KEY` con tu clave al `.env` local. No compartas su valor.
   `.env.example` contiene solo el nombre vacío para documentar la configuración.
3. El modelo es siempre `gpt-4o-mini` (constante `MODELO` en
   `src/asistente/chat.py`); no se configura en `.env`. No se envían opciones
   específicas de razonamiento; por ejemplo, GPT-4o mini no admite `reasoning`.
4. Desde la raíz, ejecuta una pregunta completa:

```powershell
uv run python manage.py chat_demo "Busca las dos horas consecutivas mas baratas el 15 de noviembre de 2026 entre las 18 y las 22."
```

`asistente/chat.py` envía la pregunta y la definición de la herramienta al modelo.
Si este solicita ejecutarla, Python valida los argumentos, obtiene precios y
calcula. El resultado se devuelve al modelo, relacionado mediante `call_id`,
para redactar la respuesta. Se conserva el historial necesario entre esas dos
peticiones, incluidos los elementos de razonamiento cifrados del SDK.

El comando muestra por separado la llamada y los datos de Python y la respuesta
del modelo. Comprueba que coincidan fecha, horas y coste, y que explique la
referencia de 1 kW. Las pruebas simuladas verifican el protocolo y las cifras
que se entregan al modelo; no garantizan la fidelidad de cualquier texto generado.
Esa evaluación con un modelo real queda pendiente antes de incorporar el frontal.

Se permite una llamada a Python y como máximo dos peticiones al modelo, con
30 segundos de timeout por petición al modelo, sin reintentos automáticos y
1.500 tokens de salida por petición. La pregunta admite hasta 4.000 caracteres.
Las llamadas múltiples o incompletas se detienen. Cada ejecución empieza desde
cero, sin memoria entre preguntas. Si pide aclaraciones, repite después la
pregunta completa con los datos que faltaban. No recibe CSV ni datos de cuenta.

Se usa `store=False` y no se guarda una conversación en la aplicación. La pregunta
y el resultado sí se envían a OpenAI; esa opción no equivale a retención cero por
parte del proveedor. Los límites de la caché y de la consulta PVPC siguen vigentes.
No se ejecutan consultas de pago al importar módulos, arrancar Django o pasar las pruebas.

Si OpenAI rechaza la petición, el comando muestra el estado HTTP y una explicación:
400 para parámetros incompatibles, 401 para clave rechazada, 403 para permisos,
404 para recurso/modelo no disponible y 429 para cuota o límite de uso. Cuando la
API identifica `insufficient_quota`, indica revisar saldo y facturación. No muestra
el cuerpo completo del error ni credenciales. La conexión fallida se explica aparte.

El modelo inicial se elige por su coste para un caso acotado: el 09-12-2026,
GPT-6 Luna publica 0,10 USD por millón de tokens de entrada y 0,50 USD por millón
de salida, en procesamiento estándar y contexto corto. El coste total depende
de las peticiones y tokens utilizados; comprueba las condiciones actuales en
la [ficha del modelo](https://developers.openai.com/api/docs/models/gpt-6-luna).
Guías: [function calling](https://developers.openai.com/api/docs/guides/function-calling),
[SDK Python](https://github.com/openai/openai-python) y
[facturación](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform).

## Usar el chat en la web

Con la sesión iniciada, `/asistente/` muestra la conversación; sin sesión sigue
siendo una página informativa con enlace al acceso. Necesita `OPENAI_API_KEY` en el `.env`
local, como el comando de consola; el modelo es siempre `gpt-4o-mini`.

- La memoria vive en la sesión de Django y solo guarda preguntas y respuestas de
  texto, sin llamadas a herramientas ni razonamiento. Se envían los últimos 10
  mensajes (5 turnos): así cada petición tiene un coste acotado.
- Cada usuario tiene 20 preguntas al día, contadas en la base de datos (`asistente/uso.py`):
  «Empezar una conversación nueva» o salir y volver a entrar borran la memoria, no el tope.
- Cada pregunta respondida deja una fila en `UsoChat` con tokens de entrada y salida,
  peticiones, coste en dólares y herramienta usada, sin la pregunta ni la respuesta.
  Se ve en `/admin/` (solo lectura). Tras actualizar, ejecuta `uv run python manage.py migrate`.
- Tras una respuesta la página redirige, para que recargar no repita la consulta.
- Si OpenAI falla, se explica el error y la memoria queda como estaba.
- Con JavaScript, la respuesta aparece a trozos según llega (`/asistente/stream/`
  envía líneas JSON). Sin JavaScript, el formulario funciona igual pero espera la
  respuesta completa. El turno solo se guarda si la respuesta termina bien.
- El panel lateral pide `/asistente/panel/`, un trozo de HTML con la misma
  conversación (o el aviso para entrar), y lo abre y cierra con Alpine.js.
  Con la conversación vacía propone tres preguntas de ejemplo.

## Preparar los apuntes del RAG

El RAG busca en `src/asistente/data/fragments.json` (15 trozos sobre la factura,
cada uno con su fuente oficial). Sus embeddings se calculan una vez y se guardan
en `src/asistente/data/embeddings.json`:

```powershell
uv run python manage.py crear_embeddings
```

Hace 15 peticiones a `text-embedding-3-small` (menos de un céntimo). Hay que
repetirlo cada vez que se edite un fragmento: si un texto cambia sin recalcular,
la carga lo detecta por su huella y pide volver a ejecutar el comando.

## Evaluar el chat con el modelo real

`evals/casos.json` contiene preguntas con lo que debe pasar: si se llama a la
herramienta, con qué argumentos y qué debe o no debe aparecer en el texto.
`evals/ejecutar.py` las pasa al modelo con precios ficticios fijos y da una nota:

```powershell
uv run python evals/ejecutar.py        # todos los casos
uv run python evals/ejecutar.py rag    # solo los de los apuntes (RAG)
uv run python evals/ejecutar.py rag_averia   # un solo caso, por su id (céntimos)
uv run python evals/ejecutar.py horas  # solo los de horas baratas
uv run python evals/ejecutar.py factura  # revisar la factura y elegir herramienta
```

Algunos casos traen `historial`: los turnos anteriores ya escritos, para probar
preguntas como «¿y si moviera un 30 %?» o «¿y qué es la punta?» sin pagar los
turnos de antes. Las facturas PVPC usan precios fijos por periodo en vez de
Red Eléctrica.

Pide confirmación antes de empezar: usa la API de pago (hasta dos peticiones por
caso). Los casos del RAG necesitan antes `crear_embeddings` y muestran la
similitud de cada trozo encontrado, para ajustar `UMBRAL_SIMILITUD` con datos. El 09-12-2026 la nota base fue 7/7. Repítelo tras cambiar instrucciones,
modelo o memoria y compara la nota.

## Ejecutar las pruebas

```powershell
uv run python manage.py collectstatic --noinput
uv run python manage.py test -v 2
```

`collectstatic` prepara los archivos y el manifiesto que utilizan las plantillas
con DEBUG desactivado, también durante las pruebas web.

Actualmente hay 403 pruebas: trece de la fecha de actualización de Red Eléctrica, dieciocho del motor, cinco del resumen del día, cuatro de la portada con precios, cuatro del planificador por pasos, veintidós del adaptador, once de la
consulta HTTP simulada, diecinueve del planificador, seis de caché, nueve del
formulario, seis de portada, navegación y páginas informativas, tres de errores,
trece del lector CSV, ocho del resumen, once de subida, nueve de costes, trece de conexión PVPC, nueve de escenarios, dieciocho de comparación web, diecinueve de herramientas del chat, dieciséis de la herramienta de la factura, treinta y cinco de integración, consola, memoria, streaming, instrucciones y tokens del chat, diecinueve de la vista y el panel del chat, cinco del uso y el coste, doce de autenticación, ocho de periodos 2.0TD, siete de precios de un rango, catorce de cuentas de la factura, diez de la página «Mi factura» y dieciocho de la nota de las evals, su trozo trampa y los casos de la factura. Las de autenticación y las de la vista del chat usan `TestCase` y
una base temporal con usuarios ficticios; no crean cuentas en la base local. Las otras pruebas web
usan `SimpleTestCase`. El comando prepara la configuración de Django para ejecutarlas.

GitHub Actions ejecuta la instalación desde `uv.lock` y las pruebas al subir
cambios a `development` y `main`, y en pull requests hacia esas ramas. El workflow
está en `.github/workflows/ci.yml` y define las variables necesarias para las
pruebas. La clave de CI debe ser ficticia y distinta de las claves de los entornos
local y de producción.

Se comprueba que los fallos de conexión, timeout, estado HTTP y los datos no
utilizables muestran un error sin recomendación, conservan los campos y permiten
repetir la búsqueda. También se prueban cuerpos vacíos, HTML, JSON truncado,
campos ausentes, tipos inesperados y registros sin una fecha y hora válida.
Las pruebas de zona horaria cubren invierno, verano, UTC, cambios de fecha al
convertir, ausencia de desplazamiento y rechazo de días con cambio de hora.
Las pruebas de caché verifican reutilización por fecha, caducidad con un reloj
simulado y reintentos tras errores o datos incompletos. Cada prueba usa una caché
aislada para evitar resultados que dependan de pruebas anteriores.
La tabla se comprueba con precios de fuera del horario, precios negativos y el
límite de las 24:00. Los selectores entregan enteros al motor y rechazan opciones
fuera de rango y horarios inválidos.

## Estructura

```text
src/
    config/                    Configuración y rutas generales de Django
        test_runner.py         Descubrimiento de pruebas dentro de src; corta la red real
    web/
        views.py               Portada y páginas generales
        urls.py                Ruta web:portada en /
        templates/web/home.html Portada con acceso al planificador
        static/web/base.css    Estilos comunes del sitio
        static/web/home.css    Estilos propios de la portada
        static/web/info.css    Estilos compartidos de las páginas informativas
        static/web/errors.css  Estilos de la página 404
        tests/test_pages.py    Portada, navegación y enlaces del formulario
        tests/test_error_pages.py Respuestas 404 y 500
    energia/
        forms.py               Campos y validaciones del formulario
        views.py               Coordinación entre formulario, servicios y plantilla
        cache_precios.py        Reutilización temporal de precios mediante Django
        consumption_prices.py Conexión del coste con los precios diarios del PVPC
        scenario_context.py    Consulta temporal firmada para repetir comparaciones
        urls.py                Rutas de la aplicación
        servicios/
            motor.py           Cálculo independiente de Django y de la red
            adaptador_precios.py Validación y conversión de registros PVPC
            consultar_precios.py Consulta HTTP a REData
            consumption.py     Lectura, validación y resumen de consumos horarios
            costs.py           Coste por intervalo y total con precios aportados
            scenarios.py       Comparación de un desplazamiento elegido de energía
            day_summary.py     Las 24 horas del día en barato, medio y caro
        tests/                 Pruebas de servicios y web
            test_consumption.py Conversión y validación de filas de consumo
            test_consumption_summary.py Totales, cobertura y máximo horario
            test_consumption_upload.py Archivos, sesión, CSRF y resultado web
            test_costs.py      Cobertura de precios y cálculo verificable a mano
            test_scenarios.py  Conservación de energía y comparación de costes
            test_scenario_web.py Formulario, vigencia, aislamiento y resultado web
            test_consumption_prices.py Fechas, caché y coste PVPC en la web
            data/consumption_example.csv Muestra ficticia verificable a mano
        templates/energia/     Plantillas de esta aplicación
        static/energia/planner.css Estilos propios del planificador
    asistente/
        tools.py               Definición y ejecución de las herramientas del chat
        models.py              UsoChat: tokens y coste de cada pregunta, sin textos
        uso.py                 Precio del modelo, coste y tope de 20 preguntas al día
        admin.py               Usos del chat en el administrador, solo lectura
        chat.py                Recorrido pregunta, herramienta y respuesta con OpenAI
        management/commands/chat_demo.py Demostración por consola
        tests/test_tools.py    Argumentos, cálculos, errores y nombres permitidos
        tests/test_chat.py     Protocolo del SDK y límites con respuestas simuladas
        errores.py             Mensajes de errores de OpenAI para consola y web
        forms.py               Formulario de la pregunta
        tests/test_chat_command.py Configuración y errores del comando
        tests/test_views.py    Acceso, memoria en sesión, límites y errores de la web
        apps.py                Registro de la app del chat
        views.py               Página informativa sin sesión y conversación con sesión
        urls.py                Rutas asistente:chat y asistente:chat_stream
        templates/asistente/chat.html Página informativa y enlace al acceso
        templates/asistente/conversation.html Conversación y formulario
        static/asistente/chat.css Estilos de la conversación
        static/asistente/chat.js  Envío con fetch y respuesta a trozos
        static/asistente/panel.js Componente Alpine del panel lateral del chat
        templates/asistente/_conversation.html Conversación compartida por página y panel
        templates/asistente/panel.html Trozo de HTML del panel lateral
    cuentas/
        models.py              Usuario propio basado en AbstractUser
        admin.py               Registro del usuario con UserAdmin
        urls.py                Acceso y salida mediante vistas de Django
        migrations/0001_initial.py Esquema inicial del usuario
        static/cuentas/accounts.css Estilos del formulario de acceso
        tests/test_auth.py     Sesiones, redirecciones, CSRF y navegación
templates/
    base.html                  Estructura HTML compartida
    404.html                   Página no encontrada, con navegación común
    500.html                   Error interno, con HTML y estilos autónomos
    partials/                  _header.html, _footer.html, _messages.html y _price_strip.html
    registration/login.html    Formulario de acceso
docs/                          Decisiones y contexto técnico
manage.py                      Entrada para los comandos de Django
pyproject.toml                 Metadatos y dependencias del proyecto
uv.lock                        Versiones resueltas
```

Los servicios se pueden importar sin iniciar peticiones HTTP ni cargar Django.
Las vistas los utilizan y presentan el resultado. Los motivos de esta separación
están en [docs/decisiones.md](docs/decisiones.md).

`manage.py` incorpora `src/` a la ruta de importación de Python. Los comandos
Django se ejecutan desde la raíz, como antes. `config.test_runner` busca las
pruebas en `src/` por defecto y respeta las etiquetas explícitas. CI conserva
los mismos comandos desde la raíz. Los servidores WSGI o ASGI externos deberán
incluir `src/` en su ruta de importación o arrancar desde esa carpeta.

Los archivos nuevos se nombran en inglés, como los de `templates/partials/`.
Los módulos existentes conservan sus nombres durante esta reorganización.

## Interfaz y comprobación local

`src/energia/templates/energia/planner.html` extiende `templates/base.html` y
presenta formulario, resultado y tabla. La base incluye los partials compartidos.
La base carga `web/base.css`; el planificador añade `energia/planner.css`.
Los selectores muestran horas como 18:00 y el
formulario ofrece inicialmente la fecha local de hoy, sin consultar precios hasta
que se envía la búsqueda.

`src/web/templates/web/home.html` presenta la portada con estilos propios en
`src/web/static/web/home.css`. El menú común indica la página actual mediante
`aria-current`. `web:portada` y `energia:planificador` permiten generar los
enlaces con los nombres de sus apps; el formulario apunta a `/planificador/`.
La portada no consulta precios, aunque reciba parámetros de una búsqueda.

`src/energia/templates/energia/consumption.html` y
`src/asistente/templates/asistente/chat.html` usan `web/info.css`. Consumos añade
`energia/consumption.css` para la subida y el resumen; el asistente mantiene su
presentación informativa. Las pruebas comprueban acceso, contenido y navegación,
sin consultas de precios en estas páginas.

La vista prepara la tabla después de calcular correctamente. Solo incluye el
horario solicitado y marca los dos intervalos recomendados. Los importes se
muestran con cinco decimales y formato español; el cálculo mantiene los Decimal
originales. Ante errores no se muestra la tabla ni una recomendación anterior.

Se han revisado capturas de páginas renderizadas por Django con datos de prueba:
estados inicial, resultado y error en escritorio, y resultado y error en móvil,
incluidos anchos de 320 y 390 píxeles sin desbordamiento horizontal de la página.
Las búsquedas se verifican automáticamente con el cliente de pruebas de Django.
La preparación y entrega de archivos estáticos se describe a continuación.

## Archivos estáticos

El CSS fuente está repartido entre `src/web/static/web/` y
`src/energia/static/energia/`. `web/base.css` aporta paleta, tipografía,
accesibilidad, cabecera, menú y pie. Cada página añade su hoja propia:
`web/home.css`, `energia/planner.css`, `web/info.css` o `web/errors.css`.
`web/base.css` es también el design system: tokens (colores, espacios, radios y
sombras) y componentes `.btn`, `.card`, `.badge`, `.callout`, `.steps` e
`.icon-badge`. Las páginas nuevas usan esos componentes y solo añaden lo propio.
`asistente/chat.css` se carga en todas las páginas por el panel del chat.
Alpine.js 3.17.6 (MIT) está copiado en `web/vendor/`, sin CDN ni paso de
compilación; se comprobó su hash sha512 con el publicado en npm.
La página 500 incluye sus estilos para poder mostrarse sin otros recursos.
`collectstatic` reúne
los archivos de las aplicaciones en `staticfiles/`, que está excluido de Git.
El almacenamiento CompressedManifestStaticFilesStorage genera nombres con una
huella del contenido y versiones comprimidas. Las plantillas utilizan la
etiqueta static de Django para obtener la URL de la versión correspondiente.

WhiteNoise entrega estos archivos desde la aplicación con DEBUG desactivado.
Su middleware se coloca inmediatamente después de SecurityMiddleware. Para
comprobarlo localmente en PowerShell:

```powershell
$env:DJANGO_DEBUG = "false"
uv run python manage.py collectstatic --noinput
uv run python manage.py runserver --nostatic
```

Después de detener el servidor con Ctrl+C, usa `Remove-Item Env:DJANGO_DEBUG`
para volver al valor del `.env`. Este runserver es una comprobación local;
el servidor de aplicación para el despliegue sigue pendiente.

Se ha comprobado la entrega a través de la aplicación con DEBUG desactivado:
HTML y CSS devuelven HTTP 200, el HTML referencia el CSS versionado, la versión
gzip conserva su contenido y un archivo inexistente devuelve 404. El orden de
CI será instalar dependencias, preparar estáticos y ejecutar las pruebas.

## Páginas de error

Con DEBUG desactivado, Django utiliza `templates/404.html` cuando una URL no
existe y `templates/500.html` ante una excepción interna sin gestionar. La 404
comparte base y menú y enlaza al inicio y al planificador. La 500 contiene su
propio HTML y CSS, sin variables de contexto, etiquetas static ni resolución
de rutas. Ambas conservan su código HTTP y muestran un mensaje comprensible.

Para revisar la 404 localmente, usa el modo de comprobación de estáticos de la
sección anterior y visita http://127.0.0.1:8000/pagina-inexistente/. Con DEBUG
activado se muestran las páginas de diagnóstico de Django.

La 500 se verifica con una ruta exclusiva de las pruebas, sin añadir una ruta
de fallos a la aplicación. También se comprueba que siga funcionando cuando
falla un procesador de contexto y que no muestre el mensaje interno del error.

## Caché de precios de la web

`src/energia/cache_precios.py` guarda días completos con las 24 horas ya validadas.
La clave identifica PVPC, sistema peninsular, zona, formato y fecha. Cambiar el
horario reutiliza esos precios y ejecuta de nuevo el cálculo de la franja.

La política inicial es de cinco minutos desde la descarga, configurables mediante
`PRECIOS_CACHE_TIMEOUT` en `src/config/settings.py`. Leer la copia no renueva el plazo.
Al caducar se vuelve a consultar REData; si falla, la web muestra el error sin
servir la copia vencida. Los errores y precios incompletos no se guardan. Una
muestra parcial puede resolver un horario completo, pero la siguiente petición
volverá a consultar la fuente.

Se usa la [caché en memoria de Django](https://docs.djangoproject.com/en/6.1/topics/cache/#local-memory-caching)
para desarrollo: es por proceso y se pierde al reiniciar. El backend compartido
para producción queda pendiente. Esta caché evita descargas repetidas; su plazo
no certifica la fecha de última publicación de los datos en la fuente.

## Fuente de datos

- [Documentación de REData de Red Eléctrica](https://www.ree.es/es/datos/apidatos).
- Serie PVPC con identificador 1001, sistema peninsular 8741.
- El adaptador convierte de €/MWh a €/kWh dividiendo entre 1.000.
- La fecha solicitada y las horas del formulario se interpretan en Europe/Madrid.
  Los registros deben indicar su desplazamiento UTC y se convierten a esta zona
  antes de comprobar día, hora y duplicados.

## Límites actuales

- Solo admite horas enteras de un mismo día.
- Necesita precios para todas las horas del horario solicitado.
- En caso de empate, elige la primera franja.
- Rechaza registros de otro día, fuera del inicio de una hora o con horas repetidas.
- Rechaza precios ausentes, texto, booleanos, NaN e infinitos; conserva cero y negativos.
- Valida los campos utilizados de la respuesta JSON y exige una lista no vacía
  de registros con fecha y hora ISO de texto y separador T.
- No cruza medianoche. Rechaza todos los días con cambio de hora en esta versión,
  incluso si el horario solicitado queda fuera del salto, porque el motor representa
  días normales de 24 horas. La web informa de esta limitación.
- Queda pendiente revisar la antigüedad de la publicación de la fuente, distinta
  de la caducidad de cinco minutos de nuestra copia.
- La caché es local al proceso; el backend para producción se decidirá al desplegar.
- Los ajustes de Django son de desarrollo local; la preparación de producción
  sigue pendiente.

## Próximos pasos

1. Guardar los cambios revisados y comprobar la CI remota cuando se autorice su subida.
2. Pasar las evals con la API (`rag`, `horas` y `factura`) y ajustar el umbral del RAG.
3. Mostrar la respuesta del chat poco a poco (streaming).
4. Ampliar el chat hacia los consumos validados y contrastar el prototipo con otros datos; publicación y autoconsumo quedan para después.

La estructura prevista de la aplicación web está en
[docs/estructura-web.md](docs/estructura-web.md): plantilla base, menú y las
secciones Portada, Planificador, Análisis de consumos, Asistente y cuentas.
La revisión del 20-11-2026, con riesgos y una propuesta de orden, está en
[docs/revision-2026-11-20.md](docs/revision-2026-11-20.md).
