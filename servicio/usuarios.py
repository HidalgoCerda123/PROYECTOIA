"""Usuarios, claves, sesiones y roles.

Roles:  dueno     todo, incluido aprobar cambios de fecha, enviar recordatorios, ver historial y crear usuarios.
        encargado sube y confirma documentos, pregunta, registra mantenciones y descarga calendario/archivos.

Claves: PBKDF2-HMAC-SHA256 con sal propia (200.000 iteraciones); nunca se guardan ni se registran en claro.
Sesiones: token aleatorio de 256 bits que solo vive en memoria como huella SHA-256 (reiniciar la API las cierra).
Fuerza bruta: 5 intentos fallidos en 5 minutos bloquean ese usuario por 5 minutos (429).

Primer usuario, de dos formas:
  - si no hay ninguno y existe FLOTAPP_ADMIN_CLAVE, se crea el dueno FLOTAPP_ADMIN_USUARIO (o "admin");
  - si no hay ninguno y tampoco esa variable, la pagina ofrece "Crea la cuenta del dueno" (POST /configuracion-inicial).
    Sirve UNA sola vez: apenas existe un usuario responde 409 y los demas los crea el dueno.
Desde la linea de comandos (pide la clave sin mostrarla):
    python -m servicio.usuarios crear NOMBRE --rol encargado
    docker compose exec api python -m servicio.usuarios crear NOMBRE --rol dueno
"""
import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sys
import threading
import time
from datetime import datetime, timedelta

from servicio import almacen, auditoria, config
from servicio.fallas import DatoInvalido, DemasiadosIntentos, NoAutenticado, SinPermiso, YaConfigurado, YaExiste

ARCHIVO = "usuarios.json"
ROLES = ("dueno", "encargado")
ITERACIONES = 200_000
MIN_CLAVE = 10
PATRON_USUARIO = re.compile(r"^[a-z0-9_.-]{3,32}$")
MAX_FALLOS, VENTANA_S = 5, 300

_sesiones = {}   # huella del token -> {usuario, expira}
_fallos = {}     # usuario -> [instantes de intentos fallidos]
_cerrojo = threading.Lock()


def _huella_clave(clave, sal):
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), ITERACIONES).hex()


def _huella_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _cargar():
    return almacen.leer_json(config.ruta(ARCHIVO), {})


def _asegurar_admin(usuarios):
    """Crea el primer dueno desde el entorno, solo si todavia no hay usuarios."""
    clave = os.getenv("FLOTAPP_ADMIN_CLAVE")
    if usuarios or not clave:
        return usuarios
    nombre = (os.getenv("FLOTAPP_ADMIN_USUARIO") or "admin").strip().lower()
    return crear(nombre, clave, "dueno", por="sistema")


def listar():
    with almacen.CERROJO:
        usuarios = _asegurar_admin(_cargar())
    return [{"usuario": u, "rol": d["rol"], "creado": d.get("creado")} for u, d in sorted(usuarios.items())]


def configuracion_pendiente():
    """True solo mientras no existe ningun usuario (ni siquiera el de FLOTAPP_ADMIN_CLAVE)."""
    return not listar()


def crear_dueno_inicial(usuario, clave):
    """Primer uso: crea el dueno y abre su sesion. Solo funciona si no hay ningun usuario (si no, 409)."""
    crear(usuario, clave, "dueno", por=(usuario or "").strip().lower(), solo_si_vacio=True)
    return iniciar_sesion(usuario, clave)


def crear(usuario, clave, rol, por, solo_si_vacio=False):
    usuario = (usuario or "").strip().lower()
    if not PATRON_USUARIO.match(usuario):
        raise DatoInvalido("usuario: de 3 a 32 caracteres: letras minusculas, numeros, punto, guion o guion bajo.")
    if rol not in ROLES:
        raise DatoInvalido(f"rol: debe ser uno de {', '.join(ROLES)}.")
    if len(clave or "") < MIN_CLAVE:
        raise DatoInvalido(f"clave: debe tener al menos {MIN_CLAVE} caracteres.")
    with almacen.CERROJO:
        usuarios = _cargar()
        # se comprueba dentro del mismo cerrojo que la escritura: dos primeros usos a la vez no crean dos duenos
        if solo_si_vacio and usuarios:
            raise YaConfigurado("FLOTAPP ya tiene usuarios: inicia sesion o pide una cuenta al dueño.")
        if usuario in usuarios:
            raise YaExiste(f"El usuario {usuario} ya existe.")
        sal = secrets.token_hex(16)
        usuarios[usuario] = {"rol": rol, "sal": sal, "huella": _huella_clave(clave, sal),
                             "creado": datetime.now().isoformat(timespec="seconds")}
        almacen.escribir_json(config.ruta(ARCHIVO), usuarios)
    auditoria.registrar(por, "usuario_creado", cuenta=usuario, rol=rol)
    return usuarios


