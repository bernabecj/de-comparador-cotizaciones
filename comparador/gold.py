"""Capa gold: veredicto por oferta, recomendación, consultas y log de decisiones (R05–R10).

Lee solo silver. No convierte potencias: si la unidad o el régimen no coinciden con el
requisito, la oferta no es evaluable, que no es lo mismo que no cumplir.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from comparador.modelos import Decision, Solicitud

NOMBRES = {
    "potencia": "potencia",
    "precio": "precio",
    "plazo_entrega_dias": "plazo de entrega",
    "garantia_meses": "garantía",
}
MASCULINOS = {"precio", "plazo_entrega_dias"}  # para la concordancia en el log
COLUMNAS = [
    "oferta",
    "estado",
    "potencia",
    "unidad_potencia",
    "regimen",
    "precio_usd",
    "plazo_entrega_dias",
    "garantia_meses",
    "faltantes",
    "observaciones",
    "consultas",
    "recomendada",
    "motivo",
]
LISTAS = ["faltantes", "observaciones", "consultas"]


def num(valor: float) -> str:
    """Formato local: 187000 → 187.000; 1.1 → 1,10."""
    if float(valor).is_integer():
        return f"{int(valor):,}".replace(",", ".")
    return f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _nombres(campos) -> str:
    return ", ".join(NOMBRES[c] for c in campos)


def _log_silver(ofertas: pd.DataFrame, campos: pd.DataFrame) -> list[Decision]:
    """R01–R04 reconstruidas desde las tablas de silver."""
    decisiones = []
    excluidas = set(ofertas.loc[ofertas["duplicada_de"].notna(), "oferta"])
    for o in ofertas[ofertas["duplicada_de"].notna()].itertuples():
        motivo = f"{o.oferta} excluida por duplicado de {o.duplicada_de}"
        decisiones.append(
            Decision(regla="R01", oferta=o.oferta, resultado="excluida", motivo=motivo)
        )
    for c in campos[~campos["oferta"].isin(excluidas)].itertuples():
        nombre = NOMBRES[c.campo]
        a = "o" if c.campo in MASCULINOS else "a"
        if c.estado == "no_indicado":
            motivo, regla = f"{c.oferta}: {nombre} no indicad{a}", "R02"
        elif c.estado == "ambiguo":
            motivo, regla = (
                f"{c.oferta}: {nombre} ambigu{a}, el documento da valores distintos",
                "R02",
            )
        elif c.estado == "no_verificado":
            motivo, regla = f"{c.oferta}: {nombre} de la IA descartad{a}, cita no verificada", "R03"
        else:
            continue
        decisiones.append(Decision(regla=regla, oferta=c.oferta, resultado=c.estado, motivo=motivo))
    for o in ofertas[ofertas["duplicada_de"].isna()].itertuples():
        if pd.notna(o.tipo_cambio) and o.tipo_cambio != 1:
            motivo = (
                f"{o.oferta}: {o.moneda} {num(o.precio)} × {num(o.tipo_cambio)} "
                f"= USD {num(o.precio_usd)}"
            )
            decisiones.append(
                Decision(regla="R04", oferta=o.oferta, resultado="convertido", motivo=motivo)
            )
    return decisiones


def evaluar(
    ofertas: pd.DataFrame, campos: pd.DataFrame, solicitud: Solicitud
) -> tuple[pd.DataFrame, list[Decision]]:
    requisito = solicitud.requisito
    pedido = f"{requisito.unidad} {requisito.regimen}"
    decisiones = _log_silver(ofertas, campos)

    def decidir(regla: str, oferta: str | None, resultado: str, motivo: str) -> None:
        decisiones.append(Decision(regla=regla, oferta=oferta, resultado=resultado, motivo=motivo))

    vigentes = ofertas[ofertas["duplicada_de"].isna()]
    plazos = vigentes["plazo_entrega_dias"].dropna()
    plazo_max = plazos.max() if len(plazos) > 1 else None

    filas = []
    for o in ofertas.itertuples():
        faltantes = list(o.faltantes)
        observaciones, consultas, partes = [], [], []

        if pd.notna(o.duplicada_de):
            estado = "excluida"
            partes.append(f"Duplicado de {o.duplicada_de}")
        elif pd.isna(o.potencia) or (o.unidad_potencia, o.regimen) != (
            requisito.unidad,
            requisito.regimen,
        ):
            # R05: sin conversiones; kVA no es kW y PRP no es COP.
            estado = "no_evaluable"
            if pd.isna(o.potencia):
                detalle = "potencia no indicada"
            else:
                detalle = f"{o.unidad_potencia} {o.regimen or 'sin régimen'} frente a {pedido}"
            decidir("R05", o.oferta, estado, f"{o.oferta} no comparable: {detalle}")
            partes.append(f"No comparable: {detalle}")
        elif o.potencia >= requisito.potencia_min:
            decidir("R06", o.oferta, "cumple", f"{o.oferta} cumple: {num(o.potencia)} {pedido}")
            partes.append(f"Cumple: {num(o.potencia)} {pedido}")
            estado = "cumple_incompleta" if faltantes else "cumple"
            if faltantes:  # R07
                motivo = f"{o.oferta} incompleta: falta {_nombres(faltantes)}"
                decidir("R07", o.oferta, estado, motivo)
        else:
            estado = "no_cumple"
            detalle = f"{num(o.potencia)} {pedido}, mínimo {num(requisito.potencia_min)}"
            decidir("R06", o.oferta, estado, f"{o.oferta} no cumple: {detalle}")
            partes.append(f"No cumple: {detalle}")

        if estado != "excluida":
            if pd.notna(o.precio_usd):
                partes.append(f"USD {num(o.precio_usd)}")
            if faltantes:
                partes.append(f"falta {_nombres(faltantes)}")
            if plazo_max is not None and o.plazo_entrega_dias == plazo_max:  # R08
                observaciones.append(f"{num(o.plazo_entrega_dias)} días, la más lenta")
                decidir("R08", o.oferta, "observacion", f"{o.oferta}: {observaciones[-1]}")

        if estado in ("no_evaluable", "cumple_incompleta"):  # R10
            if estado == "no_evaluable":
                consultas.append(f"potencia en {pedido}")
            consultas += [NOMBRES[f] for f in faltantes if f != "potencia"]

        filas.append(
            {
                "oferta": o.oferta,
                "estado": estado,
                "potencia": o.potencia,
                "unidad_potencia": o.unidad_potencia,
                "regimen": o.regimen,
                "precio_usd": o.precio_usd,
                "plazo_entrega_dias": o.plazo_entrega_dias,
                "garantia_meses": o.garantia_meses,
                "faltantes": faltantes,
                "observaciones": observaciones,
                "consultas": consultas,
                "recomendada": False,
                "motivo": "; ".join(partes),
            }
        )

    # R09: la más barata entre las que cumplen y están completas.
    completas = [f for f in filas if f["estado"] == "cumple" and pd.notna(f["precio_usd"])]
    if completas:
        mejor = min(completas, key=lambda f: f["precio_usd"])
        mejor["recomendada"] = True
        motivo = (
            f"Recomendada {mejor['oferta']}: USD {num(mejor['precio_usd'])}, "
            "la más barata entre las que cumplen y están completas"
        )
        decidir("R09", mejor["oferta"], "recomendada", motivo)
    else:
        decidir("R09", None, "sin_recomendacion", "Ninguna oferta cumple y está completa")

    for f in filas:
        if f["consultas"]:
            motivo = f"Consulta a {f['oferta']}: {', '.join(f['consultas'])}"
            decidir("R10", f["oferta"], "consulta", motivo)

    decisiones.sort(
        key=lambda d: int(d.regla[1:])
    )  # estable: respeta el orden dentro de cada regla
    return pd.DataFrame(filas, columns=COLUMNAS), decisiones


@dataclass
class ResumenGold:
    comparacion: pd.DataFrame
    decisiones: list[Decision]
    ruta: Path


def escribir_gold(lake: Path, solicitud: Solicitud) -> ResumenGold:
    silver = lake / "silver" / f"solicitud={solicitud.solicitud}"
    ofertas = pd.read_parquet(silver / "ofertas.parquet")
    campos = pd.read_parquet(silver / "campos.parquet")
    comparacion, decisiones = evaluar(ofertas, campos, solicitud)

    destino = lake / "gold" / f"solicitud={solicitud.solicitud}"
    destino.mkdir(parents=True, exist_ok=True)
    comparacion.to_parquet(destino / "comparacion.parquet", index=False)
    csv = comparacion.copy()
    for columna in LISTAS:
        csv[columna] = csv[columna].map("; ".join)
    csv.to_csv(destino / "comparacion.csv", index=False, encoding="utf-8")
    with open(destino / "decisiones.jsonl", "w", encoding="utf-8") as archivo:
        for decision in decisiones:
            archivo.write(json.dumps(decision.model_dump(), ensure_ascii=False) + "\n")
    return ResumenGold(comparacion=comparacion, decisiones=decisiones, ruta=destino)
