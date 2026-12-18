"""Pruebas del ejecutor de la matriz: detecta fallas y exige explicarlas."""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import ejecutar_matriz as em  # noqa: E402
from matriz_pruebas import MATRIZ  # noqa: E402

SES = {"dueno": {}, "encargado": {}, None: {}}


class Respuesta:
    def __init__(self, estado, cuerpo):
        self.status_code, self._cuerpo, self.text = estado, cuerpo, str(cuerpo)

    def json(self):
        return self._cuerpo


class ClienteFalso:
    def __init__(self, estado, cuerpo):
        self.estado, self.cuerpo, self.peticiones = estado, cuerpo, []

    def request(self, metodo, ruta, **opciones):
        self.peticiones.append((metodo, ruta))
        return Respuesta(self.estado, self.cuerpo)


def test_la_matriz_actual_cumple_sus_reglas():
    assert em.revisar_reglas(MATRIZ, {}) == []


def test_detecta_un_estado_distinto_al_esperado():
    escenario = {"peticion": {"metodo": "GET", "ruta": "/x"}, "esperado": {"estado": 200, "contiene": "ok"}}
    ok, estado, _ = em.ejecutar(ClienteFalso(500, {"codigo": "error_interno"}), escenario, SES)
    assert (ok, estado) == (False, 500)


def test_detecta_texto_faltante_aunque_el_estado_coincida():
    escenario = {"peticion": {"metodo": "GET", "ruta": "/x"}, "esperado": {"estado": 200, "contiene": "VENCIDO"}}
    assert em.ejecutar(ClienteFalso(200, {"estado": "VIGENTE"}), escenario, SES)[0] is False


def test_ejecuta_las_peticiones_previas_antes_del_escenario():
    escenario = {"antes": [{"metodo": "POST", "ruta": "/previa"}], "peticion": {"metodo": "GET", "ruta": "/x"},
                 "esperado": {"estado": 200, "contiene": "ok"}}
    cliente = ClienteFalso(200, {"ok": 1})
    em.ejecutar(cliente, escenario, SES)
    assert cliente.peticiones == [("POST", "/previa"), ("GET", "/x")]


@pytest.mark.parametrize("cambio, mensaje", [
    (lambda m: m[:3], "minimo 4"),
    (lambda m: [e for e in m if e["tipo"] != "borde"], "falta un escenario borde"),
    (lambda m: m + [dict(m[0])], "ids repetidos"),
    (lambda m: [dict(e, cubre=["CA-99"]) if e["id"] == "MP-01" else e for e in m], "no estan en la ficha"),
])
def test_reglas_rechazan_una_matriz_incompleta(cambio, mensaje):
    problemas = em.revisar_reglas(cambio(copy.deepcopy(MATRIZ)), {})
    assert any(mensaje in p for p in problemas), problemas


def test_un_hallazgo_necesita_una_causa_valida():
    assert em.revisar_reglas(MATRIZ, {"MP-01": {"causa": "mala suerte"}})