def iniciar_sesion(usuario, clave):
    usuario = (usuario or "").strip().lower()
    ahora = time.time()
    with _cerrojo:
        recientes = [t for t in _fallos.get(usuario, []) if ahora - t < VENTANA_S]
        _fallos[usuario] = recientes
        if len(recientes) >= MAX_FALLOS:
            raise DemasiadosIntentos("Demasiados intentos fallidos. Espera 5 minutos e intenta de nuevo.")
    with almacen.CERROJO:
        usuarios = _asegurar_admin(_cargar())
    datos = usuarios.get(usuario)
    # se calcula la huella aunque el usuario no exista: el tiempo de respuesta no revela si existe
    sal = datos["sal"] if datos else "00" * 16
    correcta = hmac.compare_digest(_huella_clave(clave or "", sal), datos["huella"] if datos else "")
    if not (datos and correcta):
        with _cerrojo:
            _fallos.setdefault(usuario, []).append(ahora)
        raise NoAutenticado("Usuario o clave incorrectos.")
    with _cerrojo:
        _fallos.pop(usuario, None)
        token = secrets.token_urlsafe(32)
        expira = datetime.now() + timedelta(hours=config.horas_sesion())
        _sesiones[_huella_token(token)] = {"usuario": usuario, "expira": expira}
    return {"token": token, "usuario": usuario, "rol": datos["rol"], "expira": expira.isoformat(timespec="seconds")}


def cerrar_sesion(token):
    with _cerrojo:
        _sesiones.pop(_huella_token(token), None)


def sesion(autorizacion):
    """Valida la cabecera 'Authorization: Bearer <token>'. Devuelve {usuario, rol}."""
    if not autorizacion or not autorizacion.startswith("Bearer "):
        raise NoAutenticado("Inicia sesion para usar FLOTAPP (falta la cabecera Authorization: Bearer <token>).")
    token = autorizacion[len("Bearer "):].strip()
    with _cerrojo:
        s = _sesiones.get(_huella_token(token))
        if s and s["expira"] < datetime.now():
            _sesiones.pop(_huella_token(token), None)
            s = None
    if not s:
        raise NoAutenticado("La sesion no es valida o expiro. Inicia sesion de nuevo.")
    datos = _cargar().get(s["usuario"])
    if not datos:  # el usuario fue eliminado o se cambio la carpeta de datos
        raise NoAutenticado("La sesion no es valida o expiro. Inicia sesion de nuevo.")
    return {"usuario": s["usuario"], "rol": datos["rol"], "token": token}


def exigir_rol(actual, *roles):
    if actual["rol"] not in roles:
        raise SinPermiso(f"Tu rol ({actual['rol']}) no puede hacer esto; se necesita: {', '.join(roles)}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Administrar usuarios de FLOTAPP")
    sub = parser.add_subparsers(dest="comando", required=True)
    c = sub.add_parser("crear", help="crea un usuario (pide la clave sin mostrarla)")
    c.add_argument("usuario")
    c.add_argument("--rol", choices=ROLES, default="encargado")
    sub.add_parser("listar", help="lista usuarios y roles")
    args = parser.parse_args(argv)
    if args.comando == "listar":
        for u in listar():
            print(f"{u['usuario']:<20} {u['rol']}")
        return 0
    clave = getpass.getpass("Clave (minimo 10 caracteres): ")
    if clave != getpass.getpass("Repite la clave: "):
        print("Las claves no coinciden.")
        return 1
    try:
        crear(args.usuario, clave, args.rol, por="consola")
    except (DatoInvalido, YaExiste) as error:
        print(error.mensaje)
        return 1
    print(f"Usuario {args.usuario.lower()} creado con rol {args.rol}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
