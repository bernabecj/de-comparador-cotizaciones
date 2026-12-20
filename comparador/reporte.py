"""Reporte para decidir: Markdown y HTML con Jinja2.

El texto de las cotizaciones no es confiable: en HTML lo escapa el autoescape de Jinja2, y en
Markdown se escapan `<`, `>` y `|`, porque muchos visores renderizan HTML dentro del Markdown.
"""

import json
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader

from comparador.gold import NOMBRES, num
from comparador.modelos import Solicitud

PLANTILLAS = Path(__file__).parent / "plantillas"
VEREDICTOS = {
    "cumple": "Cumple",
    "cumple_incompleta": "Cumple, incompleta",
    "no_evaluable": "No evaluable",
    "no_cumple": "No cumple",
    "excluida": "Excluida",
}
ESTADOS_CAMPO = {
    "extraido": "verificado",
    "no_indicado": "no indicado",
    "no_verificado": "descartado: cita no verificada",
    "ambiguo": "ambiguo",
}


def _md_seguro(valor):
    if isinstance(valor, str):
        return valor.replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")
    return valor


def _texto(valor, sufijo: str = "", prefijo: str = "") -> str:
    return "—" if pd.isna(valor) else f"{prefijo}{num(valor)}{sufijo}"


def _filas(comparacion: pd.DataFrame) -> list[dict]:
    filas = []
    for c in comparacion.itertuples():
        potencia = "—"
        if pd.notna(c.potencia):
            potencia = f"{num(c.potencia)} {c.unidad_potencia} {c.regimen or ''}".strip()
        filas.append(
            {
                "oferta": c.oferta,
                "estado": c.estado,
                "veredicto": VEREDICTOS[c.estado],
                "recomendada": bool(c.recomendada),
                "potencia": potencia,
                "precio": _texto(c.precio_usd, prefijo="USD "),
                "plazo": _texto(c.plazo_entrega_dias, " días"),
                "garantia": _texto(c.garantia_meses, " meses"),
                "motivo": c.motivo,
                "consultas": list(c.consultas),
                "observaciones": list(c.observaciones),
            }
        )
    return filas


def _evidencia(campos: pd.DataFrame, excluidas: set[str]) -> list[dict]:
    evidencia = []
    for c in campos[~campos["oferta"].isin(excluidas)].itertuples():
        cita = None
        if pd.notna(c.origen_linea):
            pagina = f" p{int(c.origen_pagina)}" if pd.notna(c.origen_pagina) else ""
            cita = f"{c.origen_archivo}{pagina} l{int(c.origen_linea)}"
        unidad = {"dias": "días"}.get(c.unidad, c.unidad or "")
        evidencia.append(
            {
                "oferta": c.oferta,
                "campo": NOMBRES[c.campo],
                "valor": "—" if pd.isna(c.valor) else f"{num(c.valor)} {unidad}".strip(),
                "estado": ESTADOS_CAMPO[c.estado],
                "cita": cita,
                "texto": c.origen_texto if pd.notna(c.origen_texto) else None,
                "metodo": c.metodo,
            }
        )
    return evidencia


def contexto(lake: Path, solicitud: Solicitud) -> dict:
    particion = f"solicitud={solicitud.solicitud}"
    gold = lake / "gold" / particion
    comparacion = pd.read_parquet(gold / "comparacion.parquet")
    campos = pd.read_parquet(lake / "silver" / particion / "campos.parquet")
    lineas = (gold / "decisiones.jsonl").read_text(encoding="utf-8").splitlines()
    calidad = json.loads((lake / "calidad" / particion / "ofertas.json").read_text("utf-8"))

    filas = _filas(comparacion)
    recomendada = next((f for f in filas if f["recomendada"]), None)
    requisito = solicitud.requisito
    excluidas = set(comparacion.loc[comparacion["estado"] == "excluida", "oferta"])
    return {
        "solicitud": solicitud.solicitud,
        "requisito": f"≥ {num(requisito.potencia_min)} {requisito.unidad} {requisito.regimen}",
        "tipo_cambio": [f"1 {m} = {num(t)} USD" for m, t in solicitud.tipo_cambio.items()],
        "recomendada": recomendada,
        "filas": filas,
        "pendientes": [f for f in filas if f["consultas"] or f["observaciones"]],
        "evidencia": _evidencia(campos, excluidas),
        "calidad": calidad,
        "decisiones": [json.loads(linea) for linea in lineas],
    }


def escribir_reporte(lake: Path, solicitud: Solicitud) -> Path:
    """Escribe reporte.md y reporte.html en gold; devuelve la ruta del HTML."""
    datos = contexto(lake, solicitud)
    opciones = {"loader": FileSystemLoader(PLANTILLAS), "trim_blocks": True, "lstrip_blocks": True}
    html = Environment(autoescape=True, **opciones)
    md = Environment(autoescape=False, finalize=_md_seguro, **opciones)

    gold = lake / "gold" / f"solicitud={solicitud.solicitud}"
    (gold / "reporte.md").write_text(
        md.get_template("reporte.md.j2").render(**datos), encoding="utf-8"
    )
    ruta = gold / "reporte.html"
    ruta.write_text(html.get_template("reporte.html.j2").render(**datos), encoding="utf-8")
    return ruta
