"""Modelos de datos compartidos por todas las etapas."""

import shutil
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

NombreCampo = Literal["potencia", "precio", "plazo_entrega_dias", "garantia_meses"]
Estado = Literal["extraido", "no_indicado", "no_verificado", "ambiguo"]


class Origen(BaseModel):
    """De dónde salió un dato: el texto exacto y su ubicación en el documento."""

    archivo: str
    pagina: int | None = Field(default=None, ge=1)  # nula en .txt
    linea: int = Field(ge=1)
    texto: str


class Campo(BaseModel):
    """Un dato extraído de una cotización, con su origen y su estado."""

    oferta: str
    campo: NombreCampo
    valor: float | None = None
    unidad: str | None = None  # kW/kVA, USD/EUR, dias, meses
    regimen: str | None = None  # COP/PRP, solo para la potencia
    estado: Estado
    metodo: str
    origen: Origen | None = None
    candidatos: list[Origen] = Field(default_factory=list)  # solo en ambiguo

    @model_validator(mode="after")
    def _coherencia_de_estado(self) -> "Campo":
        if self.estado == "no_indicado" and (self.valor is not None or self.origen is not None):
            raise ValueError("un campo no_indicado no puede tener valor ni origen")
        if self.estado == "extraido" and (self.valor is None or self.origen is None):
            raise ValueError("un campo extraido necesita valor y origen")
        if self.estado == "ambiguo" and (self.valor is not None or len(self.candidatos) < 2):
            raise ValueError("un campo ambiguo no tiene valor y necesita al menos 2 candidatos")
        if self.estado != "ambiguo" and self.candidatos:
            raise ValueError("solo un campo ambiguo tiene candidatos")
        return self


class Oferta(BaseModel):
    """Una cotización consolidada: una fila de silver/ofertas.parquet."""

    oferta: str
    archivo: str
    sha256: str
    potencia: float | None = None
    unidad_potencia: str | None = None
    regimen: str | None = None
    precio: float | None = None
    moneda: str | None = None
    tipo_cambio: float | None = None  # a USD; 1 si ya está en USD
    precio_usd: float | None = None
    plazo_entrega_dias: float | None = None
    garantia_meses: float | None = None
    faltantes: list[NombreCampo] = Field(default_factory=list)  # campos sin valor extraido
    duplicada_de: str | None = None  # R01: oferta original de la que es copia


class Decision(BaseModel):
    """Una línea del log de decisiones."""

    regla: str
    oferta: str | None = None
    resultado: str
    motivo: str


class Requisito(BaseModel):
    potencia_min: float = Field(gt=0)
    unidad: str
    regimen: str


class Solicitud(BaseModel):
    solicitud: str
    requisito: Requisito
    tipo_cambio: dict[str, float]
    fecha: date = Field(default_factory=date.today)  # fecha de proceso: define la partición

    def ruta(self, lake: Path, capa: str, nueva: bool = False) -> Path:
        """Partición de una capa: <capa>/anio=AAAA/mes=MM/dia=DD/solicitud=<id>.

        Con `nueva=True` la partición del día se vacía y se reescribe completa: correr dos
        veces el mismo día da el mismo resultado. Las particiones de otros días no se tocan.
        """
        f = self.fecha
        ruta = (
            lake
            / capa
            / f"anio={f.year}"
            / f"mes={f.month:02d}"
            / f"dia={f.day:02d}"
            / f"solicitud={self.solicitud}"
        )
        if nueva and ruta.exists():
            shutil.rmtree(ruta)
        return ruta

    @classmethod
    def desde_yaml(cls, ruta: Path) -> "Solicitud":
        with open(ruta, encoding="utf-8") as archivo:
            return cls.model_validate(yaml.safe_load(archivo))
