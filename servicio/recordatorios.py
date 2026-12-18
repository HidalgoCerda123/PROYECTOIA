"""Recordatorios automaticos: avisa 30, 15 y 1 dia antes de cada vencimiento, cuando algo vence y cuando una
mantencion se acerca por kilometraje; los lunes manda ademas un resumen semanal de la flota.

Cada aviso se envia UNA vez: la clave (documento, fecha, umbral) queda en data/avisos.json. Si el documento se
renueva, la fecha cambia y los avisos vuelven a correr. Si el proceso no corrio algunos dias, al volver manda
el umbral que corresponde hoy (no uno por cada dia perdido).

Canal: correo electronico (SMTP), un solo correo por ejecucion con todos los avisos pendientes.
  Se configura con SMTP_HOST, SMTP_PUERTO, SMTP_SEGURIDAD, SMTP_USUARIO, SMTP_CLAVE, SMTP_REMITENTE y
  AVISOS_CORREO_PARA (ver servicio/config.py). La clave nunca se registra en logs ni en errores.
  Mientras el correo no este configurado, los avisos quedan en la bandeja local (data/avisos_bandeja.jsonl),
  que muestra la interfaz: asi no se pierden y la demo funciona sin credenciales.

Ejecucion periodica (servicio "recordatorios" de compose):
    python -m servicio.recordatorios --cada-horas 6
Una sola vez:  python -m servicio.recordatorios
"""
import argparse
import os
import smtplib
import ssl
import sys
import time
from datetime import date, datetime
from email.message import EmailMessage

import servicio_rag
from servicio import almacen, auditoria, config, logica
from servicio.fallas import CanalNoDisponible

def _fecha(iso):
    return date.fromisoformat(iso).strftime("%d-%m-%Y")


def _umbral(dias):
    if dias < 0:
        return "vencido"
    for u in sorted(config.UMBRALES_AVISO):
        if dias <= u:
            return f"{u}d"
    return None


def _texto(sujeto, tipo, dias, vencimiento):
    if dias < 0:
        return f"VENCIDO: {tipo} de {sujeto} vencio el {_fecha(vencimiento)} (hace {-dias} dias)."
    if dias == 0:
        return f"VENCE HOY: {tipo} de {sujeto} ({_fecha(vencimiento)})."
    return f"{tipo} de {sujeto} vence en {dias} {'dia' if dias == 1 else 'dias'} ({_fecha(vencimiento)})."


def pendientes(hoy=None):
    """Avisos que corresponden hoy y que todavia no se enviaron."""
    hoy = hoy or date.today()
    enviados = almacen.leer_json(config.ruta("avisos.json"), {})
    r = logica.resumen(hoy)
    candidatos = []
    for v in r["patentes"]:
        for d in v["documentos"]:
            candidatos.append((v["patente"], f"{v['patente']}|{d['tipo']}", d))
        m = v["mantencion"]
        if m and m["estado"] != "VIGENTE":
            texto = (f"Mantencion de {v['patente']}: {'pasada por' if m['restante_km'] < 0 else 'faltan'} "
                     f"{abs(m['restante_km']):,} km (proxima a los {m['proxima_km']:,} km).".replace(",", "."))
            clave = f"{v['patente']}|mantencion|{m['proxima_km']}|{m['estado']}"
            if clave not in enviados:
                candidatos.append((None, clave, {"texto": texto}))
    for c in r["conductores"]:
        for d in c["documentos"]:
            candidatos.append((c["titular"], f"licencia|{c['id']}", d))

    avisos = []
    for sujeto, base, d in candidatos:
        if "texto" in d:
            avisos.append({"clave": base, "texto": d["texto"]})
            continue
        if d["dias"] is None:
            continue
        umbral = _umbral(d["dias"])
        clave = f"{base}|{d['vencimiento']}|{umbral}"
        if umbral and clave not in enviados:
            avisos.append({"clave": clave, "texto": _texto(sujeto, d["tipo"], d["dias"], d["vencimiento"])})
    semana = f"semanal|{hoy.isocalendar()[0]}-W{hoy.isocalendar()[1]:02d}"
    if hoy.weekday() == 0 and semana not in enviados and (r["patentes"] or r["conductores"]):
        t = r["totales"]
        avisos.append({"clave": semana, "texto": (
            f"Resumen semanal FLOTAPP: {len(r['patentes'])} vehiculos, {len(r['conductores'])} conductores. "
            f"Vencidos {t.get('VENCIDO', 0)}, por vencer {t.get('POR VENCER', 0)}, vigentes {t.get('VIGENTE', 0)}.")})
    return avisos


