"""Modelos de entrada y salida de la API, con sus restricciones."""
from typing import Annotated, Dict, List, Optional

from pydantic import BaseModel, Field, StrictBool, StringConstraints

from servicio.config import MAX_PREGUNTA

# Formatos chilenos: AAAA11, AA1111, AAA11 (como miniapp.PATRON_PATENTE). Se aceptan minusculas y se
# normalizan a mayusculas en la ruta: "abcd12" es la misma patente (hallazgo MP-06 de la matriz).
PATRON_PATENTE = r"^([A-Za-z]{4}\d{2}|[A-Za-z]{2}\d{4}|[A-Za-z]{3}\d{2})$"
PATRON_APROBACION = r"^[0-9a-f]{12}$"

Pregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_PREGUNTA)]


class Salud(BaseModel):
    estado: str = Field(examples=["ok"])
    modelo_activo: str = Field(description="simulado o real", examples=["simulado"])


class ConsultaEntrada(BaseModel):
    pregunta: Pregunta = Field(description=f"Pregunta en lenguaje natural (1 a {MAX_PREGUNTA} caracteres).",
                               examples=["¿Desde cuándo rige el SOAP anual?"])


class ConsultaSalida(BaseModel):
    respuesta: str
    fuentes: List[str] = Field(description="Archivos del corpus que respaldan la respuesta; vacio si no hay informacion.")
    trace_id: str
    modelo_activo: str


class DocumentoSalida(BaseModel):
    tipo: str
    vencimiento: Optional[str] = Field(description="AAAA-MM-DD, o null si el documento no vence.")
    estado: str = Field(description="VIGENTE, POR VENCER, VENCIDO o SIN VENCIMIENTO.")
    dias: Optional[int] = Field(description="Dias hasta el vencimiento (negativo si ya vencio).")


class DocumentosPatente(BaseModel):
    patente: str
    documentos: List[DocumentoSalida]


class ResumenSalida(BaseModel):
    patentes: List[DocumentosPatente]
    totales: Dict[str, int] = Field(description="Cantidad de documentos por estado.")


class RegistroSalida(BaseModel):
    patente: str
    tipo: str
    vencimiento: Optional[str]
    estado_registro: str = Field(description="registrado (nuevo) o ya_registrado (el mismo PDF ya estaba).")


class PropuestaSalida(BaseModel):
    id: str
    propuesta: dict


class DecisionEntrada(BaseModel):
    aprobar: StrictBool = Field(description="true aplica el cambio de fecha; false lo descarta.")


class DecisionSalida(BaseModel):
    id: str
    aprobado: bool
    aplicado: bool


class ErrorSalida(BaseModel):
    codigo: str = Field(examples=["entrada_invalida"])
    mensaje: str
    datos: Optional[dict] = Field(default=None, description="Solo en 409: id de la aprobacion y el cambio propuesto.")
