"""Mide precision y exhaustividad de la recuperacion sobre el corpus de FLOTAPP.

Cada pregunta del conjunto de oro declara que archivos del corpus la respaldan. Para cada pregunta se
recuperan K fragmentos, se aplica el mismo filtro y umbral que usa el servicio, y se comparan las FUENTES
(archivos) recuperadas contra las esperadas:
    precision    = fuentes correctas recuperadas / fuentes recuperadas
    exhaustividad = fuentes correctas recuperadas / fuentes esperadas
Las preguntas fuera del corpus esperan 0 fuentes: se cuenta como acierto si el servicio no devuelve contexto.

Uso:  python src/evaluar_recuperacion.py [real|simulado] [--umbral 0.55]
"""
import json
import os
import sys

import servicio_rag as rag

# (pregunta, fuentes esperadas). Las preguntas con [] estan fuera del corpus a proposito.
CONJUNTO_ORO = [
    ("¿Cuándo vence el permiso de circulación?", ["permiso_circulacion.md"]),
    ("¿Qué necesito para renovar el permiso de circulación?", ["permiso_circulacion.md"]),
    ("¿Puedo pagar el permiso de circulación en cuotas?", ["permiso_circulacion.md"]),
    ("¿Desde cuándo rige el SOAP anual?", ["soap.md"]),
    ("¿Qué cubre el SOAP?", ["soap.md"]),
    ("¿Qué pasa si circulo sin SOAP?", ["soap.md"]),
    ("¿Qué hace FLOTAPP si la revisión técnica solo trae mes y año?", ["revision_tecnica.md"]),
    ("¿De qué depende el mes de vencimiento de la revisión técnica?", ["revision_tecnica.md"]),
    ("¿El padrón vence?", ["padron.md"]),
    ("¿Qué datos trae el padrón?", ["padron.md"]),
    ("¿Cuándo debo subir un padrón nuevo?", ["padron.md"]),
    ("¿Qué formatos de patente reconoce FLOTAPP?", ["patentes_formatos.md"]),
    ("¿Qué es el dígito verificador de la patente?", ["patentes_formatos.md"]),
    ("¿Qué significa el estado POR VENCER?", ["alertas_estados.md"]),
    ("¿Cuántos días de aviso da FLOTAPP antes de un vencimiento?", ["alertas_estados.md"]),
    ("¿Quién puede cambiar una fecha de vencimiento registrada?", ["procedimiento_flota.md"]),
    ("¿Qué hago con un vehículo que tiene un documento vencido?", ["procedimiento_flota.md"]),
    # fuera del corpus: no debe haber contexto confiable
    ("¿Cuál es la capital de Francia?", []),
    ("¿Cómo preparo una receta de pizza?", []),
    ("¿Quién ganó el último mundial de fútbol?", []),
]


def evaluar(servicio, k=rag.K_RECUPERACION, umbral=None):
    umbral = servicio.umbral if umbral is None else umbral
    filas, precisiones, exhaustividades, rechazos_ok, n_fuera = [], [], [], 0, 0
    for pregunta, esperadas in CONJUNTO_ORO:
        candidatos = servicio.recuperar(pregunta, k=k)
        seguros, _ = rag.filtrar_inyeccion([d for d, _ in candidatos])
        puntaje = {id(d): r for d, r in candidatos}
        fuentes = list(dict.fromkeys(d.metadata["fuente"] for d in seguros if puntaje[id(d)] >= umbral))
        if esperadas:
            aciertos = len(set(fuentes) & set(esperadas))
            precisiones.append(aciertos / len(fuentes) if fuentes else 0.0)
            exhaustividades.append(aciertos / len(esperadas))
        else:
            n_fuera += 1
            rechazos_ok += 1 if not fuentes else 0
        filas.append({"pregunta_len": len(pregunta), "esperadas": esperadas, "recuperadas": fuentes,
                      "mejor_relevancia": max((r for _, r in candidatos), default=0)})
    n = len(precisiones)
    return {
        "modo": servicio.modo, "k": k, "umbral": umbral,
        "preguntas_en_corpus": n, "preguntas_fuera_de_corpus": n_fuera,
        "precision": round(sum(precisiones) / n, 3),
        "exhaustividad": round(sum(exhaustividades) / n, 3),
        "rechazo_correcto_fuera_de_corpus": f"{rechazos_ok}/{n_fuera}",
        "detalle": filas,
    }


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    modo = next((a for a in argv if a in ("real", "simulado")), None)
    umbral = float(argv[argv.index("--umbral") + 1]) if "--umbral" in argv else None
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")
    servicio = rag.ServicioRAG(modo=modo)
    servicio.sincronizar_indice()
    r = evaluar(servicio, umbral=umbral)
    print(json.dumps({k: v for k, v in r.items() if k != "detalle"}, ensure_ascii=False, indent=2))
    salida = os.path.join(rag.RAIZ, "docs", f"evaluacion_recuperacion_{r['modo']}.json")
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    print(f"Detalle guardado en {os.path.relpath(salida, rag.RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
