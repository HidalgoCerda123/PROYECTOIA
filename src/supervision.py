"""Supervision humana real sobre la accion de mayor riesgo de FLOTAPP.

Accion de mayor riesgo: modificar la fecha de vencimiento registrada de un documento. Una fecha
mal leida por el modelo oculta un vencimiento real (el vehiculo circula sin documentos y la alerta
nunca salta), asi que NINGUN cambio se aplica sin una aprobacion humana explicita.

Grafo LangGraph:  proponer -> revision_humana (interrupt) -> aplicar | rechazar
    - revision_humana llama a interrupt(): el grafo se PAUSA de verdad y el estado queda en el checkpointer.
    - Se retoma con Command(resume=True|False) usando el mismo thread_id.

Uso por consola:  python src/supervision.py TRGJ62 SOAP 2027-03-31   (ver USO al final del modulo)
"""
import hashlib
import logging
import os
import sqlite3
import sys
import uuid
from datetime import date
from typing import Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

import servicio_rag as rag


class Estado(TypedDict, total=False):
    cambio: dict
    propuesta: dict
    aprobado: Optional[bool]
    aplicado: bool


def _huella(valor):
    return hashlib.sha256(valor.encode("utf-8")).hexdigest()[:12]


def proponer(estado):
    """Valida el cambio y arma lo que vera la persona que revisa (no modifica nada)."""
    cambio = estado["cambio"]
    if cambio["vencimiento_nuevo"] is not None:
        date.fromisoformat(cambio["vencimiento_nuevo"])  # falla temprano si la fecha es invalida
    propuesta = {
        "patente": cambio["patente"],
        "tipo": cambio["tipo"],
        "vencimiento_actual": cambio.get("vencimiento_actual"),
        "vencimiento_nuevo": cambio["vencimiento_nuevo"],
        "origen": cambio.get("origen", "lectura de PDF por el modelo"),
        # opcionales: el PDF que origino el cambio, para guardarlo completo si se aprueba
        **{k: cambio[k] for k in ("archivo", "sha256") if cambio.get(k) is not None},
    }
    rag.evento("supervision_propuesta", patente_sha=_huella(propuesta["patente"]), tipo=propuesta["tipo"])
    return {"propuesta": propuesta}


def revision_humana(estado):
    """PAUSA el grafo hasta que una persona decida. El valor de resume llega como retorno de interrupt()."""
    rag.evento("supervision_pausada", logging.WARNING, tipo=estado["propuesta"]["tipo"])
    decision = interrupt({"pregunta": "¿Apruebas este cambio de fecha de vencimiento?",
                          "propuesta": estado["propuesta"]})
    aprobado = decision is True
    rag.evento("supervision_decision", logging.WARNING, aprobado=aprobado)
    return {"aprobado": aprobado}


def ruta_tras_revision(estado):
    return "aplicar" if estado.get("aprobado") is True else "rechazar"


def rechazar(estado):
    rag.evento("supervision_rechazada")
    return {"aplicado": False}


