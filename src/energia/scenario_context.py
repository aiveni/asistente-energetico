"""Contexto temporal firmado para comparar sin guardar consumos en el servidor."""

import csv
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
from io import StringIO

from django.core import signing

from .servicios.consumption import MAXIMO_HORAS, leer_consumos_csv


SAL_FIRMA = "energia.comparacion.v1"
MAXIMA_EDAD_SEGUNDOS = 15 * 60
MAXIMO_TEXTO_CONTEXTO = 150_000


def crear_contexto_comparacion(consumos, estimacion, usuario_id):
    """Firma consumos y precios usados, ligados al usuario y con fecha de emisión.

    El resultado se devuelve en un campo oculto de la página, no se guarda en
    sesión, modelos o caché. La firma detecta alteraciones; no cifra los datos.
    """
    datos = {
        "version": 1,
        "usuario": str(usuario_id),
        "consumos": [[fila["fecha_hora"].isoformat(), str(fila["consumo_kwh"])] for fila in consumos],
        "precios": [
            [fila["fecha_hora"].astimezone(timezone.utc).isoformat(), str(fila["precio_eur_kwh"])]
            for fila in estimacion["detalle"]
        ],
    }
    return signing.dumps(datos, salt=SAL_FIRMA, compress=True)


def recuperar_contexto_comparacion(contexto, usuario_id):
    """Verifica firma, usuario y vigencia y reconstruye consumos y precios.

    Revalida el formato horario con el lector existente. No consulta la red.
    Lanza signing.BadSignature, incluida SignatureExpired, si el contexto
    está alterado, caducado, pertenece a otra cuenta o tiene formato incorrecto.
    """
    if not isinstance(contexto, str) or len(contexto) > MAXIMO_TEXTO_CONTEXTO:
        raise signing.BadSignature("Contexto no admitido.")
    datos = signing.loads(contexto, salt=SAL_FIRMA, max_age=MAXIMA_EDAD_SEGUNDOS)
    if not isinstance(datos, dict) or datos.get("version") != 1 or datos.get("usuario") != str(usuario_id):
        raise signing.BadSignature("Contexto no válido para esta cuenta.")
    try:
        filas = datos["consumos"]
        tarifas = datos["precios"]
        if not isinstance(filas, list) or not 1 <= len(filas) <= MAXIMO_HORAS:
            raise ValueError("Cantidad de registros no admitida.")
        if not isinstance(tarifas, list) or len(tarifas) != len(filas):
            raise ValueError("Cobertura de precios no admitida.")
        archivo = StringIO(newline="")
        escritor = csv.writer(archivo)
        escritor.writerow(["fecha_hora", "consumo_kwh"])
        escritor.writerows(filas)
        archivo.seek(0)
        consumos = leer_consumos_csv(archivo)
        precios = {datetime.fromisoformat(instante): Decimal(precio) for instante, precio in tarifas}
    except (KeyError, TypeError, ValueError, csv.Error, DecimalException, OverflowError) as error:
        raise signing.BadSignature("El contenido del contexto no es válido.") from error
    return consumos, precios
