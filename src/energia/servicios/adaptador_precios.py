"""Traduce los precios que da Red Eléctrica a nuestros formatos.

Un día: {hora: €/kWh}, para el motor de horas baratas.
Varios días: [(instante, €/kWh), ...], para la factura.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo


ZONA_PENINSULAR = ZoneInfo("Europe/Madrid")


class PreciosDia(dict):
    """{hora: €/kWh} de un día que además recuerda cuándo publicó REE esos datos.

    Se usa como cualquier dict. actualizado es la fecha y hora de Madrid de la
    última actualización según REE, o None si no la envió. Las condiciones de
    uso de Red Eléctrica piden mostrarla junto a sus datos.
    """

    def __init__(self, precios=(), actualizado=None):
        """Copia los precios y guarda la fecha de actualización."""
        super().__init__(precios)
        self.actualizado = actualizado


class PreciosRango(list):
    """[(instante, €/kWh), ...] de varios días con la última actualización de REE.

    Se usa como cualquier lista; actualizado funciona igual que en PreciosDia.
    """

    def __init__(self, precios=(), actualizado=None):
        """Copia los precios y guarda la fecha de actualización."""
        super().__init__(precios)
        self.actualizado = actualizado


def leer_actualizacion(texto):
    """Lee el «last-update» de REData y lo pasa a la hora de Madrid.

    Devuelve None si falta o no se entiende: es un dato informativo y no debe
    impedir usar unos precios que sí son válidos.
    """
    try:
        return _normalizar_fecha_hora(texto)
    except ValueError:
        return None


def _normalizar_fecha_hora(fecha_texto):
    """Lee una fecha y hora escrita como texto y la pasa a la hora de Madrid.

    Exige zona explícita para no depender de la configuración del equipo.
    astimezone conserva el instante y ajusta fecha, hora y horario de verano.
    """
    if not isinstance(fecha_texto, str) or "T" not in fecha_texto:
        raise ValueError("Cada registro debe contener una fecha y hora ISO con separador T.")

    try:
        fecha_hora = datetime.fromisoformat(fecha_texto)
    except ValueError as error:
        raise ValueError("El registro no contiene una fecha y hora ISO válida.") from error

    if fecha_hora.utcoffset() is None:
        raise ValueError("Cada registro debe indicar su desplazamiento respecto a UTC.")

    return fecha_hora.astimezone(ZONA_PENINSULAR)


def convertir_precios(registros, fecha_esperada):
    """Pasa los precios de Red Eléctrica a {hora: €/kWh}, sin huecos ni horas repetidas.

    Red Eléctrica da el precio en €/MWh; aquí se divide entre 1.000 para tener €/kWh.

    Pensado para la muestra horaria de un solo día que hemos revisado.
    Rechaza registros fuera del inicio de una hora y horas repetidas para
    evitar interpretar intervalos parciales o sobrescribir precios.

    fecha_esperada es el día solicitado en formato YYYY-MM-DD en Europe/Madrid.
    Cada registro debe pertenecer a ese día después de normalizar su instante.
    El motor actual rechaza días con cambio de hora porque representa días de 24 horas.

    Los precios deben ser int, float o Decimal finitos. Se admiten cero y
    negativos; se rechazan valores ausentes, texto y booleanos con ValueError.

    registros debe ser una lista no vacía de objetos con datetime como texto
    ISO con separador T y desplazamiento UTC explícito. Los formatos inesperados
    también producen ValueError.
    """
    dia_esperado = date.fromisoformat(fecha_esperada)
    if not isinstance(registros, list) or not registros:
        raise ValueError("Los registros PVPC deben ser una lista no vacía.")

    # El motor de horas 0–23 no puede representar con seguridad días de 23 o 25 horas.
    inicio_dia = datetime.combine(dia_esperado, time.min, tzinfo=ZONA_PENINSULAR)
    fin_dia = datetime.combine(dia_esperado, time.max, tzinfo=ZONA_PENINSULAR)
    if inicio_dia.utcoffset() != fin_dia.utcoffset():
        raise ValueError("El motor actual no admite días con cambio de hora.")

    precios = {}

    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("Cada registro PVPC debe ser un objeto JSON.")

        fecha_hora = _normalizar_fecha_hora(registro.get("datetime"))

        # Comprobamos día y hora locales, nunca los de la representación de origen.
        if fecha_hora.date() != dia_esperado:
            raise ValueError("Los precios no pertenecen al día solicitado.")

        if (
            fecha_hora.minute != 0
            or fecha_hora.second != 0
            or fecha_hora.microsecond != 0
        ):
            raise ValueError(
                "El motor solo admite registros al inicio de cada hora."
            )

        hora = fecha_hora.hour

        if hora in precios:
            raise ValueError("El motor actual no admite horas repetidas.")

        precios[hora] = _precio_kwh(registro.get("value"))

    return precios


def convertir_precios_rango(registros, inicio, fin):
    """Pasa los precios de varios días a [(instante, €/kWh), ...], ordenados y sin huecos.

    inicio y fin son objetos date (ambos incluidos) en hora de Madrid. Los
    instantes se devuelven en UTC: en la madrugada del cambio de hora de
    octubre las 02:00 de Madrid ocurren dos veces y solo UTC las distingue.
    Así los días de 23 o 25 horas se admiten sin casos especiales.

    Rechaza con ValueError registros fuera del rango, que no empiecen en
    punto, horas repetidas y huecos: una factura no se calcula con precios
    a medias.
    """
    if fin < inicio:
        raise ValueError("La fecha final no puede ser anterior a la inicial.")
    if not isinstance(registros, list) or not registros:
        raise ValueError("Los registros PVPC deben ser una lista no vacía.")

    desde = datetime.combine(inicio, time.min, tzinfo=ZONA_PENINSULAR)
    hasta = datetime.combine(fin + timedelta(days=1), time.min, tzinfo=ZONA_PENINSULAR)
    desde, hasta = desde.astimezone(timezone.utc), hasta.astimezone(timezone.utc)

    precios = {}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError("Cada registro PVPC debe ser un objeto JSON.")

        instante = _normalizar_fecha_hora(registro.get("datetime")).astimezone(timezone.utc)
        if not desde <= instante < hasta:
            raise ValueError("Hay precios fuera de las fechas pedidas.")
        if instante.minute or instante.second or instante.microsecond:
            raise ValueError("Solo se admiten registros al inicio de cada hora.")
        if instante in precios:
            raise ValueError("Hay horas repetidas en los precios.")

        precios[instante] = _precio_kwh(registro.get("value"))

    # Dentro del rango, en punto y sin repetir: si el número cuadra, no hay huecos.
    horas_esperadas = (hasta - desde) // timedelta(hours=1)
    if len(precios) != horas_esperadas:
        raise ValueError("Faltan precios de algunas horas de esas fechas.")

    return sorted(precios.items())


def _precio_kwh(valor):
    """Convierte un precio de REE en €/MWh a €/kWh como Decimal.

    Se admiten cero y negativos; se rechazan valores ausentes, texto,
    booleanos y no finitos con ValueError.
    """
    # bool hereda de int en Python, pero true y false no son precios.
    if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
        raise ValueError("Cada registro debe contener un precio numérico.")

    # Pasamos por texto para no convertir el float directamente a Decimal.
    precio_mwh = Decimal(str(valor))
    if not precio_mwh.is_finite():
        raise ValueError("Los precios deben ser números finitos.")

    # 1 MWh equivale a 1.000 kWh.
    return precio_mwh / Decimal("1000")
