"""Comprobacion de fundamentacion: bloquea en la SALIDA una respuesta que afirma algo comprobable que
no esta en los fragmentos recuperados.

Detecta (automatizable):
    - fuente inventada: cita [archivo.md] que no estaba entre los fragmentos recuperados.
    - cifra inventada: un numero (dias, cuotas, montos) que no aparece en el contexto.
    - fecha inventada: "31 de mayo" o "2027-05-31" que no aparece en el contexto.
No detecta (limitacion declarada, LIM-03 en docs/limitaciones.md): una afirmacion falsa sin cifras ni
fechas, por ejemplo "el SOAP cubre danos materiales". Esa queda a cargo del prompt y de la cita.
"""
import re
import unicodedata

MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre"
PATRON_CITA = re.compile(r"\[([^\[\]]+?\.(?:md|txt))\]", re.IGNORECASE)
PATRON_FECHA_TEXTO = re.compile(rf"\b(\d{{1,2}})\s+de\s+({MESES})\b")
PATRON_FECHA_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
PATRON_NUMERO = re.compile(r"\b\d+\b")


def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return " ".join("".join(c for c in sin_tildes if unicodedata.category(c) != "Mn").split())


def fuentes_inventadas(respuesta, disponibles):
    return sorted({c for c in PATRON_CITA.findall(respuesta) if c not in disponibles})


def afirmaciones_sin_respaldo(respuesta, contexto):
    """Fechas y cifras de la respuesta que no aparecen en el contexto."""
    texto = _normalizar(PATRON_CITA.sub(" ", respuesta))
    ctx = _normalizar(contexto)
    faltan = []
    for dia, mes in PATRON_FECHA_TEXTO.findall(texto):
        if not re.search(rf"\b{dia}\s+de\s+{mes}\b", ctx):
            faltan.append(f"{dia} de {mes}")
    for iso in PATRON_FECHA_ISO.findall(texto):
        if iso not in ctx:
            faltan.append(iso)
    resto = PATRON_FECHA_ISO.sub(" ", PATRON_FECHA_TEXTO.sub(" ", texto))
    for numero in PATRON_NUMERO.findall(resto):
        if not re.search(rf"(?<!\d){numero}(?!\d)", ctx):
            faltan.append(numero)
    return faltan


def verificar(respuesta, disponibles, contexto):
    """Devuelve (ok, motivos). motivos solo trae categorias y conteos, nunca el texto (va a los logs)."""
    motivos = {}
    inventadas = fuentes_inventadas(respuesta, disponibles)
    if inventadas:
        motivos["fuente_inventada"] = len(inventadas)
    sin_respaldo = afirmaciones_sin_respaldo(respuesta, contexto)
    if sin_respaldo:
        motivos["cifra_o_fecha_sin_respaldo"] = len(sin_respaldo)
    return not motivos, motivos