def config_correo():
    """Configuracion SMTP desde el entorno, o None si falta algo esencial (servidor, remitente o destinatarios)."""
    para = [c.strip() for c in os.getenv("AVISOS_CORREO_PARA", "").split(",") if c.strip()]
    usuario = os.getenv("SMTP_USUARIO", "").strip()
    remitente = os.getenv("SMTP_REMITENTE", "").strip() or usuario
    host = os.getenv("SMTP_HOST", "").strip()
    if not (host and remitente and para):
        return None
    seguridad = os.getenv("SMTP_SEGURIDAD", "starttls").strip().lower()
    puerto = int(os.getenv("SMTP_PUERTO", "").strip() or (465 if seguridad == "ssl" else 587))
    return {"host": host, "puerto": puerto, "seguridad": seguridad, "usuario": usuario,
            "clave": os.getenv("SMTP_CLAVE", ""), "remitente": remitente, "para": para}


def canal():
    return "correo" if config_correo() else "bandeja"


def armar_correo(avisos, hoy, cfg):
    vencidos = sum(a["texto"].startswith("VENCIDO") for a in avisos)
    asunto = (f"FLOTAPP: {len(avisos)} {'aviso' if len(avisos) == 1 else 'avisos'} de vencimiento"
              + (f" ({vencidos} vencido{'s' if vencidos > 1 else ''})" if vencidos else ""))
    cuerpo = (f"Recordatorios de FLOTAPP al {hoy.strftime('%d-%m-%Y')}:\n\n"
              + "\n".join(f"- {a['texto']}" for a in avisos)
              + "\n\nRecibes estos avisos 30, 15 y 1 dia antes de cada vencimiento, cuando algo vence, cuando una "
                "mantencion se acerca y, los lunes, un resumen semanal. Cada aviso se envia una sola vez.\n")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = asunto, cfg["remitente"], ", ".join(cfg["para"])
    msg.set_content(cuerpo)
    return msg


def _enviar_correo(msg, cfg):
    try:
        contexto = ssl.create_default_context()
        if cfg["seguridad"] == "ssl":
            smtp = smtplib.SMTP_SSL(cfg["host"], cfg["puerto"], timeout=20, context=contexto)
        else:
            smtp = smtplib.SMTP(cfg["host"], cfg["puerto"], timeout=20)
        with smtp:
            if cfg["seguridad"] == "starttls":
                smtp.starttls(context=contexto)
            if cfg["usuario"]:
                smtp.login(cfg["usuario"], cfg["clave"])
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError, ValueError) as error:  # sin detalles: podrian incluir la clave
        servicio_rag.evento("recordatorio_fallido", canal="correo", tipo=type(error).__name__)
        raise CanalNoDisponible("El servidor de correo no acepto el aviso; se reintentara en la proxima ejecucion.")


def ejecutar(hoy=None, usuario="sistema"):
    """Envia los avisos pendientes. Un aviso que falla no se marca: se reintenta la proxima vez."""
    hoy = hoy or date.today()
    avisos = pendientes(hoy)
    cfg = config_correo()
    via = "correo" if cfg else "bandeja"
    if avisos:
        if cfg:
            _enviar_correo(armar_correo(avisos, hoy, cfg), cfg)
        else:
            almacen.anexar_jsonl(config.ruta("avisos_bandeja.jsonl"), {
                "fecha": datetime.now().isoformat(timespec="seconds"), "avisos": [a["texto"] for a in avisos]})
        with almacen.CERROJO:
            enviados = almacen.leer_json(config.ruta("avisos.json"), {})
            enviados.update({a["clave"]: hoy.isoformat() for a in avisos})
            almacen.escribir_json(config.ruta("avisos.json"), enviados)
        auditoria.registrar(usuario, "recordatorios_enviados", canal=via, cantidad=len(avisos))
    servicio_rag.evento("recordatorios", canal=via, cantidad=len(avisos))
    return {"canal": via, "enviados": len(avisos), "avisos": [a["texto"] for a in avisos]}


def bandeja(limite=20):
    return list(reversed(almacen.leer_jsonl(config.ruta("avisos_bandeja.jsonl"), ultimos=limite)))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Envia los recordatorios de vencimiento pendientes.")
    parser.add_argument("--cada-horas", type=float, default=0, help="repetir cada N horas (0 = una sola vez)")
    args = parser.parse_args(argv)
    servicio_rag.configurar_logging(archivo=False, propagar=True)
    while True:
        try:
            r = ejecutar(usuario="programado")
            print(f"{datetime.now():%Y-%m-%d %H:%M} canal={r['canal']} enviados={r['enviados']}", flush=True)
        except Exception as error:  # el ciclo no se detiene por un error puntual (red, archivo)
            print(f"{datetime.now():%Y-%m-%d %H:%M} error: {type(error).__name__}", flush=True)
        if not args.cada_horas:
            return 0
        time.sleep(args.cada_horas * 3600)


if __name__ == "__main__":
    sys.exit(main())
