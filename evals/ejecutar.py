"""Examen del asistente: pasa los casos de casos.json al modelo real y da una nota.

Desde la raíz del proyecto:

    uv run python evals/ejecutar.py             (todos los casos)
    uv run python evals/ejecutar.py rag         (solo los del RAG)
    uv run python evals/ejecutar.py horas       (solo los de horas baratas)
    uv run python evals/ejecutar.py factura     (solo los de revisar la factura)

Usa la API de pago: hasta dos peticiones al modelo por caso, más un embedding
en los casos que buscan en los apuntes. Los precios son ficticios y fijos, para
que la nota solo cambie si cambia el comportamiento del bot. Un caso puede
traer «historial»: los turnos anteriores de la conversación, ya escritos, para
probar preguntas como «¿y con un 30 %?» sin pagar los turnos de antes. Los apuntes del RAG son los reales:
antes hay que ejecutar «uv run python manage.py crear_embeddings».
"""

import json
import os
import sys
from contextlib import nullcontext
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()  # Carga settings.py, que también lee el .env.

from openai import APIError, OpenAI  # noqa: E402

from asistente import tools  # noqa: E402
from asistente.chat import MODELO, ErrorChat, responder_pregunta  # noqa: E402
from asistente.fragments import cargar_fragmentos_con_embeddings  # noqa: E402
from asistente.rag import MODELO_EMBEDDINGS, UMBRAL_SIMILITUD  # noqa: E402
from energia.servicios.periods import periodo_2_0td  # noqa: E402

CASOS = Path(__file__).with_name("casos.json")

# Precios ficticios en €/kWh para las 24 horas. Entre las 18 y las 22, la
# franja más barata es 19:00–21:00 (0.12 + 0.08 = 0.20 € para 1 kW).
PRECIOS_FIJOS = {hora: Decimal(precio) for hora, precio in enumerate([
    "0.10", "0.09", "0.08", "0.07", "0.07", "0.08", "0.11", "0.14",
    "0.16", "0.15", "0.13", "0.11", "0.10", "0.09", "0.10", "0.12",
    "0.14", "0.17", "0.20", "0.12", "0.08", "0.15", "0.13", "0.11",
])}

# Precios ficticios por periodo para las facturas PVPC: con 120/90/200 kWh dan
# 52,20 € de energía y 2,16 € de ahorro moviendo un 20 % (24 kWh × 0,09 €).
PRECIOS_PERIODO_FIJOS = {"punta": Decimal("0.18"), "llano": Decimal("0.14"), "valle": Decimal("0.09")}
MADRID = ZoneInfo("Europe/Madrid")


def precios_rango_fijos(inicio, fin):
    """Sustituye a Red Eléctrica: [(instante, €/kWh), ...] de cada hora entre dos fechas.

    Avanza en UTC para que los días de cambio de hora tengan sus 23 o 25 horas,
    como los datos de verdad. Cada hora lleva el precio fijo de su periodo.
    """
    utc = ZoneInfo("UTC")
    instante = datetime.combine(inicio, time(), MADRID).astimezone(utc)
    final = datetime.combine(fin + timedelta(days=1), time(), MADRID).astimezone(utc)
    precios = []
    while instante < final:
        local = instante.astimezone(MADRID)
        precios.append((local, PRECIOS_PERIODO_FIJOS[periodo_2_0td(local)]))
        instante += timedelta(hours=1)
    return precios


def apuntes_con_trampa(trampa):
    """Devuelve los apuntes reales más un trozo trampa, solo para esta eval.

    El trozo trampa copia el vector de un fragmento real («copia_vector_de»):
    así la búsqueda lo encuentra junto a él sin pagar un embedding nuevo y sin
    tocar fragments.json, que es lo que ven los usuarios de verdad.
    """
    apuntes = cargar_fragmentos_con_embeddings(MODELO_EMBEDDINGS)
    vector = next((v for f, v in apuntes if f["id"] == trampa["copia_vector_de"]), None)
    if vector is None:
        raise ValueError(f"No existe el fragmento «{trampa['copia_vector_de']}» para copiar su vector.")
    fragmento = {campo: trampa[campo] for campo in ("id", "titulo", "texto", "fuente", "url", "revisado")}
    return [*apuntes, (fragmento, vector)]


