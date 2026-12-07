"""Coordina el formulario, la consulta de precios y el resultado de la web."""

import httpx
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .cache_precios import obtener_precios_con_cache
from .consumption_prices import CambioHoraNoAdmitido, estimar_coste_pvpc
from .forms import ConsumosForm, FranjaForm
from .servicios.motor import buscar_mejor_franja


def planificador(request):
    """Muestra el formulario GET y calcula si fecha y horario son válidos.

    Reutiliza los precios mediante la caché y calcula cada horario por separado.
    Entrega el resultado y los precios del horario a la plantilla. Los errores
    HTTP y de datos se muestran en el formulario, conservando los valores
    introducidos y sin mostrar precios de una búsqueda que no se pudo calcular.
    """
    formulario = FranjaForm(request.GET or None)
    resultado = None
    detalle_precios = []

    if formulario.is_valid():
        datos = formulario.cleaned_data
        fecha = datos["fecha"]

        try:
            precios = obtener_precios_con_cache(fecha.isoformat())
            hora, coste = buscar_mejor_franja(
                precios,
                inicio=datos["inicio"],
                fin=datos["fin"],
            )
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
                "fin": hora + 2,
                "coste": coste,
                "disponible_desde": datos["inicio"],
                "disponible_hasta": datos["fin"],
            }
            # La tabla muestra solo el horario pedido y destaca las dos horas elegidas.
            detalle_precios = [
                {
                    "inicio": intervalo,
                    "fin": intervalo + 1,
                    "precio": precios[intervalo],
                    "seleccionada": hora <= intervalo < hora + 2,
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
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def consumos(request):
    """Presenta la sección pública y analiza CSV solo para sesiones autenticadas.

    El resultado pertenece a esta petición: no se guarda en modelos, sesiones
    o caché. Los archivos temporales de la petición los cierra Django.
    Consulta el coste PVPC solo cuando se solicita y conserva el resumen
    si falla la obtención de precios o el cálculo del coste.
    """
    if request.method == "POST" and not request.user.is_authenticated:
        return redirect_to_login(request.path)

    formulario = ConsumosForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    resumen = None
    estimacion = None
    error_coste = None
    if request.method == "POST" and formulario.is_valid():
        resumen = formulario.cleaned_data["resumen"]
        if formulario.cleaned_data["estimar_pvpc"]:
            try:
                estimacion = estimar_coste_pvpc(formulario.cleaned_data["consumos"])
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
    })
