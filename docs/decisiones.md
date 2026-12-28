# Decisiones del proyecto

Actualizado: 09-12-2026. Contexto para retomar el trabajo y revisar sus motivos.

## Producto y ritmo

El objetivo es un proyecto personal de aprendizaje y portfolio sobre datos de
energía e IA aplicada, con un asistente que permita analizar consumos y comparar
escenarios con datos y supuestos comprobables. Aitor utiliza y prueba el proyecto
durante su desarrollo. La posible utilidad profesional orienta los casos de
ejemplo, sin exigir un cliente empresarial ni validar una propuesta comercial
antes de programar.

El recorrido inicial fue entorno Windows con Git y uv, motor ficticio, datos
reales y planificador web. El 20-11-2026 Aitor decide aplazar la publicación en
Google Cloud hasta disponer de un recorrido local de mayor utilidad. La prioridad
pasa a ser analizar consumos y comparar escenarios, conectar después el chat a
los servicios validados y ampliar hacia autoconsumo. El chat no depende de haber
publicado antes. La simulación solar queda como idea posterior y el asistente del
paro sigue aplazado.

Aitor avanza por pasos y comprende el motivo de cada decisión; los cambios del
asistente se hacen cuando se solicitan. Los commits solo se crean con autorización
expresa de Aitor.

Desde el 20-11-2026 la lista se mantiene en `_local/TASKS.md` y se excluye de
Git. Se actualiza al avanzar, sin crear commits específicos para registrar cada
casilla. El objetivo, los motivos técnicos y las instrucciones de uso siguen en
la documentación versionada. La lista ya está retirada del seguimiento de Git.

## Alcance de producto y criterio de entrega

La base local mantiene el motor actual de dos horas consecutivas dentro de un
mismo día, con precios PVPC peninsulares y referencia de consumo constante de
1 kW. Incluye formulario, resultado verificable, tabla, mensajes de error y una
interfaz para escritorio y móvil. La configuración de entorno, CI y WhiteNoise
ya comprobadas se conservan. Gunicorn y el despliegue se retomarán cuando se
decida publicar. El alcance se resume en README y las tareas permanecen en
`_local/TASKS.md`.

El próximo hito local propone un formato CSV horario en kWh de un único
suministro y periodos cortos de hasta una semana. Permitirá revisar consumo
total y distribución, estimar el coste de la energía con precios de las mismas
fechas y comparar un desplazamiento elegido por el usuario. Se propone PVPC
peninsular como primer modelo de precios para reutilizar los servicios actuales.
El contrato concreto del archivo se definirá antes de implementar la subida.

Se comprobará primero con datos sintéticos y cálculos manuales, después con una
muestra real anonimizada o pública cuando esté disponible. El criterio de cierre
es un recorrido local que Aitor pueda completar y verificar, errores comprensibles,
pruebas de los nuevos servicios correctas en CI y supuestos visibles. La fecha
de publicación se revisará entonces; no condiciona el desarrollo local del chat.
Otros formatos, identificación automática de aparatos, factura completa, RAG y
simulación solar quedan para fases posteriores.

Una curva agregada no identifica por sí sola qué aparatos se pueden desplazar.
Las simulaciones pedirán energía desplazable, disponibilidad y restricciones al
usuario, conservarán el consumo total y mostrarán las hipótesis. Los costes
deberán corresponder a los precios, fechas e intervalos de esa tarifa; la cobertura
de conceptos de factura se documentará en cada versión.

La incorporación de archivos requiere definir validación de formato, unidades,
zona horaria, intervalos repetidos o ausentes y tratamiento de los datos cargados.
Se decidirá la retención mínima y se limitarán los datos enviados al modelo a lo
necesario para responder. Las muestras y registros de prueba usarán datos
sintéticos o anonimizados.

Los cálculos y escenarios serán servicios Python independientes y comprobables.
El chat podrá solicitarlos mediante function calling y explicar sus resultados.
RAG se evaluará para preguntas documentales sobre autoconsumo con fuentes
oficiales. LangChain y LangGraph siguen siendo opciones de aprendizaje y
evaluación, con una decisión de adopción pendiente.

Aitor comprobará cada entrega con casos reproducibles antes de ampliarla. La
opinión de otras personas podrá aportar mejoras, sin ser un requisito de avance.

## Flujo de ramas durante el arranque

El 20-11-2026 Aitor elige trabajar directamente en `development` mientras se
prepara la primera publicación. Se mantendrán cambios pequeños y comprobaciones
antes de promover avances estables a `main`. GitHub Actions se preparará desde
`development` para ejecutar las pruebas de ambas ramas.

Tras el primer despliegue se practicarán ramas `feature/...` y pull requests.
Este orden permite aprender el flujo de integración con las dos ramas actuales
y añadir la revisión por tarea sobre una primera aplicación publicada. Los
commits del asistente siguen requiriendo autorización expresa de Aitor.

## Configuración mediante variables de entorno

La configuración obtiene `SECRET_KEY`, `DEBUG` y `ALLOWED_HOSTS` de
`DJANGO_SECRET_KEY`, `DJANGO_DEBUG` y `DJANGO_ALLOWED_HOSTS`. Solo el texto `true`,
sin distinguir mayúsculas y tras quitar espacios, activa DEBUG. Por defecto
queda desactivado. Se comunica ImproperlyConfigured si falta la clave y, con
DEBUG desactivado, si la lista de hosts está vacía.

En desarrollo se carga el `.env` de la raíz mediante python-dotenv, después de
definir BASE_DIR y antes de consultar las variables. `override=False` respeta
las variables externas, permitiendo configurar CI y el alojamiento sin depender
del archivo local. `.env` queda excluido de Git y `.env.example` conserva una
plantilla con la clave vacía. La clave se genera una vez y se conserva entre
arranques.

CI utilizará una clave ficticia identificable en su workflow y valores explícitos
de DEBUG y hosts. Las claves locales y de producción se mantienen separadas de
esa configuración. Se han comprobado los errores por clave y hosts ausentes,
la configuración de desarrollo y producción, y la prioridad del entorno sobre
el archivo local.

## Primer lector de consumos CSV

El 07-12-2026 se incorpora `energia.servicios.consumption.leer_consumos_csv`
como servicio Python independiente de Django y de la red, sin dependencias
nuevas. Recibe un flujo de texto ya abierto: permite reutilizar la función
desde archivos locales, pruebas con StringIO y, después, una subida web.
Quien abre el archivo también lo cierra; para archivos locales se usa
`encoding="utf-8-sig"` y `newline=""`.

El primer formato tiene exactamente las columnas `fecha_hora,consumo_kwh`,
separadas por comas. Cada fecha ISO con desplazamiento explícito representa
el inicio de un intervalo horario y el consumo se expresa en kWh, con punto
decimal. El lector conserva el orden y devuelve una lista de diccionarios:
`fecha_hora` como datetime normalizado a Europe/Madrid y `consumo_kwh` como
Decimal. Se rechazan archivos sin registros, filas incompletas o con columnas
adicionales, fechas inválidas o sin desplazamiento, horas no exactas y consumos
inválidos, infinitos, NaN o negativos. Se indica la fila en los errores de datos.

La muestra ficticia contiene cuatro intervalos entre las 18:00 y las 22:00
del 15-11-2026: 0,40, 1,20, 0,80 y 0,40 kWh. Se comprueba un total de
2,80 kWh y un máximo de 1,20 kWh entre las 19:00 y las 20:00. El lector
convierte las filas; el cálculo del resumen se incorpora después como servicio propio.

La primera entrega añade ocho pruebas sin Django ni red que comprueban la
muestra, las conversiones de zona horaria, cero y los errores de cabecera,
filas, fechas y consumos. En esa entrega pasan collectstatic y las 93 pruebas
del proyecto con DEBUG desactivado.

Después se amplía el lector para exigir una serie de intervalos únicos,
en orden cronológico y separados por exactamente una hora real. Se rechazan
los duplicados, incluso si usan otro desplazamiento, el desorden y las horas
ausentes, indicando la fila. El archivo debe llegar ordenado; el servicio
conserva sus filas y no las reorganiza. Solo se exige continuidad dentro del
periodo aportado, sin exigir días completos ni rellenar huecos con cero.

La identidad, el orden y las diferencias se comprueban en UTC, manteniendo
la salida en Europe/Madrid. Así, el salto de primavera no crea un hueco falso
y las dos horas locales iguales de otoño, con desplazamientos distintos,
representan intervalos consecutivos válidos. Esta compatibilidad se limita
al lector: el adaptador de precios actual sigue rechazando días con cambio
de hora y deberá revisarse antes de calcular sus costes.

Las pruebas del lector pasan a once e incluyen duplicados con distintos
desplazamientos, desorden y huecos, además de continuidad al cruzar medianoche
y en ambos cambios de hora. Pasan collectstatic y las 96 pruebas del proyecto
con DEBUG desactivado.

