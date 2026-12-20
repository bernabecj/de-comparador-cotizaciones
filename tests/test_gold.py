import shutil

import pandas as pd
import pytest

from comparador.__main__ import main

GOLD = "gold/solicitud=caso-generador"


def _leer(lake):
    comparacion = pd.read_parquet(lake / GOLD / "comparacion.parquet").set_index("oferta")
    decisiones = (lake / GOLD / "decisiones.jsonl").read_text(encoding="utf-8")
    return comparacion, decisiones


@pytest.fixture(scope="module")
def lake(tmp_path_factory):
    """El caso completo se corre una vez por módulo (GX tarda unos segundos)."""
    lake = tmp_path_factory.mktemp("lake")
    assert main(["--lake", str(lake)]) == 0
    return lake


def test_extremo_a_extremo(lake):
    comparacion, _ = _leer(lake)

    assert comparacion["estado"].to_dict() == {
        "A": "cumple",
        "A2": "excluida",
        "B": "no_evaluable",
        "C": "cumple_incompleta",
    }
    assert comparacion.index[comparacion["recomendada"]].tolist() == ["A"]
    assert list(comparacion.loc["B", "consultas"]) == ["potencia en kW COP", "garantía"]
    assert list(comparacion.loc["C", "consultas"]) == ["garantía"]
    assert list(comparacion.loc["A", "consultas"]) == []
    assert comparacion.loc["C", "precio_usd"] == 187000
    assert (lake / GOLD / "comparacion.csv").exists()


def test_log_de_decisiones(lake):
    _, decisiones = _leer(lake)

    for motivo in (
        "B no comparable: kVA PRP frente a kW COP",
        "A2 excluida por duplicado de A",
        "C: EUR 170.000 × 1,10 = USD 187.000",
        "B: garantía no indicada",
        "Recomendada A: USD 185.000",
    ):
        assert motivo in decisiones


def test_entrega_de_c_es_observacion(lake):
    comparacion, decisiones = _leer(lake)

    assert list(comparacion.loc["C", "observaciones"]) == ["35 días, la más lenta"]
    assert comparacion.loc["C", "estado"] == "cumple_incompleta"  # la entrega no la descalifica
    assert '"regla": "R08", "oferta": "C", "resultado": "observacion"' in decisiones


def test_regenerar_desde_bronze_da_lo_mismo(lake, tmp_path):
    copia = tmp_path / "lake"
    shutil.copytree(lake, copia)
    antes = _leer(copia)
    shutil.rmtree(copia / "silver")
    shutil.rmtree(copia / "gold")

    assert main(["--lake", str(copia)]) == 0
    despues = _leer(copia)
    pd.testing.assert_frame_equal(antes[0], despues[0])
    assert antes[1] == despues[1]
