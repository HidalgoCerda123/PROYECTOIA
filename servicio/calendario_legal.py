"""Fechas que fija la norma chilena, para revisar la lectura del modelo y sugerir vencimientos.

Reglas (vehiculos particulares; resumidas en corpus/calendario_vencimientos.md, verificar en fuentes oficiales):
  - Permiso de circulacion y SOAP anual: vencen el 31 de marzo.
  - Revision tecnica y certificado de gases: vencen el ultimo dia del mes que corresponde al ultimo digito
    de la patente: 9 enero, 0 febrero, 1 abril, 2 mayo, 3 junio, 4 julio, 5 agosto, 6 septiembre,
    7 octubre, 8 noviembre (marzo y diciembre no se asignan).
Son ADVERTENCIAS, no bloqueos: hay excepciones reales (vehiculos nuevos, taxis, buses, segunda cuota del
permiso, SOAP de vigencia distinta), asi que decide la persona que confirma el documento.
"""
import calendar
from datetime import date

MES_POR_DIGITO = {9: 1, 0: 2, 1: 4, 2: 5, 3: 6, 4: 7, 5: 8, 6: 9, 7: 10, 8: 11}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
TIPOS_31_MARZO = ("Permiso de circulacion", "SOAP")
TIPOS_POR_DIGITO = ("Revision tecnica", "Certificado de gases")


def mes_por_patente(patente):
    digitos = [c for c in (patente or "") if c.isdigit()]
    return MES_POR_DIGITO[int(digitos[-1])] if digitos else None


def _ultimo_dia(anio, mes):
    return date(anio, mes, calendar.monthrange(anio, mes)[1])


def advertencias(tipo, patente, vencimiento):
    """Lista de textos (vacia si la fecha calza con la regla o no hay regla para ese tipo)."""
    if not vencimiento:
        return []
    fecha = date.fromisoformat(vencimiento)
    if tipo in TIPOS_31_MARZO and (fecha.month, fecha.day) != (3, 31):
        return [f"El {tipo} normalmente vence el 31 de marzo; el documento dice {fecha.strftime('%d-%m-%Y')}. "
                "Revisa la fecha antes de confirmar."]
    if tipo in TIPOS_POR_DIGITO and patente:
        mes = mes_por_patente(patente)
        if mes and (fecha.month != mes or fecha != _ultimo_dia(fecha.year, mes)):
            return [f"Para la patente {patente} (termina en {[c for c in patente if c.isdigit()][-1]}) la {tipo.lower()} "
                    f"suele vencer el ultimo dia de {MESES[mes - 1]}; el documento dice {fecha.strftime('%d-%m-%Y')}. "
                    "Revisa la fecha antes de confirmar."]
    return []


def _proximo(fecha_en_anio, hoy):
    """La primera ocurrencia (este anio o el siguiente) que no haya pasado."""
    actual = fecha_en_anio(hoy.year)
    return actual if actual >= hoy else fecha_en_anio(hoy.year + 1)


def sugerencias(patente, hoy=None):
    hoy = hoy or date.today()
    marzo = _proximo(lambda a: date(a, 3, 31), hoy)
    salida = [{"tipo": t, "vencimiento_sugerido": marzo.isoformat(), "regla": "vence el 31 de marzo de cada anio"}
              for t in TIPOS_31_MARZO]
    mes = mes_por_patente(patente)
    if mes:
        fecha = _proximo(lambda a: _ultimo_dia(a, mes), hoy)
        regla = f"patentes terminadas en {[c for c in patente if c.isdigit()][-1]}: ultimo dia de {MESES[mes - 1]}"
        salida += [{"tipo": t, "vencimiento_sugerido": fecha.isoformat(), "regla": regla} for t in TIPOS_POR_DIGITO]
    return {"patente": patente, "sugerencias": salida,
            "nota": "Calendario general para vehiculos particulares; confirma con tu documento o en fuentes oficiales."}
