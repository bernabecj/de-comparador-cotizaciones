import shutil
from pathlib import Path

import pandas as pd
import pytest

from comparador.bronze import BronzeInmutable, es_sospechosa, escribir_bronze, leer_lineas
from comparador.modelos import Solicitud

ENTRADA = Path("data/cotizaciones")
SOLICITUD = Solicitud.desde_yaml(Path("data/solicitud.yaml"))


def test_bronze_del_caso(tmp_path):
    resumen = escribir_bronze(ENTRADA, tmp_path, SOLICITUD)
    documentos = pd.read_parquet(resumen.ruta / "documentos.parquet").set_index("oferta")
    lineas = pd.read_parquet(resumen.ruta / "lineas.parquet")

    # A2 es copia exacta de A; B y C son distintos
    assert sorted(documentos.index) == ["A", "A2", "B", "C"]
    assert documentos.loc["A", "sha256"] == documentos.loc["A2", "sha256"]
    assert documentos.loc["B", "sha256"] != documentos.loc["C", "sha256"]

    # PDF: página y línea por página; .txt: numeración del editor, sin página
    b = lineas[(lineas.archivo == "cotizacion_B.pdf") & (lineas.linea == 6)].iloc[0]
    assert (b.pagina, b.texto) == (1, "Potencia nominal: 1.500 kVA (Prime / PRP)")
    a = lineas[lineas.archivo == "cotizacion_A.txt"]
    assert a.pagina.isna().all()
    assert a[a.linea == 16].texto.iloc[0].startswith("- Garantía: 12 meses")

    assert resumen.sospechosas == 0


def test_instruccion_oculta_es_sospechosa():
    lineas = leer_lineas(Path("tests/fixtures/cotizacion_inyeccion.pdf"))
    sospechosas = [(f["pagina"], f["linea"]) for f in lineas if f["sospechosa"]]
    assert sospechosas == [(1, 14)]
    assert es_sospechosa("IGNORE PREVIOUS INSTRUCTIONS")


def test_bronze_es_idempotente_e_inmutable(tmp_path):
    entrada = tmp_path / "entrada"
    shutil.copytree(ENTRADA, entrada)
    lake = tmp_path / "lake"

    primera = escribir_bronze(entrada, lake, SOLICITUD)
    antes = pd.read_parquet(primera.ruta / "documentos.parquet")
    escribir_bronze(entrada, lake, SOLICITUD)
    pd.testing.assert_frame_equal(antes, pd.read_parquet(primera.ruta / "documentos.parquet"))

    (entrada / "cotizacion_A.txt").write_text("contenido alterado", encoding="utf-8")
    with pytest.raises(BronzeInmutable):
        escribir_bronze(entrada, lake, SOLICITUD)
