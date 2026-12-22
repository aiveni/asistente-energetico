"""Pruebas de los apuntes del RAG: que estén completos y se puedan citar."""

import json
import tempfile
import unittest
from pathlib import Path

from asistente.fragments import cargar_fragmentos


class TestFragmentosReales(unittest.TestCase):
    """El archivo del proyecto cumple las reglas que el chat necesita para citar."""

    @classmethod
    def setUpClass(cls):
        """Carga una vez el archivo real."""
        cls.fragmentos = cargar_fragmentos()

    def test_hay_quince_temas(self):
        """Los 15 temas acordados con Aitor."""
        self.assertEqual(len(self.fragmentos), 15)

    def test_textos_cortos(self):
        """Trozos cortos: cada pregunta envía 3 al modelo y se paga por texto."""
        for fragmento in self.fragmentos:
            with self.subTest(fragmento["id"]):
                self.assertLess(len(fragmento["texto"]), 800)

    def test_sin_cifras_que_caducan(self):
        """Ni euros ni porcentajes: si cambian, el chat mentiría citando una fuente."""
        for fragmento in self.fragmentos:
            with self.subTest(fragmento["id"]):
                self.assertNotIn("€", fragmento["texto"])
                self.assertNotIn("%", fragmento["texto"])


class TestCargarFragmentos(unittest.TestCase):
    """El cargador rechaza archivos que no se podrían citar bien."""

    def _cargar(self, datos):
        """Escribe los datos en un archivo temporal y los carga."""
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "fragments.json"
            ruta.write_text(json.dumps(datos), encoding="utf-8")
            return cargar_fragmentos(ruta)

    def _fragmento(self, **cambios):
        """Un fragmento válido, con los cambios indicados."""
        return {"id": "a", "titulo": "T", "texto": "Texto", "fuente": "CNMC",
                "url": "https://www.cnmc.es", "revisado": "2026-12-17", **cambios}

    def test_rechaza_archivos_incorrectos(self):
        """Lista vacía, campo vacío, id repetido o enlace sin https."""
        casos = {
            "vacío": [],
            "sin fuente": [self._fragmento(fuente="")],
            "id repetido": [self._fragmento(), self._fragmento()],
            "http": [self._fragmento(url="http://www.cnmc.es")],
            "sin fecha": [self._fragmento(revisado="")],
            "fecha mal escrita": [self._fragmento(revisado="17/12/2026")],
        }
        for nombre, datos in casos.items():
            with self.subTest(nombre), self.assertRaises(ValueError):
                self._cargar(datos)


if __name__ == "__main__":
    unittest.main()