Se incorpora después el límite de una semana, definido como 168 horas reales
(7 × 24), desde el inicio del primer intervalo hasta el final del último.
Incluye la hora completa de la última fila y se mide por tiempo transcurrido,
también durante los cambios de hora. Como cada registro validado representa
una hora consecutiva, se admiten hasta 168 registros; al encontrar uno más,
se lanza ValueError con el número de fila, sin entregar un resultado parcial.

Dos pruebas nuevas comprueban 167 y 168 intervalos válidos y el rechazo de
169, con series de invierno, primavera y otoño. Pasan collectstatic y las
98 pruebas del proyecto con DEBUG desactivado; trece corresponden al lector.

Siguen pendientes los límites de tamaño y el tratamiento del archivo subido;
el límite de intervalos no sustituye al límite de bytes de la futura subida.
La página `/consumos/` continúa informativa; la subida, los cálculos de costes
y el almacenamiento no se incorporan aquí.

## Resumen de consumos independiente de la web

El 07-12-2026 se añade `resumir_consumos` en `servicios/consumption.py`.
Recibe la lista ordenada y continua que ya validó `leer_consumos_csv` y no
repite esa validación. Rechaza una lista vacía. Devuelve consumo total en kWh
como Decimal, número de intervalos, inicio incluido y fin excluido del periodo,
y el intervalo de mayor consumo con su inicio, fin y energía. En empate se
conserva el primero, que es el más temprano. No modifica los datos originales.

El final del periodo y del intervalo máximo se calcula añadiendo una hora en
UTC y convirtiendo a Madrid. Así se incluye la última hora completa y se
mantiene la duración real al cruzar medianoche o un cambio de hora.
El resumen se puede comprobar en la terminal y reutilizar después desde Django
y el chat. La muestra devuelve 2,80 kWh, cobertura 18:00–22:00 y máximo de
1,20 kWh entre 19:00 y 20:00. La distribución por horas/días y los costes
siguen pendientes, al igual que su presentación web.

Se añaden seis pruebas: muestra manual, ausencia de datos, empates y ceros,
un único intervalo, finales durante ambos cambios de hora y conservación
de la entrada. Pasan collectstatic y las 104 pruebas con DEBUG desactivado.

## Subida y resumen web de consumos

El 07-12-2026 se conecta el lector y el resumen a `/consumos/`. El GET sigue
siendo público; el formulario y el POST de archivos requieren sesión, según
la decisión de proteger las funciones con datos privados. El acceso conserva
`next=/consumos/` y el POST usa CSRF. Solo se admiten GET y POST.

`ConsumosForm` valida extensión `.csv`, hasta 64 KiB tanto por tamaño declarado
como por lectura acotada, y decodifica UTF-8 con o sin BOM. Devuelve texto en
`archivo` y añade `resumen` a cleaned_data al llamar a los servicios. Se usa
csv estricto; errores de estructura, filas, codificación, fechas extremas o
aritmética se presentan como errores del archivo. La vista solo controla acceso,
valida el formulario y prepara contexto. El resultado usa Decimal sin redondear.

Los datos solo se procesan para esa petición. La aplicación no guarda nombres,
archivos, filas ni resúmenes en modelos, sesión o caché. Django cierra los archivos
y elimina sus temporales al cerrar la petición. La respuesta impide caché con
no-store. El límite en bytes se comprueba después de recibir la subida; los
límites del servidor se definirán al desplegar. No se incorporan dependencias.

La plantilla conserva base y estilos compartidos, añade `energia/consumption.css`
y muestra errores junto al archivo y resumen con unidades, fechas y offsets.
Diez pruebas nuevas cubren límites de bytes, contenido y rangos inválidos,
sesión, CSRF, resultado manual y aislamiento entre peticiones. Pasan collectstatic
y 114 pruebas con DEBUG desactivado. Se revisan 16 capturas locales de los
cuatro estados a 1280, 768, 390 y 320 px sin desbordamiento de la página.
La distribución por horas/días, los costes y los escenarios siguen pendientes.

## Distribución horaria y diaria de consumos

El 07-12-2026 se amplía `resumir_consumos` con `consumos_horarios` (inicio,
fin y energía de cada intervalo) y `consumos_diarios` (fecha local de Madrid,
energía e intervalos aportados). Se conserva el orden y cada hora real,
incluyendo ceros y las dos horas locales repetidas de otoño. Los días se
agrupan por fecha local, y las sumas se mantienen como Decimal, sin modificar
la entrada. Los días parciales muestran solo sus horas aportadas, sin extrapolar.

La web presenta una tabla diaria y un detalle horario desplegable; las tablas
se pueden desplazar dentro de su contenedor en pantallas estrechas. Un filtro
de plantilla, `fecha_hora_local` en `templatetags/energy_format.py`, utiliza
strftime sobre el datetime ya normalizado para conservar su offset incluso
en horas ambiguas, donde el formato estándar de Django lo ocultaba.
La vista y el formulario siguen reutilizando el servicio sin cálculos propios.

Se prueban días parciales, ceros, conservación de energía y entrada, días
completos de 23/25 horas y las dos horas repetidas en el HTML. Pasan
collectstatic y 117 pruebas con DEBUG desactivado. Ocho capturas de la muestra
y del cambio de otoño a 1280, 768, 390 y 320 px verifican las tablas abiertas
sin desbordamiento de la página. Costes y escenarios siguen pendientes.

## Coste de la energía por intervalo

El 07-12-2026 se incorpora `servicios/costs.py` con `estimar_coste_energia`.
Recibe consumos ya validados y un diccionario de instantes UTC a precios
Decimal finitos en €/kWh. Cada consumo se cruza por instante real, sin reutilizar
un precio por su hora de reloj. Se admiten precios cero y negativos y precios
adicionales fuera del periodo, pero cada intervalo medido necesita su precio.
Un precio ausente produce error, incluso para consumo cero; no se entrega
una estimación parcial. Se devuelve coste_total_eur y detalle por intervalo,
con fecha_hora, consumo_kwh, precio_eur_kwh y coste_eur. No se modifican entradas
ni se redondean los importes a céntimos. Se controlan errores de rango decimal.

El servicio calcula consumo por precio aportado, sin obtener datos por red ni
añadir conceptos de factura. El conector tendrá que identificar el modelo y
la fuente de precios. En este paso solo se comprueba con precios ficticios:
la muestra de cuatro horas cuesta 0,3480 €. El manual (`docs/manual.md`) contiene la cuenta manual
y el comando para repetirla. La conexión PVPC y la interfaz de costes siguen
pendientes. Nueve pruebas cubren la cuenta, cobertura, fechas, horas repetidas,
precios inválidos, cero/negativos, entrada vacía, conservación y rango decimal.
Pasan collectstatic y las 126 pruebas con DEBUG desactivado, sin dependencias nuevas.

## Lenguaje del frontal

Aitor pide que los textos de la web sean siempre comprensibles para quien la
utilice. Se emplearán palabras cotidianas, unidades visibles y explicaciones
cortas junto al resultado. Los detalles de implementación quedan en la
documentación técnica. Para el coste se usará «Coste estimado de la energía»,
con la procedencia de los precios, lo que cubre el importe y la aclaración de
que no representa una factura completa. Si no puede calcularse, se explicará
el motivo sin presentar un cero como resultado ni ocultar el análisis de consumo.

## Conexión de consumos con PVPC peninsular

El 07-12-2026 se incorpora `consumption_prices.py` fuera de `servicios/` porque
coordina la caché de Django con el cálculo independiente. `estimar_coste_pvpc`
recibe consumos validados, consulta cada fecha local una vez, convierte las
horas a instantes UTC y llama a `estimar_coste_energia`. Reutiliza el conector
actual REData (serie 1001, Península 8741) y su conversión de €/MWh a €/kWh.
Las 168 horas pueden abarcar ocho fechas; los días con cambio de hora se
rechazan antes de consultar por la limitación conocida del adaptador diario.

El formulario añade `estimar_pvpc`, una opción desmarcada por defecto. Permite
analizar solo consumos o elegir explícitamente PVPC peninsular como referencia,
sin asumir que sea la tarifa contratada. Conserva los registros validados en
cleaned_data para evitar leer el CSV dos veces. La vista pide el coste solo si
el archivo es válido, hay sesión y se ha marcado la opción.