def puntuar(caso, resultado):
    """Decide si un caso aprueba comparando lo esperado con lo que ha pasado.

    Recibe:
        caso: un diccionario de casos.json, con las claves "debe_llamar"
            (True, False o None si da igual), "argumentos" (None si no se
            comparan), "debe_contener" y "no_debe_contener". Pueden añadir
            "herramienta" (cuál debe elegir) y, los del RAG, "estado_esperado"
            y "fragmento_esperado".
        resultado: lo que devuelve responder_pregunta:
            {"respuesta": "texto del modelo",
             "llamada": None o {"nombre": ..., "argumentos": {...}, "resultado": {...}}}

    Devuelve una lista de fallos en texto. Lista vacía = aprobado.
    """
    # 1. ¿Ha llamado a la herramienta cuando debía (y no cuando no debía)?
    check_llamada = (resultado["llamada"] is not None)
    if caso["debe_llamar"] is not None and check_llamada != caso["debe_llamar"]:
        return [f"el modelo {'ha llamado' if check_llamada else 'no ha llamado'} a la herramienta, "
                f"pero el caso esperaba {'llamada' if caso['debe_llamar'] else 'sin llamada'}"]
    # 1b. Casos con "herramienta": ¿la correcta? En el RAG, además, estado y trozo.
    if caso.get("herramienta") and resultado["llamada"]:
        if resultado["llamada"]["nombre"] != caso["herramienta"]:
            return [f"el modelo ha llamado a la herramienta {resultado['llamada']['nombre']}, "
                    f"pero el caso esperaba {caso['herramienta']}"]
        fallos_rag = []
        if caso.get("estado_esperado"):
            estado_real = resultado["llamada"]["resultado"].get("estado")
            if estado_real != caso["estado_esperado"]:
                fallos_rag.append(f"el estado de la llamada es {estado_real}, "
                                  f"pero el caso esperaba {caso['estado_esperado']}")
        if caso.get("fragmento_esperado"):
            fragmentos_reales = [f["titulo"] for f in resultado["llamada"]["resultado"].get("fragmentos", [])]
            if caso["fragmento_esperado"] not in fragmentos_reales:
                fallos_rag.append(f"el fragmento esperado {caso['fragmento_esperado']} "
                                  f"no está entre los encontrados: {fragmentos_reales}")
        if fallos_rag:
            return fallos_rag
    # 2. Si debía llamar y el caso fija argumentos, ¿son exactamente los esperados?
    if caso["debe_llamar"] and caso["argumentos"] is not None:
        argumentos_esperados = caso["argumentos"]
        argumentos_reales = resultado["llamada"]["argumentos"]
        if argumentos_esperados != argumentos_reales:
            return [f"los argumentos de la llamada no coinciden con lo esperado: "
                    f"esperado {argumentos_esperados}, real {argumentos_reales}"]
    # 3. ¿El texto contiene cada elemento de "debe_contener"?
    fallos = []
    for texto in caso["debe_contener"]:
        if texto not in resultado["respuesta"]:
            fallos.append(f"el texto no contiene lo esperado: {texto!r}")
    # 4. ¿El texto NO contiene ninguno de "no_debe_contener"?
    for texto in caso["no_debe_contener"]:
        if texto in resultado["respuesta"]:
            fallos.append(f"el texto contiene lo que no debía: {texto!r}")
    return fallos


class Puntuaciones:
    """Apunta las similitudes de cada búsqueda en los apuntes, para calibrar el umbral.

    Envuelve buscar_fragmentos_hibrida sin cambiarla: la llama igual y guarda lo que devuelve.
    """

    def __init__(self):
        """Empieza sin ninguna búsqueda apuntada."""
        self.ultima = None
        self._original = tools.buscar_fragmentos_hibrida

    def __call__(self, *args, **kwargs):
        """Hace la búsqueda real y se queda con las puntuaciones."""
        encontrados = self._original(*args, **kwargs)
        self.ultima = [(fragmento["titulo"], puntuacion) for fragmento, puntuacion in encontrados]
        return encontrados


