"""Esquema de la respuesta de la IA. Es lo único que la IA puede devolver."""

from typing import Literal

from pydantic import BaseModel, Field

from comparador.modelos import NombreCampo


class CitaIA(BaseModel):
    pagina: int | None = Field(default=None, ge=1)
    linea: int = Field(ge=1)
    texto: str


class CampoIA(BaseModel):
    campo: NombreCampo
    valor: float | None = None
    unidad: str | None = None
    regimen: str | None = None
    estado: Literal["extraido", "no_indicado"]
    cita: CitaIA | None = None


class RespuestaIA(BaseModel):
    campos: list[CampoIA]