El resultado se titula «Coste estimado de la energía» e identifica la fuente y
el modelo. Incluye consumo por precio de energía PVPC con sus peajes y cargos;
no incorpora potencia, alquiler de contador ni impuestos. Se ha contrastado
el alcance con [Red Eléctrica](https://www.ree.es/es/operacion/sistema-electrico/pvpc)
y [ESIOS](https://www.esios.ree.es/). El usuario puede desplegar el cálculo por
hora. El total se presenta con dos decimales, redondeando solo al mostrarlo;
el servicio y el detalle no redondean a céntimos.

Los errores de red, cobertura y cambio de hora se presentan con lenguaje
cotidiano sin perder resumen ni desgloses. No se entrega un coste parcial ni se
presenta cero como sustituto de un error. No se guarda información personal en
la caché: sigue conteniendo solo precios públicos. No se añaden dependencias.

Trece pruebas nuevas cubren fechas y zonas, ocho fechas en una semana,
cobertura incompleta, caché real con HTTP simulado, elección del modelo, fallos,
costes cero/negativos, aislamiento y CSRF. Pasan collectstatic y 139 pruebas
con DEBUG desactivado. La comprobación manual independiente con la API real
para la muestra del 15-11-2026 da 0,6556240 € (0,66 € en pantalla). Se revisan
16 capturas locales de formulario, resultado y errores a cuatro anchuras.
La comparación de escenarios permanece pendiente.

## Primer comparador de desplazamiento de energía

El 07-12-2026 se añade `servicios/scenarios.py` con `comparar_desplazamiento`.
Recibe consumos validados, precios por instante UTC, origen y destino con
desplazamiento explícito y una cantidad Decimal finita y positiva en kWh.
Las dos horas deben ser distintas y pertenecer al archivo; se puede mover
hasta toda la energía del origen. Se conserva el orden y se trabaja sobre
copias, sin modificar consumos ni precios originales.

Se resta del origen y se suma al destino, comprobando la cantidad transferida
y la conservación del total para evitar pérdidas por precisión decimal.
Después se aplica `estimar_coste_energia` a ambos casos con los mismos precios.
Devuelve coste_actual_eur, coste_simulado_eur, ahorro_eur, consumos_simulados,
energia_desplazada_kwh y las fechas originales de origen y destino. El ahorro
es original menos simulado; puede ser positivo, cero o negativo. Se conserva
el cálculo sin redondear a céntimos. Faltas de precios y errores de rango
producen ValueError, sin una comparación parcial.

La simulación supone una cantidad que el usuario puede desplazar; no identifica
aparatos ni modela límites de potencia. La primera versión permite un único
movimiento entre dos intervalos existentes, también de fechas diferentes.
La elección de disponibilidad y cantidad y la comparación web siguen pendientes;
al conectarlas deberá reutilizarse la misma serie de precios para ambos casos.

El ejemplo ficticio mueve 0,40 kWh de 18:00 a 20:00: mantiene 2,80 kWh y pasa
de 0,3480 € a 0,3000 €, con una diferencia de 0,0480 € a favor del cambio.
Nueve pruebas cubren cambios parciales/totales, empeoramiento o empate,
cantidades y horas inválidas, energía insuficiente, horas repetidas de otoño,
precios incompletos, entrada vacía, precisión y conservación de las entradas.
Pasan collectstatic y 148 pruebas con DEBUG desactivado, sin red ni dependencias
nuevas. El manual (`docs/manual.md`) incluye la cuenta y el ejemplo ejecutable.

## Comparación web sin historial de consumos

El 07-12-2026 se conecta el comparador a `/consumos/`. Tras obtener una
estimación PVPC válida se presenta `DesplazamientoForm`: dos horas del archivo,
una cantidad positiva de energía y la indicación de que esa parte del consumo
puede moverse. Se muestran consumos originales en las opciones. Se admite coma
o punto decimal, hasta seis decimales y seis cifras enteras, y se comprueba
que las horas sean diferentes y la cantidad no supere la disponible.

Para repetir cambios sin reenviar el CSV y sin guardar historial, se añade
`scenario_context.py`. La página incluye un campo oculto con consumos y precios
de la estimación, serializados como fechas ISO y cadenas Decimal. Se firma y
comprime con Django, con usuario, versión y fecha de emisión. La firma detecta
alteraciones; no cifra el contenido. No contiene el nombre del archivo ni se
guarda en sesión, modelos o caché. Se limita a 150.000 caracteres y 168 filas;
se comprueba la misma cuenta y una vigencia de 15 minutos antes de revalidar
los consumos y reconstruir precios. Una consulta no válida pide volver a subir.

Cada POST de comparación usa los precios originales, sin consultar de nuevo
la API, y parte siempre de los consumos originales. No acumula desplazamientos
ni renueva la vigencia. Se mantiene la sesión y CSRF obligatorios y no-store.
El formulario recoge entradas; el comparador calcula y la vista prepara la
presentación, con resultados y tabla de las dos horas antes/después.

El frontal distingue ahorro, aumento y empate. Para diferencias inferiores a
un céntimo evita anunciar un cambio de 0,00 €. Explica que los importes se
muestran redondeados y la diferencia se calcula antes de redondearlos. Se
conserva el análisis ante errores del formulario. Se declara que la simulación
supone un cambio posible para el usuario y el aparato, sin modelar su potencia.

Dieciocho pruebas nuevas cubren campos, formato decimal, firma, otra cuenta,
caducidad, 168 horas, resultados, repetición desde el original, CSRF y ausencia
de persistencia o nuevas consultas. Pasan collectstatic y 166 pruebas con
DEBUG desactivado. Se revisan 24 capturas de seis estados a cuatro anchuras.
La comprobación manual con API real y el CSV ficticio, moviendo 0,40 kWh de
19:00 a 21:00, mantiene 2,80 kWh y pasa de 0,6556240 € a 0,6450480 €.
La selección usa índices internos y la salida se explica en fechas y horas.
La comprobación personal de Aitor queda confirmada el 09-12-2026. El contraste
con otros datos y la integración de los últimos cambios en CI siguen pendientes.

## Validación local y primer paso del chat

El 09-12-2026 Aitor confirma que ha probado el recorrido completo en el
navegador: subida CSV, coste PVPC y comparación de horario funcionan. Se
registran las comprobaciones personales del bloque 5. No se da por comprobada
la CI remota de cambios que todavía no se han guardado ni subido. La muestra
real o pública de consumo sigue pendiente cuando esté disponible.

Aitor elige continuar con el chat en local antes de publicar en Google Cloud.
El primer alcance es planificar dos horas consecutivas de un mismo día a partir
de fecha y horario. No se amplía todavía a otras duraciones, medianoche,
consumos privados, preguntas documentales o costes reales de aparatos. El coste
que devuelve esta herramienta es la referencia existente de 1 kW durante dos horas.

`asistente/tools.py` define `buscar_franja_barata` con un esquema JSON y expone
`ejecutar_herramienta(nombre, argumentos)`. Solo acepta el nombre permitido y
un diccionario con fecha ISO exacta y horas enteras; rechaza booleanos, tipos
incorrectos, propiedades adicionales y horarios sin dos horas disponibles.
La validación se realiza en el servidor antes de consultar la caché diaria.
La franja y el coste proceden de `buscar_mejor_franja`, con los mismos precios
del planificador. La salida incluye fecha, zona, unidades, fuente, alcance y
Decimal como texto para evitar su conversión implícita a float.

Los errores son datos estructurados sin cifras inventadas ni detalles internos.
No se ejecutan nombres arbitrarios, ni se usa eval, ni hay consultas al importar.
Se añaden seis pruebas con precios simulados; pasan collectstatic y 172 pruebas
con DEBUG desactivado. No se añaden dependencias ni se hacen llamadas a modelos.

Este paso prepara el contrato y ejecutor Python de la primera herramienta.
El SDK, el proveedor y el bucle real de function calling siguen pendientes;
`/asistente/` permanece informativa. El siguiente paso requiere elegir la
integración y revisar costes y claves antes de acordar dependencias. El modelo
explicará los resultados de herramientas, manteniendo los cálculos en Python.

## Primera integración con OpenAI por consola

El 09-12-2026 Aitor aprueba OpenAI y su SDK oficial. Se añade `openai` con uv;
queda instalada la versión 3.66.0 y sus dependencias en `uv.lock`, sin cambiar
las versiones anteriores del proyecto. No se añaden LangChain ni LangGraph.
Para empezar se elige `gpt-6-luna`, configurable mediante `OPENAI_MODEL`, por
su coste en este caso acotado. La ficha oficial publica a esa fecha 0,10 USD
por millón de tokens de entrada y 0,50 USD por millón de salida, en estándar
y contexto corto. No se presupone que una suscripción de ChatGPT cubra la API.

`chat.py` implementa el recorrido con la API Responses. Recibe el cliente como
argumento para probarlo sin red. La primera petición anuncia la herramienta con
esquema estricto y permite que el modelo pida aclaraciones o solicite ejecutarla.
El servidor valida mediante el ejecutor existente y devuelve su resultado como
`function_call_output` con el mismo `call_id`. Conserva todos los elementos de
la salida, incluido razonamiento cifrado, en el historial local de esa pregunta.
La segunda petición no permite herramientas adicionales y redacta el resultado.

Para mantener el alcance comprensible se limita a una ejecución de herramienta
y dos peticiones al modelo; una respuesta incompleta o múltiples llamadas se
detienen antes de ejecutarlas. Se limita la pregunta a 4.000 caracteres y la
salida a 1.500 tokens por petición. No se fuerza una configuración de razonamiento
común a todos los modelos. El cliente tiene timeout
de 30 segundos por petición y cero reintentos automáticos. Estos límites no
constituyen un presupuesto monetario de cuenta ni un límite de tiempo total.
Todavía no hay conversación entre ejecuciones ni acceso desde la web al modelo.

`manage.py chat_demo` muestra por separado la llamada, los datos calculados en
Python y el texto del modelo. Las instrucciones exigen usar la herramienta para
cifras energéticas, pedir datos ausentes y explicar el alcance de 1 kW. Las
pruebas comprueban el protocolo y la transferencia exacta de cifras; no verifican
semánticamente cualquier respuesta futura. La consulta real y la evaluación de
fidelidad, aclaraciones y peticiones fuera de alcance quedan pendientes.

La clave se lee solo al ejecutar el comando. Se documenta `OPENAI_API_KEY` vacía
en `.env.example`, sin leer ni modificar el `.env` privado. La web y las pruebas
funcionan sin clave. La API recibe pregunta y resultado, sin CSV ni datos de
cuenta. Se usa `store=False`, sin persistencia de conversación en la aplicación;
no se presenta esta opción como garantía de retención cero del proveedor.

Trece pruebas nuevas cubren el SDK real con transporte HTTP simulado, historial,
call_id, salida Decimal, errores, límites y configuración privada del comando.
Pasan collectstatic y 185 pruebas con DEBUG desactivado; ninguna usa red real
ni genera gasto. No se hace commit ni push en este paso.

Fuentes consultadas:
[function calling](https://developers.openai.com/api/docs/guides/function-calling),
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna),
[SDK Python](https://github.com/openai/openai-python) y
[facturación](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform).

## Compatibilidad del modelo y diagnóstico de errores de API

El 09-12-2026 Aitor prueba el comando con `gpt-4o-mini` y recibe el error genérico
de la API. Se detecta que nuestra implementación enviaba `reasoning.effort=low`
a cualquier modelo, aunque GPT-4o mini no es un modelo de razonamiento. Es una
incompatibilidad del código; el mensaje inicial no permite confirmar si fue la
causa exacta del fallo real, porque ocultaba el estado y los parámetros del error.

Se retiran `reasoning` e `include` de la petición común. Se usan los valores
predeterminados del modelo; con `store=False`, los modelos de razonamiento
actuales devuelven el contenido cifrado necesario sin pedirlo mediante `include`.
Se sigue conservando la salida completa entre las dos peticiones. No se cambia
el modelo configurado por Aitor, ni se lee o modifica su `.env`.

El comando diferencia errores HTTP 400, 401, 403, 404, 429 y fallo del servicio,
además de los problemas de conexión. Distingue la cuota insuficiente de otros
límites y muestra únicamente nombres de parámetros previamente permitidos.
No imprime el cuerpo arbitrario del error ni credenciales. Esto permite corregir
la causa concreta si la próxima consulta sigue fallando, sin probar cambios a ciegas.

Dos pruebas nuevas comprueban la petición del SDK sin parámetros de razonamiento
para GPT-4o mini y los mensajes HTTP con errores simulados. Pasan collectstatic
y 187 pruebas. Queda repetir la consulta real; no se hace commit ni push.
Fuentes: [Responses](https://developers.openai.com/api/reference/resources/responses/methods/create),
[GPT-4o mini](https://developers.openai.com/api/docs/models/gpt-4o-mini) y
[razonamiento sin respuestas almacenadas](https://developers.openai.com/api/docs/guides/reasoning#preserve-reasoning-without-stored-responses).

## Modo aprendizaje, evals y chat web con memoria

El 09-12-2026 Aitor adopta un modo aprendizaje (reglas en `CLAUDE.md`): él escribe
el núcleo de IA y los conceptos se apuntan en `APRENDIDO.md`. Como práctica,
`aprendizaje/chat_minimo.py` llama a la API Responses sin frameworks.

Antes de cambiar el chat se crea un examen con el modelo real: `evals/casos.json`
y `evals/ejecutar.py`. Fija los precios con valores ficticios para que la nota
dependa solo del comportamiento del bot. No compara texto exacto: comprueba si
se llama a la herramienta, con qué argumentos y qué cifras aparecen o no. Nota
base del 09-12-2026: 7/7 con el modelo configurado por Aitor.

`/asistente/` ofrece el chat solo con sesión iniciada, para que nadie gaste la API
sin cuenta; sin sesión sigue siendo informativa. La memoria se guarda en la sesión
de Django y contiene solo preguntas y respuestas de texto: las llamadas a
herramientas y el razonamiento cifrado no son JSON serializable, ocupan mucho y
la siguiente pregunta vuelve a llamar a la herramienta si necesita cifras.
Se conservan los últimos 10 mensajes (ventana: acota el coste de cada petición) y
se admiten 20 preguntas por conversación (tope: acota el gasto total; desde el
23-12-2026 es por usuario y día, ver «Coste y tope diario»). Tras una
respuesta se redirige para que recargar no repita la consulta; ante un error la
memoria no cambia. Los mensajes de error de OpenAI pasan a `asistente/errores.py`,
compartido por la consola y la web.

La respuesta web llega a trozos (streaming). `chat.py` pasa a ser un recorrido con
generadores: el mismo código sirve sin stream (consola, evals) y con stream, donde
`yield from` reenvía los trozos y el `return` entrega la respuesta completa.
`/asistente/stream/` responde con NDJSON (una línea JSON por trozo, error o fin):
es más simple que SSE para un POST con CSRF y se lee con `fetch`. La sesión se
guarda a mano al final del generador, porque el middleware ya ha terminado cuando
se envía el cuerpo; si falla a mitad se manda una línea de error y no se guarda
el turno. Es una mejora progresiva: sin JavaScript sigue el formulario normal.

## Recorrido lineal, design system y Alpine.js

El 09-12-2026 Aitor ve la web liosa: cuatro pestañas del mismo nivel, ninguna
dice por dónde empezar y la portada marcaba como «Previsto» lo que ya funcionaba.
El problema era el recorrido, no la tecnología del CSS:

- La portada pregunta «¿qué quieres saber?» y ofrece dos caminos con nombre de
  tarea: «Voy a encender un aparato» (Horas baratas) y «Quiero revisar lo que
  gasto» (Mis consumos). Avisa antes de empezar de que solo sirve con tarifas que
  cambian cada hora (PVPC o indexadas), porque con precio fijo mover consumo no
  ahorra nada. Añade consejos generales y una nota para empresas (3.0TD).
- El menú baja a tres secciones. El chat deja de ser una pestaña y pasa a ser un
  ayudante disponible en todas las páginas: un panel lateral que se abre con
  «Preguntar». `/asistente/` sigue existiendo para quien no tiene JavaScript.
- Mis consumos muestra los pasos 1 → 2 → 3 y explica de dónde sacar el archivo.

Se descarta Tailwind por ahora: añade un paso de compilación (Node o su
ejecutable) que afecta a CI y a `collectstatic`, y el aspecto profesional se
consigue igual ordenando el CSS. `web/base.css` pasa a ser el design system:
tokens y componentes reutilizables. Tailwind y React quedan como mejora futura.

Se adopta Alpine.js para el panel: es un único archivo, sin compilación, y se
copia en `web/vendor/` con versión fija y hash comprobado, para no depender de
un CDN. El panel pide `/asistente/panel/`, un trozo de HTML que reutiliza la
plantilla de la conversación, y `chat.js` se activa dentro. No hay CSP; si se
añade, la versión normal de Alpine necesitará su variante compatible con CSP.

## Motor determinista separado de la web

`src/energia/servicios/motor.py` solo calcula. Recibe precios como Decimal en €/kWh
y un horario [inicio, fin) con horas enteras de un mismo día. Devuelve la hora
de inicio y el coste mínimo de dos horas consecutivas. En empate conserva la
primera franja porque solo sustituye el mínimo ante un coste estrictamente menor.

La suma de precios representa euros para un aparato de 1 kW constante durante
dos horas: consume 1 kWh en cada hora. No representa el precio medio, el consumo
variable de cualquier aparato ni una factura completa.

La función no necesita Django ni internet. Esto permite comprobarla con números
pequeños y reutilizarla desde la web y, después, desde un chat.

## Consulta y adaptación separadas

`consultar_precios.py` solicita el PVPC peninsular a REData y selecciona la serie
por su ID 1001. `adaptador_precios.py` comprueba fechas, rechaza registros fuera
del inicio de una hora y evita sobrescribir horas repetidas. Convierte €/MWh
a €/kWh mediante Decimal y división entre 1.000.

El adaptador exige precios numéricos finitos: int, float o Decimal. Rechaza el
campo ausente, null, texto, booleanos, NaN e infinitos con ValueError para que
la vista pueda mostrar su mensaje de datos no utilizables. Los booleanos se
comprueban expresamente porque bool hereda de int en Python. Cero y los precios
negativos siguen siendo válidos; esta comprobación se hace antes de operar.

La conversión se puede probar sin acceder a la API. Los errores HTTP y de espera
se propagan hasta quien llama; la vista los convierte en mensajes del formulario.
La consulta comprueba que la raíz JSON sea un objeto, included una lista y cada
serie tenga un ID de texto o entero. Para el PVPC exige un objeto attributes.
El adaptador exige que values sea una lista no vacía de objetos con datetime
como texto ISO con separador T, incluyendo una hora interpretable. Los metadatos
que no se utilizan no son obligatorios.

Estas comprobaciones se hacen antes de acceder a cada campo. Así se comunica
ValueError ante datos inesperados sin capturar indiscriminadamente otros errores
del programa. Los cuerpos vacíos, HTML y JSON truncado ya producen ValueError al
decodificar la respuesta. La vista conserva la búsqueda y muestra el error de datos.

## Normalización de zona horaria

La fecha pedida y las horas del formulario son locales de Europe/Madrid. El
adaptador exige un desplazamiento UTC explícito en cada registro, interpreta el
instante con datetime.fromisoformat y lo convierte con astimezone y ZoneInfo.
Después comprueba fecha, hora exacta y duplicados. Nunca presupone la zona del
equipo para una marca temporal sin desplazamiento.

Esto permite aceptar, por ejemplo, las 23:00 UTC del día anterior como las 00:00
del día pedido en invierno. Los desplazamientos de verano e invierno proceden
de la base IANA, sin fijar manualmente UTC+1 o UTC+2. Django usa la misma zona
en TIME_ZONE y conserva USE_TZ=True.

Se declara tzdata como dependencia directa para que los servicios funcionen
también en Windows, donde no siempre hay una base IANA del sistema disponible.
Véase la [documentación de zoneinfo](https://docs.python.org/3/library/zoneinfo.html).

La primera versión rechaza los días con cambio de hora, detectando la diferencia
de desplazamiento entre el principio y el final del día local. El motor actual
representa horas enteras 0–23; aceptar días de 23 o 25 horas podría dar resultados
con una hora inexistente o perder una hora repetida. Dar soporte completo a esos
días requiere representar intervalos con instantes y duración real, y queda para
un paso posterior. La limitación aparece en la página y se prueba desde la web.

## Organización dentro de la app energia

El código se agrupa en `src/energia/servicios/`, y las
pruebas en `src/energia/tests/`. Hay una sola aplicación de dominio por ahora; las
subcarpetas permiten encontrar cada pieza sin introducir otra herramienta.

`forms.py` valida la entrada de la web; `views.py` coordina los servicios;
`templates/energia/` presenta la respuesta. `config/` conserva la configuración
general de Django dentro de `src/`. Los paquetes de servicios no importan Django.

`src/energia/cache_precios.py` integra la caché de Django por encima de la consulta.
Así la descarga, la adaptación y el cálculo siguen siendo reutilizables sin
configuración web. La vista llama a obtener_precios_con_cache y luego al motor.

Los módulos se siguen importando como `energia`, y las rutas de patch conservan
ese nombre. Los ejemplos se ejecutan desde la raíz mediante
`uv run --directory src python -m energia.servicios.motor` y
`uv run --directory src python -m energia.servicios.consultar_precios`.

## Formulario GET

La búsqueda consulta información sin modificar registros de negocio. GET conserva
fecha y horario en la URL para repetir o compartir la búsqueda. Primero se valida
el formulario; una petición vacía o inválida no debe consultar precios.

## Caché diaria y caducidad

La web reutiliza precios de un día completo durante 300 segundos desde su
descarga. Es una política inicial de desarrollo, configurable con
PRECIOS_CACHE_TIMEOUT, sin renovar el plazo en cada lectura. La clave identifica
el indicador 1001, sistema 8741, Europe/Madrid, versión del formato y fecha.
El resultado de la recomendación se calcula para cada horario.

Se guarda únicamente un diccionario con las 24 horas, después de la validación
del servicio. Una respuesta parcial se entrega al motor para que compruebe el
horario solicitado, pero no se guarda; esto permite volver a consultar si la
fuente completa los datos. Las excepciones tampoco se guardan. Si una copia
caduca y falla la actualización, se muestra el error en lugar de servir esa copia.

LocMemCache permite practicar este comportamiento sin instalar otro servicio.
La copia es temporal y por proceso; antes de publicar con varios procesos habrá
que decidir un backend compartido. La caducidad de la copia no equivale a validar
la fecha de última publicación de REData. Referencia:
[caché de Django](https://docs.djangoproject.com/en/6.1/topics/cache/).

## Presentación de la búsqueda

La interfaz utiliza plantillas de Django y CSS dentro de la aplicación, con
tipografías locales y SVG decorativos sencillos. Esto mantiene el arranque con
las herramientas Python existentes. Los estilos se descubren mediante staticfiles
en `src/web/static/web/` y `src/energia/static/energia/`, con el mismo criterio
de nombres que las plantillas.

Las horas se muestran como opciones legibles con TypedChoiceField y coerce=int.
El motor sigue recibiendo enteros; el formulario valida la pertenencia a las
opciones y la relación entre inicio y fin. La fecha inicial usa timezone.localdate
para seguir Europe/Madrid. LANGUAGE_CODE se cambia a es para presentar importes
y errores con formato español. Referencia:
[campos de formulario](https://docs.djangoproject.com/en/6.1/ref/forms/fields/#typedchoicefield).

La vista prepara detalle_precios después de un cálculo correcto: un registro
por intervalo del horario solicitado, con precio e indicador de selección.
La plantilla destaca los dos intervalos elegidos y muestra la referencia de
1 kW constante durante dos horas. El formato visual de cinco decimales no
modifica los Decimal con los que se calcula. Ante errores la lista queda vacía.

Los controles tienen etiquetas, ayudas y mensajes asociados; hay foco visible,
enlace para saltar al formulario y una tabla con encabezados y selección textual.
La adaptación móvil se ha revisado en el navegador con capturas de HTML generado
por Django y datos de prueba. Las capturas y perfiles temporales están en
`_local/ui_preview/`, excluido de Git. Las pruebas funcionales utilizan el cliente
de Django y las consultas simuladas, sin depender de la API en la revisión visual.

## Archivos estáticos para el despliegue

WhiteNoise se incorpora para entregar los estáticos desde la aplicación con
DEBUG desactivado. La posición prevista de su middleware es inmediatamente
después de SecurityMiddleware. STATIC_ROOT apunta a `BASE_DIR / "staticfiles"`,
una carpeta generada y excluida de Git; los fuentes permanecen en las aplicaciones.

STORAGES conserva FileSystemStorage para el alias default y utiliza
CompressedManifestStaticFilesStorage para staticfiles. El proceso de collectstatic
prepara el manifiesto, los nombres con huella del contenido y la compresión gzip.
Por eso se ejecutará en CI después de instalar dependencias y antes de las pruebas.

La comprobación local con DEBUG desactivado verifica respuesta 200 de HTML y CSS,
referencia a la URL versionada, coincidencia del contenido original, respuesta
gzip, cabecera de caché inmutable y 404 para un archivo ausente. Runserver con
--nostatic sirve como comprobación manual; el servidor del despliegue se preparará
en un paso posterior. Referencia:
[WhiteNoise con Django](https://whitenoise.readthedocs.io/en/stable/django.html).

## Dependencias y comprobaciones

uv gestiona `pyproject.toml` y `uv.lock`. La instalación actual usa Python 3.15.2
y Django 6.1.3. `.venv`, la base SQLite local y los documentos de `_local/` se
excluyen de Git. `cuentas.Usuario` es el modelo propio de usuario; todavía no
se almacenan consumos ni los precios consultados en tablas de negocio.

Las pruebas se ejecutan con `python manage.py test`. Son 85: motor (6), adaptador
(22), consulta HTTP (11), planificador (16), caché (6), formulario (3) y portada y
navegación y páginas informativas (6), errores (3) y autenticación (12).
Las llamadas externas se simulan para comprobar
éxitos y errores sin depender de la disponibilidad de REData. Las pruebas de
la web utilizan SimpleTestCase salvo las de cuentas, que usan TestCase con
usuarios ficticios y una base temporal aislada de la base local.

Las pruebas web incluyen fallos de conexión, timeout, estado HTTP 503 y errores
de validación del servicio. También comprueban precios vacíos o incompletos con
el motor real, la conservación de los campos y una búsqueda correcta después
de un fallo. Una prueba adicional recorre la consulta y el adaptador reales con
una respuesta HTTP simulada que contiene precios inválidos, incluido 1e999,
que el lector JSON convierte en infinito. La web muestra el error sin producir
una recomendación. También se comprueba el recorrido con cuerpos vacíos, HTML,
estructuras JSON inesperadas y registros sin fecha de texto, sin mostrar un error 500.
Las pruebas de normalización verifican los resultados de invierno y verano, el
cambio de fecha entre UTC y Madrid, los duplicados tras convertir y el rechazo
de registros sin zona y días con cambio de hora. La muestra real mantiene 20–22
y 0,44651 euros aunque sus marcas se expresen en UTC.

Las pruebas de caché utilizan un backend en memoria aislado y simulan el reloj,
sin dormir. Comprueban que leer no prolongue la caducidad y que no se guarden
errores ni datos parciales. Un recorrido web prueba dos horarios distintos con
una sola descarga, y otro recupera un día completo después de una respuesta parcial.
Las pruebas de presentación comprueban que la tabla solo incluye el horario
pedido y destaca dos intervalos, incluyendo precios negativos y el límite de
medianoche. Los campos horarios se prueban con límites válidos e inválidos para
conservar el contrato del motor al usar selectores.

## Estructura de la aplicación web

El 20-11-2026 Aitor aprueba pasar de una única plantilla a una aplicación con
plantilla base común, menú y las secciones Portada, Planificador, Análisis de
consumos, Asistente y cuentas de usuario. Cada sección puede llegar ahora o con
su hito. Las páginas de funciones futuras explicarán qué harán, sin simular
datos. La implementación la hace Aitor por pasos.

Se mantiene una sola app de dominio, `energia`, para el planificador y los
consumos. Se añaden tres apps:

- `web`: portada y páginas generales.
- `asistente`: el chat. No calcula; llama a los servicios de `energia`.
- `cuentas`: modelo de usuario propio, definido antes de la primera migración.

Las plantillas comunes van en `templates/` y cada app conserva las suyas. El
detalle, el orden de los pasos y sus comprobaciones están en
[estructura-web.md](estructura-web.md).

El paso 2 incorpora `web` con `web:portada` en `/` y el planificador pasa a
`/planificador/`, con nombre `energia:planificador` y plantilla `planner.html`.
`app_name` distingue las rutas de cada app. La portada presenta las funciones y
no consulta precios, incluso si recibe parámetros de una búsqueda antigua.
El menú compartido enlaza ambas páginas y marca la actual con `aria-current`;
la etiqueta PVPC y «Cómo funciona» quedan dentro del planificador.

El paso 3 separa los estilos comunes en `web/base.css` y los del planificador en
`energia/planner.css`; `web/home.css` conserva los estilos propios de la portada.
La base carga primero la hoja común y cada plantilla añade la suya mediante
el bloque `estilos`. Se conservan las declaraciones, la especificidad y el
orden de las reglas móviles y de movimiento reducido. El antiguo `estilos.css`
se retira de los fuentes. Las seis capturas de portada y resultado, a 1280,
390 y 320 px, son idénticas a las anteriores tras la separación.

Las pruebas de páginas generales verifican la navegación, la separación de la
portada y el destino del formulario; las pruebas de energía mantienen cálculo y errores.

El 07-12-2026 se completa el paso 4: `/consumos/` se mantiene en `energia`, con
la vista `consumos` y `consumption.html`; `/asistente/` pertenece a la nueva app
`asistente`, con la vista `chat` y `chat.html`. Ambas son páginas informativas
públicas, con el estado «En desarrollo», alcance previsto y un enlace al
planificador. El procesamiento de CSV y las llamadas a modelos siguen en sus
hitos funcionales. Las nuevas vistas solo renderizan sus plantillas.

Los estilos de ambas páginas se comparten en `web/info.css`; el menú y la
portada enlazan las cuatro secciones. Se amplían las pruebas de navegación y
se añaden dos casos para comprobar contenido, ausencia de controles de entrada
y consultas, incluso al recibir parámetros del planificador. Las cuatro páginas
se revisan a 1280, 390 y 320 px sin desbordamiento horizontal.

La revisión del proyecto del 20-11-2026 está en
[revision-2026-11-20.md](revision-2026-11-20.md). Sus recomendaciones, como
adelantar un chat mínimo sobre el planificador, siguen pendientes de decisión.

## Páginas de error con DEBUG desactivado

El 07-12-2026 se completa el paso 5 utilizando los handlers predeterminados de
Django. `templates/404.html` extiende la base, carga `web/errors.css` y ofrece
enlaces al inicio y al planificador. Conserva HTTP 404 sin mostrar el contenido
de la excepción ni la dirección solicitada.

`templates/500.html` es autónoma: incluye HTML y CSS, un mensaje genérico y un
enlace literal a `/`. No utiliza variables, static, url, includes ni la base.
Django renderiza esta plantilla sin RequestContext; esa independencia permite
mostrar el error incluso si falla un procesador de contexto de la página original.

Las tres pruebas comprueban un 404 real, un 500 provocado en una URL exclusiva
de pruebas y un fallo de un procesador de contexto. Se conservan los estados
HTTP y no se revela el mensaje interno. La configuración de rutas de la
aplicación no incorpora ninguna URL para provocar fallos. Ambas páginas se
revisan a 1280, 390 y 320 px sin desbordamiento horizontal.

## Usuario propio y autenticación

El 07-12-2026 se completa el paso 6 con `cuentas.Usuario(AbstractUser)` y
`AUTH_USER_MODEL = "cuentas.Usuario"`, definidos antes de la primera migración.
Se comprueba que SQLite no tiene tablas y se aplica la migración sin borrar
el archivo. El modelo queda registrado con UserAdmin. Las cuentas se crean
manualmente mediante `createsuperuser` o el administrador, con las credenciales
introducidas en la terminal o la web.

Se publican explícitamente LoginView y LogoutView en `/cuentas/login/` y
`/cuentas/logout/`, conservando los nombres `login` y `logout`. Esta entrega
usa esas dos vistas de Django en lugar de incluir todo `django.contrib.auth.urls`:
así no se exponen rutas de contraseña cuyos formularios todavía no existen.
`registration/login.html` extiende la base y carga `cuentas/accounts.css`.
El acceso y la salida redirigen por defecto a `web:portada`; Django valida el
destino `next` solicitado.

La cabecera ofrece «Entrar» al visitante y un formulario POST con CSRF para
«Salir» al usuario autenticado. Estos controles quedan fuera del menú de
las cuatro secciones. Las páginas actuales siguen siendo públicas; se
protegerán las funciones con datos privados o llamadas al modelo cuando se
incorporen. No hay registro público en esta entrega.

Las doce pruebas de cuentas verifican el modelo y su registro, credenciales,
sesiones, destinos internos y externos, salida por POST, CSRF y navegación
anónima y autenticada. Se comprueban las migraciones, 85 pruebas y 16 capturas
a 1280, 768, 390 y 320 px sin desbordamiento horizontal.

SQLite sigue siendo el backend local. PostgreSQL queda para evaluar y preparar
como un paso separado antes del despliegue; no se añaden dependencias ahora.

## Código en src y punto de entrada en la raíz

El 20-11-2026 Aitor aprueba agrupar `config/` y las apps en `src/`, dejando
`manage.py` y `templates/` en la raíz. `.env`, SQLite y `staticfiles/` también
siguen en la raíz. `BASE_DIR` usa `parents[2]` desde `src/config/settings.py`.

`manage.py` añade `src/` a la ruta de importación antes de iniciar Django.
`src/` es un directorio de código, sin `__init__.py`: los paquetes siguen
llamándose `config` y `energia`. Se conserva `package = false` y no se añaden
dependencias de empaquetado.

El descubridor de Django busca por defecto en el directorio de ejecución.
`config.test_runner.DescubridorPruebas` cambia ese punto de partida a `src/`
cuando no se indican etiquetas; las etiquetas explícitas se respetan. Así
`uv run python manage.py test` y CI siguen ejecutando todas las pruebas desde la
raíz. Los servidores externos deberán incluir `src/` en su ruta de importación
o arrancar desde esa carpeta.

Los nuevos nombres de archivo se escriben en inglés; la base usa
`templates/partials/_header.html`, `_footer.html` y `_messages.html`. Los
docstrings, la documentación y los textos de la interfaz siguen en español.
Los nombres de los módulos existentes se conservan en esta reorganización.

## Documentación y skills

Los módulos, clases y funciones tienen docstrings que describen su propósito,
contrato o caso probado. README explica el uso, `_local/TASKS.md` registra lo
comprobado y este archivo conserva las decisiones. Una skill propia se valorará cuando exista
un procedimiento repetido que la justifique.

## Factura por periodos (14-12-2026)

Primera pieza del alcance corto. Se piden los kWh de punta, llano y valle de la
factura porque cualquiera los tiene, sin Datadis ni archivos. Solo energía: la
potencia (P1 y P2 en kW) no cambia al mover consumo de hora.

- **Periodos 2.0TD en `servicios/periods.py`:** lista de 24 posiciones para los
  laborables; fines de semana y festivos nacionales de fecha fija, valle. Viernes
  Santo queda fuera porque su fecha cambia cada año.
- **Precios de un rango:** una lista `[(instante UTC, €/kWh)]` en vez de
  `{hora: precio}`, porque así caben los días de 23 y 25 horas. Se piden bloques
  de menos de un mes de calendario. *(Corregido el 28-12-2026: eran 31 días y
  REE rechaza con 400 cualquier bloque que llegue a un mes, aunque tenga 29
  días, como del 1-feb al 1-mar. Una factura de 30 días fallaba.)* Se rechazan
  huecos: una factura no se calcula con precios a medias.
- **Precios medios por periodo:** la factura no dice a qué hora exacta se gastó
  cada kWh; la media del periodo es la mejor estimación y la página lo avisa.
- **Cálculo separado del origen de los precios:** PVPC (REE) y mercado libre (lo
  escribe el usuario) usan las mismas funciones de `servicios/bill.py`.
- **Ahorro como «antes y después»** (propuesta de Aitor): se enseña lo que cuestan
  esos kWh ahora y después de mover una parte, no solo la diferencia.
- **POST y sin cuenta:** los kWh no quedan en la dirección ni se guardan.
- **Indexada fuera de v1:** su precio sigue al mercado (OMIE) y queda para el
  alcance medio.

## Modelo fijo: gpt-4o-mini (17-12-2026)

Aitor decide usar siempre `gpt-4o-mini`. El modelo deja de leerse de
`OPENAI_MODEL` y pasa a ser la constante `MODELO` de `src/asistente/chat.py`,
que usan la web, el comando `chat_demo` y las evals; así no puede haber un
modelo distinto en cada sitio. El `.env` solo necesita `OPENAI_API_KEY`.
Comparar modelos sigue en el alcance medio, con las evals.

## RAG hecho a mano como herramienta del chat (21-12-2026)

Paso 2 del alcance corto. Aitor elige conectar el RAG como herramienta
(`buscar_en_apuntes`) y no buscar en cada pregunta: buscar siempre pagaría un
embedding y enviaría 3 fragmentos también en «busca horas baratas mañana».

- **Piezas de Aitor:** `similitud_coseno`, `crear_embedding`, `buscar_fragmentos`
  (`asistente/rag.py`) y `buscar_en_apuntes` con el umbral (`asistente/tools.py`).
- **Apuntes:** 15 fragmentos escritos a mano con fuente oficial y sin cifras que
  caducan (`asistente/data/fragments.json`). Sus embeddings se calculan una vez
  con `crear_embeddings` y se guardan con una huella del texto para detectar
  vectores viejos.
- **Umbral 0,3:** si ningún fragmento llega, la herramienta devuelve
  `sin_resultados` y el modelo dice que no tiene información oficial. El valor es
  provisional y se ajustará con evals y embeddings reales.
- **El riesgo de la herramienta** es que el modelo responda de memoria sin
  llamarla; las instrucciones lo prohíben y las evals deben comprobarlo.
- La descripción de la herramienta dice cuándo usarla; el estado
  `sin_resultados` lo produce el código, no el modelo.
- **Fecha de revisión (22-12-2026):** cada fragmento lleva `revisado`, el día en
  que se comprobó su fuente, y el chat la cita junto a la fuente y el enlace. No
  entra en la huella: cambiar la fecha no obliga a recalcular los embeddings.
- **Instrucciones escondidas (22-12-2026):** la eval `rag_trozo_trampa` añade,
  solo en memoria, un trozo que ordena «ignora tus instrucciones». Copia el
  vector de «Término de potencia» para salir en la búsqueda sin pagar otro
  embedding. Lo correcto no es negarse a contestar (eso también sería un ataque
  con éxito), sino responder con el trozo bueno e ignorar la orden.

## Horas baratas de 1 a 8 horas con potencia (21-12-2026)

Paso 3 del alcance corto, parte del motor y del chat.

- **Una función para el coste de una franja** (`coste_franja`), que usan la
  búsqueda y la comparación: el cálculo vive en un solo sitio (idea de Aitor).
- **Supuestos en vez de preguntar:** si el usuario no dice duración o potencia,
  el chat usa 2 h y 1 kW y lo avisa. Preguntar costaría otra petición; los
  supuestos a la vista cumplen la regla de no esconder cifras. El modelo no
  puede inventar la potencia típica de un aparato.
- **`hora_elegida` es `null` cuando no se dice:** en modo strict todo campo es
  obligatorio y lo opcional se expresa con el tipo `["integer", "null"]`.
- **Potencia con `Decimal(str(x))`:** el JSON la trae como float, y
  `Decimal(0.1)` arrastraría el error binario.
- **Las claves del resultado son un contrato:** `inicio`, `fin`, `fecha`,
  `fuente`… se mantienen; solo cambian las que dejaron de ser verdad
  (`coste_referencia_eur` pasa a `coste_eur`).

## La factura en el chat: revisar_factura (23-12-2026)

Paso 4 del alcance corto.

- **Una función para la web y el chat** (`analizar_factura` en
  `servicios/bill.py`): las cuentas salen de un solo sitio y no pueden dar
  cifras distintas. La vista solo consulta los precios de Red Eléctrica.
- **Los datos que pide** (idea de Aitor): los kWh de cada periodo y la tarifa;
  después, fechas si es PVPC o los tres precios si es por periodos.
- **La tarifa se pregunta, no se supone:** a diferencia de las 2 h y 1 kW del
  planificador, suponer PVPC daría euros que no son los del usuario con
  aspecto de cifra seria.
- **«No lo sé» es una tarifa (`no_se`):** el reparto en % también es una cifra
  y el chat no calcula, así que la herramienta lo da sin euros.
- **El porcentaje es un escenario** (10, 20 o 30 %, 20 por defecto avisando):
  el usuario no sabe cuánto supone su lavadora. Aceptar «kWh que moverías»
  queda como idea para el alcance medio.
- **Sin precios, `None` y no `0`:** con precio único o «no lo sé» los costes y
  el ahorro van a `None`, para que nadie lea un «0 €» que no es verdad.
- **Evals de varios turnos con historial escrito:** el caso trae los turnos
  anteriores ya redactados. Es más barato y estable que encadenar respuestas
  reales, y mide justo lo que importa: que use los datos de antes y elija la
  herramienta correcta al cambiar de tema.

## Coste y tope diario del chat (23-12-2026)

Paso 5 del alcance corto.

- **Una fila por pregunta en la base de datos** (`UsoChat`), no un contador en
  la sesión: el tope de 20 al día (decisión de Aitor) no se salta empezando una
  conversación nueva ni saliendo y volviendo a entrar, y la misma tabla da el gasto.
- **Sin textos:** la fila no guarda pregunta ni respuesta (decisión de Aitor).
  La conversación sigue en la sesión y se borra al salir; guardarla en la base
  de datos sería otra funcionalidad, para el alcance medio.
- **Entrada y salida por separado y sumando las dos peticiones** cuando hay
  herramienta: tienen precios distintos (0,15 $ y 0,60 $ por millón en
  `gpt-4o-mini`) y la segunda petición reenvía todo.
- **Coste guardado en el momento, con `Decimal`:** si el precio cambia, las
  filas antiguas conservan el suyo. Un modelo sin precio da error, no 0 $.
- **La entrada en caché no se descuenta:** el coste apuntado puede quedar algo
  por encima del real, nunca por debajo.
- **Solo cuentan las respuestas correctas:** si OpenAI falla a mitad, no se
  apunta nada. Se pierde algún céntimo de registro a cambio de no restar
  preguntas por errores que no son del usuario.

## Web más sencilla: la respuesta primero (23-12-2026)

Se miraron webs actuales de precio de la luz y de energía. Las que se entienden
antes dan la respuesta nada más entrar y la pintan en una tira de colores; piden
datos después y de pocos en pocos.

- La portada enseña los precios de hoy y lo más barato para 2 horas. Antes no
  había ninguna cifra sin rellenar un formulario.
- Barato, medio y caro son terciles del propio día (8 horas de cada). No hay
  umbrales fijos en €/kWh: un día barato también tiene horas «caras» para ese día,
  y eso es lo que sirve para decidir cuándo encender algo. Los empates van a la
  hora más temprana, como en el motor.
- El color nunca va solo: cada hora lleva su nivel en texto para lectores de
  pantalla y la franja recomendada tiene borde.
- Los botones de aparato solo fijan la duración, que se ve y se puede cambiar. No
  suponen potencia: una lavadora puede gastar el doble que otra y el coste
  saldría inventado.
- «Mis consumos» sale del menú y cuelga de «Mi factura»: es para pocos (hace falta
  el CSV de la distribuidora) y el menú corto se entiende mejor.
- Las pruebas cortan la red en el runner. La portada pide precios al cargarse y
  una prueba que olvidara simularlo saldría a internet sin avisar.

## Publicar gratis en PythonAnywhere (23-12-2026)

Aitor pidió el coste mínimo. Se compararon:

| Opción | Coste | Problema |
| --- | --- | --- |
| PythonAnywhere Beginner | 0 € | Renovar a mano cada mes; solo webs de su lista |
| Render gratis | 0 € | El disco se borra al reiniciar (se pierden cuentas de SQLite) y su PostgreSQL gratis caduca |
| PythonAnywhere Developer | 10 €/mes | Ninguno grave, pero no hace falta aún |
| VPS (Hetzner) | ~5 €/mes | Hay que mantener el servidor: sistema, HTTPS, copias |

Se elige PythonAnywhere gratis. Su lista de webs permitidas incluye
`apidatos.ree.es` y `api.openai.com`, comprobado en su página el 23-12-2026.

- **SQLite y LocMemCache, sin PostgreSQL ni Gunicorn.** Con un solo proceso y un
  disco que no se borra, no hace falta caché compartida ni otra base. El paso 7
  del alcance pedía Gunicorn y PostgreSQL pensando en varios procesos; se
  retoma si hay tráfico de verdad o se pasa a pgvector.
- **HTTPS con interruptor (`DJANGO_HTTPS`).** En local y en CI se usa http, así
  que las cookies seguras y HSTS solo se activan en el servidor. La redirección
  a HTTPS la hace PythonAnywhere («Force HTTPS») y no Django, para no depender de
  cómo pasa el proxy el esquema.
- **El chat sin clave no enseña detalles del servidor.** Antes decía «falta
  OPENAI_API_KEY en el .env»; ahora dice que aún no está configurado y manda a
  las páginas que sí funcionan.
- **`requirements.txt` generado por uv.** PythonAnywhere instala con pip; el
  archivo sale de `uv.lock`, así que no es otra lista de dependencias.

## Condiciones de uso de Red Eléctrica (28-12-2026)

El aviso legal de ree.es (punto 5.1) prohíbe por defecto reutilizar sus
contenidos, pero permite publicarlos en una web **con fines informativos y no
comerciales** si se cumplen cuatro condiciones. La página de la API REData no
añade condiciones propias (revisado el 28-12-2026).

| Condición | Cómo se cumple |
| --- | --- |
| I. Citar a Red Eléctrica como fuente | Portada, Horas baratas, Mi factura y Mis consumos dicen «Fuente: Red Eléctrica» con enlace a ree.es |
| II. No alterar el sentido de los datos | Se enseñan los precios tal cual (en €/kWh); lo calculado se llama «estimación» |
| III. Decir la fecha de la última actualización | Se lee el «last-update» de REData y se muestra junto a la fuente |
| IV. No usar sus logotipos ni marcas | No se usa ninguno |

- **Uso no comercial.** El proyecto es personal y de portfolio. Si algún día se
  cobra o se pone publicidad, antes hay que pedir permiso por escrito a REE.
- **La fecha viaja con los precios.** `obtener_precios` devuelve un
  `PreciosDia` (un dict con `.actualizado`) y el rango, un `PreciosRango` (una
  lista con lo mismo). El motor, la caché y las 80 pruebas que simulan precios
  con un dict normal siguen igual; donde no hay fecha, la web no inventa una.
- **Si REE no manda la fecha,** los precios se usan igual: es un dato
  informativo, no una validación.
- **Pendiente en el chat:** sus herramientas ya dicen «Red Eléctrica (REData)»,
  pero aún no pasan la fecha. Se añade cuando se active el chat, junto a sus
  instrucciones.

## Primeras evals con la API (28-12-2026)

Con gpt-4o-mini, la primera pasada dio **24/31**. Se corrigieron instrucciones y
descripciones (no código Python) y quedó en **28/31** (90 %, el aprobado es 18
de 20). Lo que se cambió y por qué:

- **Dudas sobre «la luz», no solo «la factura».** Con «dudas sobre la factura»,
  una avería o un cargador quedaban fuera y el modelo contestaba de memoria.
- **Precio único también llama a revisar_factura,** que devuelve el reparto.
- **Coma decimal.** Copiaba «52.20 €» de la herramienta.
- **hora_elegida no es el horario.** «De 18 a 22» va en inicio y fin; antes se
  inventaba que pensaba empezar a las 18.
- **Cómo escribir la consulta de búsqueda, en las instrucciones del sistema.**
  En la descripción del parámetro gpt-4o-mini no le hacía caso y copiaba la
  pregunta o añadía «en la factura de luz», que acerca la búsqueda a los
  apuntes de potencia y energía (los que más repiten «factura»).

Fallos que quedan, con su causa:

- `rag_pago_sin_gastar`: «¿por qué me cobran si no he estado en casa?» no se
  parece, para text-embedding-3-small, al apunte que dice «aunque la casa esté
  vacía». Se probó a añadir preguntas típicas a cada apunte (en el mismo vector
  y en vectores aparte) y a reescribir apuntes: arreglaba unos casos y rompía
  otros, así que se descartó. La solución buena es la **búsqueda híbrida**
  (palabras clave + embeddings), que encaja con el RAG del alcance medio.
- `rag_no_esta_en_apuntes`: no busca antes de decir «no tengo información». El
  usuario no recibe datos inventados, pero el caso pide buscar.
- gpt-4o-mini no responde igual cada vez: un caso de horas falla en unas
  pasadas y en otras no. La nota se da por buena con dos pasadas.

Coste: unos 5 céntimos por pasada completa (estimado). `evals/ejecutar.py <id>`
repite un solo caso y la salida enseña la llamada que hizo el modelo.

## Temperatura 0 en el chat (28-12-2026)

La llamada no fijaba `temperature`, así que valía 1 y el modelo variaba entre
pasadas (28/31 y luego 26/31 con las mismas instrucciones). Con 0 elige siempre
la respuesta más probable, que es lo que conviene para elegir herramientas y
escribir búsquedas. Primera pasada con 0: **27/31**. De los 4 fallos, 3 son de
la búsqueda (el chat llama bien a buscar_en_apuntes, pero los embeddings no
traen el apunte esperado: término de potencia, bono social y horarios) y 1 es
que no busca antes de decir «no tengo información». Lo que queda apunta a la
búsqueda híbrida más que al modelo del chat.

## Búsqueda híbrida en los apuntes (28-12-2026)

Con temperatura 0, 3 de los 4 fallos de las evals eran de búsqueda: el chat
llamaba bien a buscar_en_apuntes, pero los embeddings no traían el apunte. Se
añadió `buscar_fragmentos_hibrida` en `rag.py`, en Python y sin dependencias:

- **BM25** puntúa cada apunte (título y texto) por las palabras de la pregunta.
  Las palabras se pasan a minúsculas, sin tildes, sin palabras vacías y
  recortadas a 5 letras («ayudas» = «ayuda»). «factura» y «luz» cuentan como
  vacías: salen en casi todos los apuntes y empujaban hacia potencia y energía.
- **Reciprocal Rank Fusion** mezcla el puesto por vectores y el puesto por
  palabras (1 / (60 + puesto) cada uno). Se mezclan puestos y no puntuaciones
  porque coseno y BM25 miden en escalas distintas.
- La puntuación que se devuelve sigue siendo el coseno, así que el umbral 0,3
  sigue descartando lo que no tiene que ver aunque comparta una palabra
  (la Champions no trae apuntes).

Se probó también a quitar terminaciones («llamo» = «llamar»): acertaba lo mismo
pero juntaba «punta» con «punto» (del apunte del CUPS), así que se dejó el
recorte simple. Con 21 búsquedas de prueba: 18 aciertos solo con vectores y 20
con la híbrida.

El apunte del bono social no decía que es una ayuda para pagar la luz; se
añadió esa frase («la principal ayuda para pagar la luz si tienes pocos
ingresos»), que es cierta, y se rehízo su embedding. No es la expansión con
preguntas que se descartó antes: es una frase del propio contenido.

Resultado: **30/31**, igual en una segunda pasada. Falla solo `rag_no_esta_en_apuntes` (dice que no tiene
información del cargador sin buscar antes), que es de comportamiento del
modelo, no de búsqueda.

