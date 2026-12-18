"""Prueba parcial de medir_guion.py: lee cifras en palabras y detecta un guion desalineado con el repositorio."""
import os
import sys

import pytest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RAIZ)

import medir_guion  # noqa: E402

GUION = open(os.path.join(RAIZ, "docs", "defensa.md"), encoding="utf-8").read()


@pytest.fixture(scope="module")
def pruebas():
    return medir_guion.contar_pruebas()


@pytest.mark.parametrize("texto, valor", [
    ("ciento setenta y cinco", 175), ("cuarenta", 40), ("una matriz de diecisiete", 17), ("catorce", 14),
    ("doscientos uno", 201), ("veintiún", 21), ("son 175", 175), ("una matriz de", None)])
def test_lee_cifras_escritas_en_palabras(texto, valor):
    assert medir_guion.numero(texto.split()) == valor


def test_el_guion_actual_calza_con_el_repositorio(pruebas):
    ok, errores, _ = medir_guion.medir(pruebas=pruebas)
    assert ok, errores


@pytest.mark.parametrize("cambio, aviso", [
    (lambda t, n: t.replace("cuarenta casos HTTP", "cincuenta casos HTTP"), "50 casos"),
    (lambda t, n: t.replace("catorce riesgos con", "quince riesgos con"), "15 riesgos"),
    (lambda t, n: t.replace("diecisiete escenarios", "dieciocho escenarios"), "18 escenarios"),
    (lambda t, n: t + "\nVer D-99.\n", "D-99"),
    (lambda t, n: t.replace("(LIM-11)", "(LIM-42)"), "LIM-42"),
    (lambda t, n: t.replace("(R-13)", "(R-77)"), "R-77"),
    (lambda t, n: t.replace("7. **PASO-7**", "7. **Paso siete**"), "ensayo_demo.py"),
    (lambda t, n: t.replace("## Cierre (1 min)", "## Cierre (2 min)"), "Cierre"),
])
def test_detecta_un_guion_desalineado(cambio, aviso, pruebas):
    ok, errores, _ = medir_guion.medir(cambio(GUION, pruebas), pruebas=pruebas)
    assert not ok and any(aviso in e for e in errores), errores


def test_detecta_el_total_de_pruebas_desactualizado(pruebas):
    ok, errores, _ = medir_guion.medir(GUION, pruebas=pruebas + 1)
    assert not ok and any(f"{pruebas + 1}" in e and "pruebas" in e for e in errores), errores
