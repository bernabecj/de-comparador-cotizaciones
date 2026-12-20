"""Puerta silver → gold: la suite `ofertas` valida que los datos estén bien formados.

No juzga si una oferta conviene: que B no sea comparable es un resultado de gold.
Los nulos no fallan, porque un faltante también es un resultado de gold.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import great_expectations as gx
import pandas as pd
from great_expectations.data_context.types.base import (
    DataContextConfig,
    InMemoryStoreBackendDefaults,
    ProgressBarsConfig,
)

from comparador.modelos import Solicitud

E = gx.expectations
COMBINACION = [
    "potencia",
    "unidad_potencia",
    "regimen",
    "precio_usd",
    "plazo_entrega_dias",
    "garantia_meses",
]


def suite_ofertas() -> gx.ExpectationSuite:
    suite = gx.ExpectationSuite(name="ofertas")
    for columna in ("oferta", "sha256"):
        suite.add_expectation(E.ExpectColumnValuesToNotBeNull(column=columna))
        suite.add_expectation(E.ExpectColumnValuesToBeUnique(column=columna))
    suite.add_expectation(E.ExpectCompoundColumnsToBeUnique(column_list=COMBINACION))
    dominios = {
        "unidad_potencia": ["kW", "kVA"],
        "regimen": ["COP", "PRP"],
        "moneda": ["USD", "EUR"],
    }
    for columna, valores in dominios.items():
        suite.add_expectation(E.ExpectColumnValuesToBeInSet(column=columna, value_set=valores))
    rangos = {
        "potencia": (10, 20_000),
        "precio": (0, None),
        "precio_usd": (0, None),
        "plazo_entrega_dias": (0, 365),
        "garantia_meses": (0, 120),
    }
    for columna, (minimo, maximo) in rangos.items():
        suite.add_expectation(
            E.ExpectColumnValuesToBeBetween(
                column=columna,
                min_value=minimo,
                max_value=maximo,
                strict_min=columna.startswith("precio"),
            )
        )
    return suite


@dataclass
class ResultadoPuerta:
    exito: bool
    evaluadas: int
    fallidas: list[str]
    ruta: Path


def _contexto():
    # Efímero: sin carpeta gx/, sin barras de progreso y sin analítica (nada sale del equipo).
    config = DataContextConfig(
        analytics_enabled=False,
        progress_bars=ProgressBarsConfig(globally=False),
        store_backend_defaults=InMemoryStoreBackendDefaults(),
    )
    return gx.get_context(project_config=config, mode="ephemeral")


def validar_ofertas(tabla: pd.DataFrame, lake: Path, solicitud: Solicitud) -> ResultadoPuerta:
    """Valida las ofertas vigentes (sin duplicada_de) y guarda el resultado en calidad/."""
    vigentes = tabla[tabla["duplicada_de"].isna()].drop(columns=["faltantes"])
    lote = (
        _contexto()
        .data_sources.add_pandas("silver")
        .add_dataframe_asset("ofertas")
        .add_batch_definition_whole_dataframe("todas")
        .get_batch(batch_parameters={"dataframe": vigentes})
    )
    resultado = lote.validate(suite_ofertas())

    fallidas = []
    for r in resultado.results:
        if not r.success:
            kwargs = r.expectation_config.kwargs
            columnas = kwargs.get("column") or ", ".join(kwargs.get("column_list", []))
            fallidas.append(f"{r.expectation_config.type} ({columnas})")

    if not resultado.success:
        # La puerta bloquea gold: tampoco queda el gold de una corrida anterior del mismo día.
        solicitud.ruta(lake, "gold", nueva=True)

    destino = solicitud.ruta(lake, "calidad", nueva=True)
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / "ofertas.json"
    informe = {
        "suite": "ofertas",
        "exito": resultado.success,
        "ofertas_validadas": len(vigentes),
        "estadisticas": resultado.statistics,
        "fallidas": fallidas,
    }
    ruta.write_text(json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    return ResultadoPuerta(
        exito=resultado.success,
        evaluadas=resultado.statistics["evaluated_expectations"],
        fallidas=fallidas,
        ruta=ruta,
    )
