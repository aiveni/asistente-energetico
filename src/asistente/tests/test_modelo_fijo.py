"""Guardia: el chat usa siempre gpt-4o-mini, y los embeddings, text-embedding-3-small.

Aitor decidió el 17-12-2026 un solo modelo de chat, el más barato. Estas pruebas
fallan si alguien escribe otro modelo en el código o en las evals.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

from asistente import chat, views
from asistente.rag import MODELO_EMBEDDINGS
from asistente.uso import PRECIOS_POR_MILLON

RAIZ = Path(__file__).resolve().parents[3]
PERMITIDOS = {"gpt-4o-mini", "text-embedding-3-small"}
PATRON_MODELO = re.compile(r"\b(?:gpt-[\w.-]+|o\d[\w-]*-?mini|text-embedding-[\w-]+|chatgpt-[\w.-]+)\b")


class TestModeloFijo(SimpleTestCase):
    """Un solo modelo de chat y uno de embeddings en todo el proyecto."""

    def test_el_chat_usa_gpt_4o_mini(self):
        """La constante es gpt-4o-mini y la vista usa esa misma, no otra copia."""
        self.assertEqual(chat.MODELO, "gpt-4o-mini")
        self.assertIs(views.MODELO, chat.MODELO)

    def test_los_embeddings_usan_el_modelo_barato(self):
        """gpt-4o-mini no hace embeddings: para eso está text-embedding-3-small."""
        self.assertEqual(MODELO_EMBEDDINGS, "text-embedding-3-small")

    def test_solo_hay_precio_para_gpt_4o_mini(self):
        """Si hubiera precio de otro modelo, sería que alguien pensaba usarlo."""
        self.assertEqual(set(PRECIOS_POR_MILLON), {"gpt-4o-mini"})

    def test_ningun_archivo_nombra_otro_modelo(self):
        """Busca nombres de modelos de OpenAI en el código y en las evals (sin las pruebas)."""
        archivos = [*(RAIZ / "src").rglob("*.py"), *(RAIZ / "evals").rglob("*.py"),
                    *(RAIZ / "evals").rglob("*.json")]
        otros = {}
        for archivo in archivos:
            if "tests" in archivo.parts:
                continue
            encontrados = set(PATRON_MODELO.findall(archivo.read_text(encoding="utf-8"))) - PERMITIDOS
            if encontrados:
                otros[str(archivo.relative_to(RAIZ))] = sorted(encontrados)
        self.assertEqual(otros, {})