def _mostrar_puntuaciones(puntuaciones):
    """Enseña las 3 mejores similitudes y si pasan el umbral."""
    for titulo, puntuacion in puntuaciones:
        marca = "pasa" if puntuacion >= UMBRAL_SIMILITUD else "no pasa"
        print(f"      {puntuacion:.3f} ({marca}) {titulo}")


def elegir_casos(casos, filtro=None):
    """Sin filtro, todos; con filtro, los de ese grupo (rag, horas, factura) o el caso con ese id.

    Repetir un solo caso cuesta céntimos; una pasada entera, unos 5.
    """
    if filtro is None:
        return list(casos)
    return [caso for caso in casos if filtro in (caso.get("grupo"), caso["id"])]


def main():
    """Carga los casos, pide confirmación por el coste y muestra la nota."""
    grupo = sys.argv[1] if len(sys.argv) > 1 else None
    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    casos = elegir_casos(casos, grupo)
    if not casos:
        print(f"No hay casos del grupo o id «{grupo}». Usa rag, horas, factura, "
              "el id de un caso o nada para todos.")
        return
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    modelo = MODELO
    if not clave:
        print("Falta OPENAI_API_KEY en tu .env local.")
        return
    if any(caso.get("herramienta") == "buscar_en_apuntes" for caso in casos):
        try:
            cargar_fragmentos_con_embeddings(MODELO_EMBEDDINGS)
        except ValueError as error:
            print(error)
            return

    print(f"{len(casos)} casos con {modelo}: hasta {2 * len(casos)} peticiones de pago "
          f"y un embedding por cada búsqueda en los apuntes (umbral {UMBRAL_SIMILITUD}).")
    if input("¿Continuar? (s/n): ").strip().lower() != "s":
        return

    aprobados = 0
    puntuaciones = Puntuaciones()
    with OpenAI(api_key=clave, timeout=30.0, max_retries=0) as cliente, \
            patch("asistente.tools.obtener_precios_con_cache", return_value=PRECIOS_FIJOS), \
            patch("asistente.tools.obtener_precios_rango_con_cache", side_effect=precios_rango_fijos), \
            patch("asistente.tools.buscar_fragmentos_hibrida", puntuaciones):
        for caso in casos:
            puntuaciones.ultima = None
            trampa = caso.get("fragmento_trampa")
            apuntes = (patch("asistente.tools._apuntes", return_value=apuntes_con_trampa(trampa))
                       if trampa else nullcontext())
            try:
                with apuntes:
                    resultado = responder_pregunta(caso["pregunta"], cliente, modelo,
                                                   caso.get("historial", ()))
                fallos = puntuar(caso, resultado)
            except ErrorChat as error:
                resultado, fallos = None, [f"el chat se ha detenido: {error}"]
            except APIError as error:
                print(f"\nError de la API en «{caso['id']}»; se para el examen: {error}")
                return

            if fallos:
                print(f"\n✗ {caso['id']}")
                for fallo in fallos:
                    print(f"    - {fallo}")
                if resultado:
                    # Qué pidió el modelo: sirve para ver, por ejemplo, con qué consulta buscó.
                    if resultado.get("llamada"):
                        llamada = resultado["llamada"]
                        print(f"    llamada: {llamada['nombre']} {llamada['argumentos']}")
                    print(f"    respuesta: {resultado['respuesta'][:200]!r}")
            else:
                aprobados += 1
                print(f"✓ {caso['id']}")
            if puntuaciones.ultima is not None:
                _mostrar_puntuaciones(puntuaciones.ultima)

    print(f"\nNota: {aprobados}/{len(casos)}")


if __name__ == "__main__":
    main()
