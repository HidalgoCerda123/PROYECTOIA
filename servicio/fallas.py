"""Errores esperados del servicio. Cada uno lleva su estado HTTP y su codigo; errores.py los traduce al
formato comun {codigo, mensaje[, datos]}."""


class ErrorServicio(Exception):
    estado = 500
    codigo = "error_interno"

    def __init__(self, mensaje, datos=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.datos = datos


class NoAutenticado(ErrorServicio):
    estado, codigo = 401, "no_autenticado"


class SinPermiso(ErrorServicio):
    estado, codigo = 403, "sin_permiso"


class NoEncontrado(ErrorServicio):
    estado, codigo = 404, "no_encontrado"


class RequiereAprobacion(ErrorServicio):
    estado, codigo = 409, "requiere_aprobacion"


class YaExiste(ErrorServicio):
    estado, codigo = 409, "ya_existe"


class YaConfigurado(ErrorServicio):
    estado, codigo = 409, "ya_configurado"


class ArchivoMuyGrande(ErrorServicio):
    estado, codigo = 413, "archivo_muy_grande"


class ArchivoInvalido(ErrorServicio):
    estado, codigo = 422, "archivo_invalido"


class DocumentoIlegible(ErrorServicio):
    estado, codigo = 422, "documento_ilegible"


class DatoInvalido(ErrorServicio):
    estado, codigo = 422, "entrada_invalida"


class DemasiadosIntentos(ErrorServicio):
    estado, codigo = 429, "demasiados_intentos"


class ModeloNoDisponible(ErrorServicio):
    estado, codigo = 503, "modelo_no_disponible"


class CanalNoDisponible(ErrorServicio):
    estado, codigo = 503, "canal_no_disponible"
