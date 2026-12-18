"""Prueba parcial de rubrica_gate3.py y del puntaje de verificar_gate3.py (sin correr la suite ni Docker)."""
import os
import re
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RAIZ)

import verificar_gate3  # noqa: E402
from rubrica_gate3 import CRITERIOS, NO_COMPENSABLES, UMBRAL, nota  # noqa: E402


class PytestFalso:
    def __init__(self, nodos):
        self.nodos = nodos


def comprobaciones():
    return {n for *_, nombres in CRITERIOS for n in nombres}


def nodos_nc():
    return {r[5:] for *_, req in NO_COMPENSABLES for r in req if r.startswith("nodo:")}


def test_pesos_del_enunciado_y_escala_de_notas():
    assert sum(peso for _, _, peso, _ in CRITERIOS) == 100
    assert [peso for _, _, peso, _ in CRITERIOS] == [10, 25, 15, 15, 10, 10, 5, 10]
    assert UMBRAL == 60 and nota(60) == 4.0 and nota(100) == 7.0 and nota(0) == 1.0
    assert nota(30) == 2.5 and nota(80) == 5.5


def test_cada_comprobacion_de_la_rubrica_la_produce_el_verificador():
    fuente = open(os.path.join(RAIZ, "verificar_gate3.py"), encoding="utf-8").read()
    producidas = set(re.findall(r'agregar\("(\w+)"', fuente))
    assert comprobaciones() <= producidas


def test_los_nodos_de_los_no_compensables_existen():
    for nodo in nodos_nc():
        archivo, nombre = nodo.split("::")
        texto = open(os.path.join(RAIZ, archivo), encoding="utf-8").read()
        assert f"def {nombre}(" in texto, nodo


def test_puntaje_completo_parcial_y_sin_docker():
    todo = {n: (True, "") for n in comprobaciones()}
    pt = PytestFalso({n: True for n in nodos_nc()})
    _, total, nc = verificar_gate3.puntuar(todo, pt)
    assert total == 100.0 and all(e is True for *_, e in nc)

    sin_docker = {**todo, "stack": (None, "no ejecutada"), "frio": (None, "no ejecutada")}
    _, total, nc = verificar_gate3.puntuar(sin_docker, pt)
    assert total < 100 and dict((i, e) for i, _, e in nc)["NC-1"] is None  # no ejecutada: no aprueba

    pt_malo = PytestFalso({**pt.nodos, "tests/test_api.py::test_500_es_generico_y_no_filtra_detalles": False})
    _, total, nc = verificar_gate3.puntuar(todo, pt_malo)
    assert total == 100.0 and dict((i, e) for i, _, e in nc)["NC-3"] is False  # el puntaje no compensa


def test_los_entregables_existen():
    faltan = [e for e in verificar_gate3.ENTREGABLES if not os.path.exists(os.path.join(RAIZ, e))]
    assert not faltan
