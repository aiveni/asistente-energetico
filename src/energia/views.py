"""Páginas de energía: horas baratas, análisis de consumos y revisión de la factura."""

from decimal import Decimal, DecimalException

import httpx
from django.contrib.auth.views import redirect_to_login
from django.core import signing
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .cache_precios import obtener_precios_con_cache, obtener_precios_rango_con_cache
from .consumption_prices import CambioHoraNoAdmitido, estimar_coste_pvpc
from .forms import ConsumosForm, DesplazamientoForm, FacturaForm, FranjaForm
from .scenario_context import crear_contexto_comparacion, recuperar_contexto_comparacion
from .servicios.bill import analizar_factura
from .servicios.consumption import resumir_consumos
from .servicios.costs import estimar_coste_energia
from .servicios.day_summary import resumir_dia
from .servicios.motor import buscar_mejor_franja, comparar_con_hora
from .servicios.scenarios import comparar_desplazamiento


def _numero_corto(valor):
    """Escribe un Decimal sin ceros sobrantes y con coma: 2.50 → «2,5», 10 → «10»."""
    return format(valor.normalize(), "f").replace(".", ",")


# Botones de aparato del planificador: solo fijan la duración, que se ve y se puede cambiar.
# La potencia no se supone por aparato: cada modelo gasta distinto.
APARATOS = [
    {"nombre": "Lavadora", "horas": 2},
    {"nombre": "Lavavajillas", "horas": 3},
    {"nombre": "Secadora", "horas": 2},
    {"nombre": "Coche eléctrico", "horas": 4},
]


def _tira_del_dia(precios, desde, hasta, inicio, fin):
    """Las 24 horas para la tira de colores: marca la franja y apaga lo que queda fuera del horario.

    Devuelve None si el día no tiene las 24 horas: entonces solo se ve la tabla.
    """
    try:
        resumen = resumir_dia(precios)
    except ValueError:
        return None
    return [{**h, "texto": f"{h['hora']:02d}:00", "marcada": inicio <= h["hora"] < fin,
             "fuera": not desde <= h["hora"] < hasta} for h in resumen["horas"]]


def _mas_opciones_abiertas(request, formulario):
    """«Más opciones» se abre si el usuario ya tocó la potencia o su hora, o si tienen errores."""
    if formulario.is_bound and (formulario["potencia"].errors or formulario["hora_elegida"].errors):
        return True
    return request.GET.get("potencia", "") not in ("", "1") or bool(request.GET.get("hora_elegida"))


