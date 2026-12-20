"""Capa silver: campos extraídos con su origen y ofertas consolidadas (R01, R04)."""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from comparador.modelos import Campo, Oferta, Solicitud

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
    destino = solicitud.ruta(lake, "silver", nueva=True)  # primera tabla de silver del día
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


class MonedaSinTipoCambio(ValueError):
    """La solicitud no da tipo de cambio para la moneda de una oferta."""


DATOS = [
    "potencia",
    "unidad_potencia",
    "regimen",
    "precio",
    "moneda",
    "plazo_entrega_dias",
    "garantia_meses",
]


def _oferta(documento: dict, campos: list[Campo], solicitud: Solicitud) -> Oferta:
    validos = {c.campo: c for c in campos if c.estado == "extraido"}
    potencia, precio = validos.get("potencia"), validos.get("precio")
    plazo, garantia = validos.get("plazo_entrega_dias"), validos.get("garantia_meses")

    # R04: precio en USD con el tipo de cambio de la solicitud.
    tipo_cambio = precio_usd = None
    if precio:
        if precio.unidad == "USD":
            tipo_cambio = 1.0
        elif precio.unidad in solicitud.tipo_cambio:
            tipo_cambio = solicitud.tipo_cambio[precio.unidad]
        else:
            raise MonedaSinTipoCambio(
                f"la solicitud no tiene tipo de cambio para {precio.unidad} "
                f"(oferta {documento['oferta']})"
            )
        precio_usd = round(precio.valor * tipo_cambio, 2)

    return Oferta(
        oferta=documento["oferta"],
        archivo=documento["archivo"],
        sha256=documento["sha256"],
        potencia=potencia.valor if potencia else None,
        unidad_potencia=potencia.unidad if potencia else None,
        regimen=potencia.regimen if potencia else None,
        precio=precio.valor if precio else None,
        moneda=precio.unidad if precio else None,
        tipo_cambio=tipo_cambio,
        precio_usd=precio_usd,
        plazo_entrega_dias=plazo.valor if plazo else None,
        garantia_meses=garantia.valor if garantia else None,
        faltantes=[c.campo for c in campos if c.estado != "extraido"],
    )


def consolidar_ofertas(
    campos: list[Campo], documentos: pd.DataFrame, solicitud: Solicitud
) -> list[Oferta]:
    """Una oferta por documento, en orden de recepción. R01 marca las copias, no las borra."""
    ofertas: list[Oferta] = []
    for documento in documentos.sort_values(["recibido_en", "archivo"]).to_dict("records"):
        oferta = _oferta(
            documento, [c for c in campos if c.oferta == documento["oferta"]], solicitud
        )
        datos = [getattr(oferta, d) for d in DATOS]
        for anterior in ofertas:
            if anterior.duplicada_de:
                continue
            mismo_hash = anterior.sha256 == oferta.sha256
            mismos_datos = (
                oferta.potencia is not None
                and oferta.precio is not None
                and datos == [getattr(anterior, d) for d in DATOS]
            )
            if mismo_hash or mismos_datos:
                oferta.duplicada_de = anterior.oferta
                break
        ofertas.append(oferta)
    return ofertas


@dataclass
class ResumenOfertas:
    tabla: pd.DataFrame
    ruta: Path


def escribir_ofertas(ofertas: list[Oferta], lake: Path, solicitud: Solicitud) -> ResumenOfertas:
    destino = solicitud.ruta(lake, "silver")
    destino.mkdir(parents=True, exist_ok=True)
    columnas = list(Oferta.model_fields)
    numericas = ["potencia", "precio", "tipo_cambio", "precio_usd"]
    numericas += ["plazo_entrega_dias", "garantia_meses"]
    tabla = pd.DataFrame([o.model_dump() for o in ofertas], columns=columnas)
    tabla = tabla.astype({c: "float64" for c in numericas})
    ruta = destino / "ofertas.parquet"
    tabla.to_parquet(ruta, index=False)
    return ResumenOfertas(tabla=tabla, ruta=ruta)
