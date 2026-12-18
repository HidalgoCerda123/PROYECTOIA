"""Modelos de entrada y salida de la API, con sus restricciones."""
from datetime import date
from typing import Annotated, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, StrictBool, StringConstraints

import miniapp
from servicio.config import MAX_PREGUNTA

# Formatos chilenos: AAAA11, AA1111, AAA11 (como miniapp.PATRON_PATENTE). Se aceptan minusculas y se
# normalizan a mayusculas en la ruta: "abcd12" es la misma patente (hallazgo MP-06 de la matriz).
PATRON_PATENTE = r"^([A-Za-z]{4}\d{2}|[A-Za-z]{2}\d{4}|[A-Za-z]{3}\d{2})$"
PATRON_ID = r"^[0-9a-f]{12}$"
PATRON_APROBACION = PATRON_ID
PATRON_CONDUCTOR = r"^[0-9a-f]{8}$"

Pregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_PREGUNTA)]
TipoDocumento = Literal[tuple(miniapp.TIPOS_DOCUMENTO)]
TipoVehiculo = Literal[tuple(miniapp.TIPOS_VEHICULO)]
Estado = Literal["VIGENTE", "POR VENCER", "VENCIDO", "SIN VENCIMIENTO"]


class Salud(BaseModel):
    estado: str = Field(examples=["ok"])
    modelo_activo: str = Field(description="simulado o real", examples=["simulado"])


# ---------------------------------------------------------------- sesiones y usuarios
class SesionEntrada(BaseModel):
    usuario: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    clave: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class SesionSalida(BaseModel):
    token: str = Field(description="Enviar como 'Authorization: Bearer <token>'. Solo se entrega una vez.")
    usuario: str
    rol: Literal["dueno", "encargado"]
    expira: str


class UsuarioActual(BaseModel):
    usuario: str
    rol: Literal["dueno", "encargado"]


class UsuarioEntrada(BaseModel):
    usuario: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-z0-9_.-]{3,32}$")]
    clave: Annotated[str, StringConstraints(min_length=10, max_length=128)]
    rol: Literal["dueno", "encargado"]


class ConfiguracionInicial(BaseModel):
    pendiente: bool = Field(description="true solo si todavia no existe ningun usuario: la pagina ofrece crear el dueno.")


class DuenoInicialEntrada(BaseModel):
    usuario: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-z0-9_.-]{3,32}$")]
    clave: Annotated[str, StringConstraints(min_length=10, max_length=128)]


class UsuarioSalida(BaseModel):
    usuario: str
    rol: str
    creado: Optional[str] = None


# ---------------------------------------------------------------- consultas
class ConsultaEntrada(BaseModel):
    pregunta: Pregunta = Field(description=f"Pregunta en lenguaje natural (1 a {MAX_PREGUNTA} caracteres).",
                               examples=["¿Desde cuándo rige el SOAP anual?"])


class ConsultaSalida(BaseModel):
    respuesta: str
    fuentes: List[str] = Field(description="Archivos del corpus que respaldan la respuesta; vacio si no hay informacion.")
    trace_id: str
    modelo_activo: str


# ---------------------------------------------------------------- flota
class DocumentoSalida(BaseModel):
    tipo: str
    vencimiento: Optional[str] = Field(description="AAAA-MM-DD, o null si el documento no vence.")
    estado: Estado
    dias: Optional[int] = Field(description="Dias hasta el vencimiento (negativo si ya vencio).")
    tiene_archivo: bool = Field(default=False, description="Si el PDF o foto original esta guardado para descargar.")


class MantencionEntrada(BaseModel):
    km_actual: int = Field(ge=0, le=2_000_000, description="Lo que marca hoy el odometro.")
    ultima_km: int = Field(ge=0, le=2_000_000, description="Kilometraje de la ultima mantencion.")
    cada_km: int = Field(ge=1000, le=100_000, description="Cada cuantos km toca mantencion (p. ej. 10000).")


class MantencionSalida(BaseModel):
    km_actual: int
    ultima_km: int
    cada_km: int
    actualizado: str
    proxima_km: int
    restante_km: int
    estado: Literal["VIGENTE", "POR VENCER", "VENCIDO"]


class MantencionRegistrada(MantencionSalida):
    patente: str


class DocumentosPatente(BaseModel):
    patente: str
    documentos: List[DocumentoSalida]
    mantencion: Optional[MantencionSalida] = None


