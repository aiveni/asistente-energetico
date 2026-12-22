"""Pruebas del comando crear_embeddings y de la carga de vectores, con la API simulada."""

import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from asistente.fragments import (
    RUTA_FRAGMENTOS,
    cargar_fragmentos,
    cargar_fragmentos_con_embeddings,
)
from asistente.rag import MODELO_EMBEDDINGS


def _respuesta_falsa(model, input):
    """Simula la API: un vector distinto según la longitud del texto."""
    return SimpleNamespace(data=[SimpleNamespace(embedding=[len(input) / 1000, 0.5, 0.123456789])])


class TestComandoCrearEmbeddings(SimpleTestCase):
    """El comando pide un vector por fragmento y lo guarda con su huella."""

    def setUp(self):
        """Una carpeta temporal para no tocar el archivo real del proyecto."""
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.salida = Path(carpeta.name) / "embeddings.json"

    @patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    @patch("asistente.management.commands.crear_embeddings.OpenAI")
    def test_sin_clave_no_llama_a_la_api(self, cliente):
        """Sin clave, error claro y ninguna petición."""
        with self.assertRaisesMessage(CommandError, "OPENAI_API_KEY"):
            call_command("crear_embeddings", salida=str(self.salida), stdout=StringIO())
        cliente.assert_not_called()

    @patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia"})
    @patch("asistente.management.commands.crear_embeddings.OpenAI")
    def test_guarda_un_vector_por_fragmento(self, cliente):
        """15 fragmentos, 15 peticiones y un archivo que el cargador acepta."""
        api = cliente.return_value.__enter__.return_value
        api.embeddings.create.side_effect = _respuesta_falsa

        call_command("crear_embeddings", salida=str(self.salida), stdout=StringIO())

        self.assertEqual(api.embeddings.create.call_count, len(cargar_fragmentos()))
        datos = json.loads(self.salida.read_text(encoding="utf-8"))
        self.assertEqual(datos["modelo"], MODELO_EMBEDDINGS)
        # Se redondea a 6 decimales para que el archivo pese menos.
        self.assertEqual(datos["vectores"]["cups"]["vector"][2], 0.123457)
        cargados = cargar_fragmentos_con_embeddings(MODELO_EMBEDDINGS, RUTA_FRAGMENTOS, self.salida)
        self.assertEqual(len(cargados), 15)


class TestCargarConEmbeddings(SimpleTestCase):
    """Los embeddings viejos o incompletos se detectan antes de buscar con ellos."""

    def setUp(self):
        """Crea un archivo válido con la API simulada para luego estropearlo."""
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = Path(carpeta.name)
        self.salida = self.carpeta / "embeddings.json"
        with patch.dict(os.environ, {"OPENAI_API_KEY": "clave-ficticia"}), \
                patch("asistente.management.commands.crear_embeddings.OpenAI") as cliente:
            cliente.return_value.__enter__.return_value.embeddings.create.side_effect = _respuesta_falsa
            call_command("crear_embeddings", salida=str(self.salida), stdout=StringIO())

    def _cargar(self, fragmentos=RUTA_FRAGMENTOS, modelo=MODELO_EMBEDDINGS):
        """Carga con el archivo temporal de embeddings."""
        return cargar_fragmentos_con_embeddings(modelo, fragmentos, self.salida)

    def test_sin_archivo_pide_ejecutar_el_comando(self):
        """Si nunca se ha ejecutado el comando, el error dice cómo arreglarlo."""
        self.salida.unlink()
        with self.assertRaisesMessage(ValueError, "crear_embeddings"):
            self._cargar()

    def test_otro_modelo(self):
        """Vectores de modelos distintos no se pueden comparar entre sí."""
        with self.assertRaisesMessage(ValueError, "otro modelo"):
            self._cargar(modelo="otro-modelo")

    def test_texto_cambiado(self):
        """Si se edita un fragmento sin recalcular, su vector ya no lo representa."""
        fragmentos = cargar_fragmentos()
        fragmentos[0]["texto"] += " Frase nueva."
        ruta = self.carpeta / "fragments.json"
        ruta.write_text(json.dumps(fragmentos), encoding="utf-8")
        with self.assertRaisesMessage(ValueError, "ha cambiado"):
            self._cargar(fragmentos=ruta)

    def test_fragmento_sin_vector(self):
        """Un fragmento nuevo sin embedding también se detecta."""
        fragmentos = cargar_fragmentos() + [{
            "id": "nuevo", "titulo": "Nuevo", "texto": "Texto nuevo.",
            "fuente": "CNMC", "url": "https://www.cnmc.es", "revisado": "2026-12-17",
        }]
        ruta = self.carpeta / "fragments.json"
        ruta.write_text(json.dumps(fragmentos), encoding="utf-8")
        with self.assertRaisesMessage(ValueError, "Falta el embedding"):
            self._cargar(fragmentos=ruta)