def construir_grafo(aplicar, checkpointer=None):
    """aplicar(propuesta) ejecuta el cambio real; solo se invoca tras una aprobacion."""

    def nodo_aplicar(estado):
        aplicar(estado["propuesta"])
        rag.evento("supervision_aplicada")
        return {"aplicado": True}

    g = StateGraph(Estado)
    g.add_node("proponer", proponer)
    g.add_node("revision_humana", revision_humana)
    g.add_node("aplicar", nodo_aplicar)
    g.add_node("rechazar", rechazar)
    g.add_edge(START, "proponer")
    g.add_edge("proponer", "revision_humana")
    g.add_conditional_edges("revision_humana", ruta_tras_revision, ["aplicar", "rechazar"])
    g.add_edge("aplicar", END)
    g.add_edge("rechazar", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


def aplicar_en_flotapp(propuesta):
    """Escribe la fecha aprobada en data/flotapp.json usando las funciones de miniapp."""
    import miniapp

    datos = miniapp.cargar_datos()
    registro = datos.setdefault(propuesta["patente"], {}).setdefault(propuesta["tipo"], {"archivo": None, "sha256": None})
    registro["vencimiento"] = propuesta["vencimiento_nuevo"]
    for clave in ("archivo", "sha256"):
        if propuesta.get(clave) is not None:
            registro[clave] = propuesta[clave]
    miniapp.guardar_datos(datos)


def crear_supervision(aplicar=None):
    """Devuelve (app, entrada) para pruebas. Por defecto 'aplicar' no escribe en disco."""
    app = construir_grafo(aplicar or (lambda propuesta: None))
    entrada = {"cambio": {"patente": "TEST01", "tipo": "SOAP",
                          "vencimiento_actual": "2026-03-31", "vencimiento_nuevo": "2027-03-31"}}
    return app, entrada


def abrir_checkpointer(ruta):
    """Checkpointer en disco: una pausa sobrevive a que el proceso se cierre."""
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    return SqliteSaver(sqlite3.connect(ruta, check_same_thread=False))


def pedir_aprobacion(cambio, decidir):
    """Pasa un cambio por el grafo y devuelve True solo si la persona lo aprueba.
    decidir(propuesta) -> bool es quien muestra el cambio y recoge la decision (por ejemplo, la consola).
    No escribe nada: quien llama aplica el cambio solo si recibe True."""
    app = construir_grafo(lambda propuesta: None)
    config = {"configurable": {"thread_id": uuid.uuid4().hex[:12]}}
    resultado = app.invoke({"cambio": cambio}, config)
    if "__interrupt__" not in resultado:
        return False
    propuesta = resultado["__interrupt__"][0].value["propuesta"]
    return bool(app.invoke(Command(resume=decidir(propuesta) is True), config).get("aprobado"))


def decidir_por_consola(propuesta):
    print(f"Cambio propuesto: {propuesta['patente']} {propuesta['tipo']}: "
          f"{propuesta['vencimiento_actual']} -> {propuesta['vencimiento_nuevo']}")
    return input("¿Aprobar? [s/N] ").strip().lower() == "s"


RUTA_CHECKPOINTS = os.path.join(rag.RAIZ, "data", "supervision.sqlite")
USO = ("Uso:\n  python src/supervision.py PATENTE TIPO AAAA-MM-DD [--diferir]\n"
       "  python src/supervision.py reanudar THREAD_ID aprobar|rechazar")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8")
    import miniapp

    rag.configurar_logging()
    saver = abrir_checkpointer(RUTA_CHECKPOINTS)
    app = construir_grafo(aplicar_en_flotapp, saver)

    if len(argv) == 3 and argv[0] == "reanudar":
        config = {"configurable": {"thread_id": argv[1]}}
        if argv[2] not in ("aprobar", "rechazar") or not app.get_state(config).next:
            print("No hay una pausa pendiente con ese THREAD_ID, o la decision no es aprobar|rechazar.")
            return 2
        resultado = app.invoke(Command(resume=argv[2] == "aprobar"), config)
        print("Cambio aplicado." if resultado.get("aplicado") else "Cambio rechazado: no se modificó nada.")
        return 0

    diferir = "--diferir" in argv
    argv = [a for a in argv if a != "--diferir"]
    if len(argv) != 3:
        print(USO)
        return 2
    patente, tipo, fecha = argv
    if tipo not in miniapp.TIPOS_DOCUMENTO:
        print(f"Tipo no reconocido: {tipo}")
        return 2

    thread = uuid.uuid4().hex[:12]
    token = rag.TRACE_ID.set(thread)
    try:
        actual = miniapp.cargar_datos().get(patente, {}).get(tipo, {}).get("vencimiento")
        config = {"configurable": {"thread_id": thread}}
        resultado = app.invoke({"cambio": {"patente": patente, "tipo": tipo, "vencimiento_actual": actual,
                                           "vencimiento_nuevo": fecha, "origen": "ingreso manual por consola"}}, config)
        if "__interrupt__" in resultado:
            propuesta = resultado["__interrupt__"][0].value["propuesta"]
            if diferir:
                print(f"Cambio en pausa (nada se modificó). Para decidir luego:\n"
                      f"  python src/supervision.py reanudar {thread} aprobar|rechazar")
                return 0
            resultado = app.invoke(Command(resume=decidir_por_consola(propuesta)), config)
        print("Cambio aplicado." if resultado.get("aplicado") else "Cambio rechazado: no se modificó nada.")
        return 0
    finally:
        rag.TRACE_ID.reset(token)


if __name__ == "__main__":
    sys.exit(main())