class Conductor(BaseModel):
    id: str
    titular: str
    documentos: List[DocumentoSalida]


class ResumenSalida(BaseModel):
    patentes: List[DocumentosPatente]
    conductores: List[Conductor] = []
    totales: Dict[str, int] = Field(description="Cantidad de documentos, licencias y mantenciones por estado.")


# ---------------------------------------------------------------- subida, borradores y confirmacion
class SubidaSalida(BaseModel):
    estado_registro: Literal["pendiente_confirmacion", "registrado", "ya_registrado"]
    borrador_id: Optional[str] = Field(description="Id para revisar y confirmar en /borradores/{id}/confirmar.")
    patente: Optional[str]
    titular: Optional[str] = Field(description="Solo licencias de conducir: nombre del titular.")
    tipo: str
    vencimiento: Optional[str]
    advertencias: List[str] = Field(description="Diferencias con el calendario legal: revisar antes de confirmar.")


class ErrorArchivo(BaseModel):
    codigo: str
    mensaje: str


class ResultadoArchivo(BaseModel):
    archivo: str
    lectura: Optional[SubidaSalida] = Field(default=None, description="Lo que se leyo (si se pudo leer).")
    error: Optional[ErrorArchivo] = Field(default=None, description="Por que no se pudo leer ese archivo.")


class GrupoLote(BaseModel):
    clave: str = Field(description="Patente del vehiculo, o 'Conductor: nombre' para licencias.")
    tipos: List[str]


class LoteSalida(BaseModel):
    total: int
    leidos: int
    con_error: int
    por_vehiculo: List[GrupoLote] = Field(description="Documentos leidos agrupados por la patente detectada.")
    resultados: List[ResultadoArchivo]


class BorradorSalida(SubidaSalida):
    archivo: str
    creado: str


class ConfirmacionEntrada(BaseModel):
    """Todo es opcional: solo se envia lo que la persona corrige. Sin cuerpo ({}) se confirma tal como se leyo."""
    patente: Optional[Annotated[str, StringConstraints(strip_whitespace=True, pattern=PATRON_PATENTE)]] = None
    titular: Optional[Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]] = None
    tipo: Optional[TipoDocumento] = None
    vencimiento: Optional[date] = Field(default=None, description="AAAA-MM-DD corregida.")
    sin_vencimiento: StrictBool = Field(default=False, description="true si el documento no vence (p. ej. padron).")

    def correcciones(self):
        datos = self.model_dump()
        if self.vencimiento:
            datos["vencimiento"] = self.vencimiento.isoformat()
        return datos


class DescarteSalida(BaseModel):
    id: str
    descartado: bool


class PropuestaSalida(BaseModel):
    id: str
    propuesta: dict
    creado: Optional[str] = None


class DecisionEntrada(BaseModel):
    aprobar: StrictBool = Field(description="true aplica el cambio de fecha; false lo descarta.")


class DecisionSalida(BaseModel):
    id: str
    aprobado: bool
    aplicado: bool


# ---------------------------------------------------------------- calendario, avisos, metricas
class Sugerencia(BaseModel):
    tipo: str
    vencimiento_sugerido: str
    regla: str
    registrado: Optional[str] = Field(default=None, description="Fecha registrada hoy para ese tipo, si existe.")


class SugerenciasSalida(BaseModel):
    patente: str
    sugerencias: List[Sugerencia]
    nota: str


class MetricasLectura(BaseModel):
    leidos: int
    confirmados: int
    sin_correccion: int
    con_correccion: int
    descartados: int
    tasa_acierto: Optional[float] = Field(description="Confirmados sin correccion / confirmados: que tanto acierta el modelo.")
    correcciones_por_campo: Dict[str, int]


class RecordatoriosSalida(BaseModel):
    canal: Literal["correo", "bandeja"]
    enviados: int
    avisos: List[str]


class PendientesSalida(BaseModel):
    canal: Literal["correo", "bandeja"]
    avisos: List[str]


class EntradaBandeja(BaseModel):
    fecha: str
    avisos: List[str]


class EntradaHistorial(BaseModel):
    fecha: str
    usuario: str
    accion: str
    detalle: dict


class ErrorSalida(BaseModel):
    codigo: str = Field(examples=["entrada_invalida"])
    mensaje: str
    datos: Optional[dict] = Field(default=None, description="Solo en 409 de aprobacion: id y cambio propuesto.")
