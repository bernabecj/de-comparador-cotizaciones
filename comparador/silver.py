"""Capa silver: campos extraídos con su origen."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from comparador.modelos import Campo, Solicitud

COLUMNAS_CAMPOS = [
    "oferta",
    "campo",
    "valor",
    "unidad",
    "regimen",
    "estado",
    "metodo",
    "origen_archivo",
    "origen_pagina",
    "origen_linea",
    "origen_texto",
    "candidatos",
]


@dataclass
class ResumenCampos:
    total: int
    por_estado: dict[str, int]
    ruta: Path


def _fila(campo: Campo) -> dict:
    origen = campo.origen
    return {
        "oferta": campo.oferta,
        "campo": campo.campo,
        "valor": campo.valor,
        "unidad": campo.unidad,
        "regimen": campo.regimen,
        "estado": campo.estado,
        "metodo": campo.metodo,
        "origen_archivo": origen.archivo if origen else None,
        "origen_pagina": origen.pagina if origen else None,
        "origen_linea": origen.linea if origen else None,
        "origen_texto": origen.texto if origen else None,
        "candidatos": json.dumps([c.model_dump() for c in campo.candidatos], ensure_ascii=False),
    }


def escribir_campos(campos: list[Campo], lake: Path, solicitud: Solicitud) -> ResumenCampos:
    destino = lake / "silver" / f"solicitud={solicitud.solicitud}"
    destino.mkdir(parents=True, exist_ok=True)

    tabla = pd.DataFrame([_fila(c) for c in campos], columns=COLUMNAS_CAMPOS).astype(
        {"valor": "float64", "origen_pagina": "Int64", "origen_linea": "Int64"}
    )
    ruta = destino / "campos.parquet"
    tabla.to_parquet(ruta, index=False)

    return ResumenCampos(
        total=len(tabla),
        por_estado=tabla["estado"].value_counts().to_dict(),
        ruta=ruta,
    )
