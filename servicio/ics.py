"""Calendario iCalendar (RFC 5545) con los vencimientos futuros: se importa en Google Calendar, Outlook o el
calendario del telefono, que se encargan de recordar (alarmas 30 y 1 dia antes)."""
import hashlib
from datetime import date, datetime, timedelta, timezone


def _escapar(texto):
    return (texto.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n"))


def _plegar(linea):
    """Lineas de maximo 75 octetos; la continuacion empieza con un espacio."""
    datos = linea.encode("utf-8")
    if len(datos) <= 75:
        return [linea]
    partes, actual = [], ""
    for caracter in linea:
        limite = 75 if not partes else 74
        if len((actual + caracter).encode("utf-8")) > limite:
            partes.append(actual)
            actual = ""
        actual += caracter
    partes.append(actual)
    return [partes[0]] + [" " + p for p in partes[1:]]


def generar(eventos, hoy=None):
    """eventos: [{"clave", "titulo", "fecha" (AAAA-MM-DD), "descripcion"}]. Solo incluye fechas de hoy en adelante."""
    hoy = hoy or date.today()
    sello = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//FLOTAPP//Vencimientos//ES", "CALSCALE:GREGORIAN",
              "METHOD:PUBLISH", "X-WR-CALNAME:FLOTAPP vencimientos"]
    for e in eventos:
        fecha = date.fromisoformat(e["fecha"])
        if fecha < hoy:
            continue
        uid = hashlib.sha1(f"{e['clave']}|{e['fecha']}".encode("utf-8")).hexdigest()[:20] + "@flotapp"
        lineas += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{sello}",
                   f"DTSTART;VALUE=DATE:{fecha:%Y%m%d}", f"DTEND;VALUE=DATE:{fecha + timedelta(days=1):%Y%m%d}",
                   f"SUMMARY:{_escapar(e['titulo'])}", f"DESCRIPTION:{_escapar(e.get('descripcion', ''))}",
                   "TRANSP:TRANSPARENT"]
        for dias in (30, 1):
            lineas += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escapar(e['titulo'])}",
                       f"TRIGGER:-P{dias}D", "END:VALARM"]
        lineas.append("END:VEVENT")
    lineas.append("END:VCALENDAR")
    return "\r\n".join(l for linea in lineas for l in _plegar(linea)) + "\r\n"
