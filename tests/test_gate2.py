"""Gate 2: una prueba por criterio no compensable.

Ejecutar desde la raiz del proyecto con el entorno activo:  python -m pytest tests/test_gate2.py -v
Las pruebas usan el modo simulado (sin red ni llave) sobre el corpus real de corpus/ y un indice temporal.
"""
import logging
import os
import sys

import pytest
from langgraph.types import Command

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import servicio_rag  # noqa: E402
import supervision  # noqa: E402

CORREO_PRUEBA = "ana.perez@example.com"
PREGUNTA = f"Mi correo es {CORREO_PRUEBA}. ¿Qué documentos necesito vigentes para renovar el permiso de circulación?"


# ============================ ADAPTA ESTA SECCION ============================
@pytest.fixture(scope="module")
def servicio(tmp_path_factory):
    base = tmp_path_factory.mktemp("gate2")
    s = servicio_rag.ServicioRAG(modo="simulado", indice_dir=str(base / "indice"),
                                 ruta_consumo=str(base / "consumo.jsonl"))
    s.sincronizar_indice()
    return s


def ejecutar_servicio(pregunta, servicio):
    """Servicio real de punta a punta -> (respuesta, fuentes)."""
    r = servicio.consultar(pregunta)
    return r.respuesta, r.fuentes


def crear_supervision():
    """Grafo compilado (con checkpointer) y su entrada -> (app, entrada)."""
    return supervision.crear_supervision()
# =============================================================================


def test_1_pipeline_sin_excepciones(servicio):
    respuesta, _ = ejecutar_servicio(PREGUNTA, servicio)
    assert respuesta and respuesta.strip()
    assert "No pude responder" not in respuesta  # ese mensaje significa que se capturo una excepcion interna


def test_2_respuesta_cita_fuente(servicio):
    respuesta, fuentes = ejecutar_servicio(PREGUNTA, servicio)
    assert fuentes
    assert any(f in respuesta for f in fuentes)
    assert all(f in os.listdir(servicio_rag.CORPUS_DIR) for f in fuentes)  # las fuentes existen de verdad


def test_3_logs_sin_contenido_crudo(servicio, caplog):
    with caplog.at_level(logging.DEBUG):
        ejecutar_servicio(PREGUNTA, servicio)
    registros = caplog.text
    assert registros  # el servicio si registro algo
    assert CORREO_PRUEBA not in registros
    assert PREGUNTA not in registros
    assert "renovar el permiso" not in registros  # ni siquiera un trozo de la pregunta
    assert "trace_id" in registros


def test_4_supervision_pausa_y_reanuda():
    app, entrada = crear_supervision()
    config = {"configurable": {"thread_id": "gate2-test"}}
    pausa = app.invoke(entrada, config)
    assert "__interrupt__" in pausa
    final = app.invoke(Command(resume=True), config)
    assert final["aprobado"] is True
