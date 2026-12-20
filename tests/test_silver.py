from pathlib import Path

import pandas as pd

from comparador.bronze import escribir_bronze
from comparador.extraccion.reglas import extraer_bronze
from comparador.modelos import Solicitud
from comparador.silver import consolidar_ofertas, escribir_ofertas

SOLICITUD = Solicitud.desde_yaml(Path("data/solicitud.yaml"))


def tabla_del_caso(lake: Path) -> pd.DataFrame:
    ruta = escribir_bronze(Path("data/cotizaciones"), lake, SOLICITUD).ruta
    documentos = pd.read_parquet(ruta / "documentos.parquet")
    ofertas = consolidar_ofertas(extraer_bronze(ruta), documentos, SOLICITUD)
    return escribir_ofertas(ofertas, lake, SOLICITUD).tabla


def test_consolidacion_del_caso(tmp_path):
    tabla = tabla_del_caso(tmp_path).set_index("oferta")

    assert list(tabla.index) == ["A", "A2", "B", "C"]
    # R01: A2 es copia de A; se marca, no se borra.
    assert tabla.loc["A2", "duplicada_de"] == "A"
    assert tabla["duplicada_de"].notna().sum() == 1
    # R04: EUR 170.000 × 1,10 = USD 187.000.
    assert tabla.loc["C", ["moneda", "tipo_cambio", "precio_usd"]].tolist() == ["EUR", 1.1, 187000]
    assert tabla.loc["A", "precio_usd"] == 185000
    # Lo que no se extrajo queda nulo y listado.
    assert list(tabla.loc["B", "faltantes"]) == ["garantia_meses"]
    assert list(tabla.loc["C", "faltantes"]) == ["garantia_meses"]
    assert pd.isna(tabla.loc["B", "garantia_meses"])
    assert (tmp_path / "silver" / "solicitud=caso-generador" / "ofertas.parquet").exists()