def planificador(request):
    """Página «¿cuándo me sale más barato?»: pides día, horario y aparato y te da las mejores horas.

    Si indicas a qué hora pensabas ponerlo, compara esa hora con la mejor y muestra el ahorro.

    Reutiliza los precios mediante la caché y calcula cada horario por separado.
    Entrega el resultado y los precios del horario a la plantilla. Los errores
    HTTP y de datos se muestran en el formulario, conservando los valores
    introducidos y sin mostrar precios de una búsqueda que no se pudo calcular.
    """
    formulario = FranjaForm(request.GET or None)
    resultado = None
    detalle_precios = []
    tira = None

    if formulario.is_valid():
        datos = formulario.cleaned_data
        fecha = datos["fecha"]
        duracion, potencia = datos["duracion"], datos["potencia"]
        comparacion = None

        try:
            precios = obtener_precios_con_cache(fecha.isoformat())
            if datos["hora_elegida"] is None:
                hora, coste = buscar_mejor_franja(
                    precios, datos["inicio"], datos["fin"], duracion, potencia,
                )
            else:
                comparacion = comparar_con_hora(
                    precios, datos["inicio"], datos["fin"], datos["hora_elegida"], duracion, potencia,
                )
                hora, coste = comparacion["mejor_inicio"], comparacion["coste_mejor"]
        except httpx.HTTPError:
            formulario.add_error(
                None,
                "No hemos podido consultar los precios. Inténtalo de nuevo.",
            )
        except ValueError:
            formulario.add_error(
                None,
                "No hay datos horarios utilizables para esa fecha y horario.",
            )
        else:
            resultado = {
                "fecha": fecha,
                "inicio": hora,
                "fin": hora + duracion,
                "duracion": duracion,
                "potencia": potencia,
                "energia_kwh": potencia * duracion,
                "potencia_texto": _numero_corto(potencia),
                "energia_texto": _numero_corto(potencia * duracion),
                "coste": coste,
                "comparacion": comparacion,
                "disponible_desde": datos["inicio"],
                "disponible_hasta": datos["fin"],
                "actualizado": getattr(precios, "actualizado", None),
            }
            tira = _tira_del_dia(precios, datos["inicio"], datos["fin"], hora, hora + duracion)
            # La tabla muestra solo el horario pedido y destaca las horas elegidas.
            detalle_precios = [
                {
                    "inicio": intervalo,
                    "fin": intervalo + 1,
                    "precio": precios[intervalo],
                    "seleccionada": hora <= intervalo < hora + duracion,
                }
                for intervalo in range(datos["inicio"], datos["fin"])
            ]

    return render(
        request,
        "energia/planner.html",
        {
            "formulario": formulario,
            "resultado": resultado,
            "detalle_precios": detalle_precios,
            "tira": tira,
            "aparatos": APARATOS,
            "mas_opciones": _mas_opciones_abiertas(request, formulario),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def consumos(request):
    """Página «mis consumos»: subes tu CSV y te dice cuánto gastaste y cuánto te costó.

    Sin sesión solo explica qué hace; para subir un archivo hay que entrar.

    El resultado pertenece a esta petición: no se guarda en modelos, sesiones
    o caché. Los archivos temporales de la petición los cierra Django.
    Consulta el coste PVPC solo cuando se solicita y conserva el resumen
    si falla la obtención de precios o el cálculo del coste.
    """
    if request.method == "POST" and not request.user.is_authenticated:
        return redirect_to_login(request.path)
    if request.method == "POST" and request.POST.get("accion") == "comparar":
        return _mostrar_comparacion(request)

    formulario = ConsumosForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    resumen = None
    estimacion = None
    error_coste = None
    formulario_comparacion = None
    if request.method == "POST" and formulario.is_valid():
        resumen = formulario.cleaned_data["resumen"]
        if formulario.cleaned_data["estimar_pvpc"]:
            try:
                estimacion = estimar_coste_pvpc(formulario.cleaned_data["consumos"])
                contexto = crear_contexto_comparacion(
                    formulario.cleaned_data["consumos"], estimacion, request.user.pk,
                )
                formulario_comparacion = DesplazamientoForm(
                    formulario.cleaned_data["consumos"], initial={"contexto": contexto},
                )
            except CambioHoraNoAdmitido:
                error_coste = (
                    "Tu archivo incluye un día en que cambia la hora. Podemos mostrar tus consumos, "
                    "pero esta versión aún no calcula el coste de esos días."
                )
            except httpx.HTTPError:
                error_coste = (
                    "No hemos podido consultar los precios. Tus consumos sí están analizados. "
                    "Puedes volver a subir el archivo e intentarlo más tarde."
                )
            except ValueError:
                error_coste = (
                    "No hay precios válidos para todas las horas de tu archivo. "
                    "Mostramos tus consumos, pero no podemos estimar el coste."
                )

    return render(request, "energia/consumption.html", {
        "formulario": formulario,
        "resumen": resumen,
        "estimacion": estimacion,
        "error_coste": error_coste,
        "formulario_comparacion": formulario_comparacion,
        "comparacion": None,
    })


def _mostrar_comparacion(request):
    """Responde al «¿y si muevo consumo?» usando los datos que ya subiste antes."""
    contexto = {
        "formulario": ConsumosForm(), "resumen": None, "estimacion": None,
        "error_coste": None, "comparacion": None, "formulario_comparacion": None,
    }
    try:
        consumos, precios = recuperar_contexto_comparacion(request.POST.get("contexto", ""), request.user.pk)
        contexto["resumen"] = resumir_consumos(consumos)
        contexto["estimacion"] = estimar_coste_energia(consumos, precios)
    except (signing.BadSignature, ValueError, DecimalException, OverflowError):
        contexto.update({
            "resumen": None, "estimacion": None,
            "error_contexto": "Esta consulta ha caducado o ya no es válida. Vuelve a subir el archivo para comparar.",
        })
        return render(request, "energia/consumption.html", contexto)

    formulario = DesplazamientoForm(consumos, request.POST)
    contexto["formulario_comparacion"] = formulario
    if formulario.is_valid():
        datos = formulario.cleaned_data
        try:
            comparacion = comparar_desplazamiento(
                consumos, precios, consumos[datos["origen"]]["fecha_hora"],
                consumos[datos["destino"]]["fecha_hora"], datos["energia_kwh"],
            )
        except ValueError:
            formulario.add_error(None, "No hemos podido calcular este cambio con esa cantidad. Prueba con otra cantidad de energía.")
        else:
            diferencia = abs(comparacion["ahorro_eur"])
            contexto.update({
                "comparacion": comparacion,
                "diferencia_absoluta_eur": diferencia,
                "cambio_menor_centimo": diferencia < Decimal("0.01"),
                "cambios": [{
                    "fecha_hora": consumos[indice]["fecha_hora"],
                    "antes_kwh": consumos[indice]["consumo_kwh"],
                    "despues_kwh": comparacion["consumos_simulados"][indice]["consumo_kwh"],
                } for indice in (datos["origen"], datos["destino"])],
            })
    return render(request, "energia/consumption.html", contexto)


@never_cache
@require_http_methods(["GET", "POST"])
def factura(request):
    """Página «revisa tu factura»: con tus kWh por periodo, qué gastas en punta y qué ahorrarías.

    No hace falta cuenta. Se envía por POST para que tus consumos no queden
    en la dirección ni en el historial; no se guardan. Las cifras salen de
    servicios/bill.py; la vista solo elige de dónde salen los precios.
    """
    formulario = FacturaForm(request.POST if request.method == "POST" else None)
    resultado = None

    if request.method == "POST" and formulario.is_valid():
        datos = formulario.cleaned_data
        tarifa = datos["tarifa"]
        if tarifa == "no_se":
            resultado = {"tarifa": tarifa}
        else:
            try:
                resultado = _calcular_factura(datos)
            except httpx.HTTPError:
                formulario.add_error(None, "No hemos podido consultar los precios. Inténtalo de nuevo.")
            except ValueError:
                formulario.add_error(None, "No hay precios completos para esas fechas. Prueba con otras.")

    return render(request, "energia/bill.html", {"formulario": formulario, "resultado": resultado})


def _calcular_factura(datos):
    """Reúne los precios según la tarifa y devuelve reparto y ahorro para la plantilla."""
    tarifa = datos["tarifa"]
    kwh = {"punta": datos["kwh_punta"], "llano": datos["kwh_llano"], "valle": datos["kwh_valle"]}
    precios_horarios = None
    if tarifa == "pvpc":
        precios_horarios = obtener_precios_rango_con_cache(datos["fecha_inicio"], datos["fecha_fin"])

    # Las cuentas están en servicios/bill.py porque el chat usa las mismas.
    resultado = analizar_factura(
        kwh, tarifa, datos["porcentaje"],
        precios_periodo={"punta": datos["precio_punta"], "llano": datos["precio_llano"],
                         "valle": datos["precio_valle"]},
        precios_horarios=precios_horarios,
    )
    resultado["fecha_inicio"] = datos["fecha_inicio"]
    resultado["fecha_fin"] = datos["fecha_fin"]
    resultado["precios_actualizados"] = getattr(precios_horarios, "actualizado", None)
    return resultado
