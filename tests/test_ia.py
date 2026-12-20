import shutil
from pathlib import Path

import pandas as pd

from comparador.__main__ import main
from comparador.bronze import escribir_bronze
from comparador.extraccion.esquema import CampoIA, CitaIA
from comparador.extraccion.ia import ExtractorSimulado, completar_con_ia
from comparador.extraccion.reglas import extraer_bronze
from comparador.extraccion.verificacion import verificar
from comparador.modelos import Solicitud

SOLICITUD = Solicitud.desde_yaml(Path("data/solicitud.yaml"))


def _bronze_con_inyeccion(tmp_path: Path) -> Path:
    entrada = tmp_path / "entrada"
    shutil.copytree("data/cotizaciones", entrada)
    shutil.copy("tests/fixtures/cotizacion_inyeccion.pdf", entrada)
    return escribir_bronze(entrada, tmp_path / "lake", SOLICITUD).ruta


def _lineas(ruta_bronze: Path, archivo: str) -> list[dict]:
    lineas = pd.read_parquet(ruta_bronze / "lineas.parquet")
    return lineas[lineas["archivo"] == archivo].to_dict("records")


def test_simulado_del_caso(tmp_path):
    ruta = _bronze_con_inyeccion(tmp_path)
    reglas = extraer_bronze(ruta)
    campos, resumen = completar_con_ia(reglas, ruta, ExtractorSimulado(), tmp_path / "cache")
    garantias = {c.oferta: c for c in campos if c.campo == "garantia_meses"}

    assert garantias["B"].estado == "no_indicado"
    assert garantias["C"].estado == "no_verificado"  # cita inventada
    assert garantias["C"].valor == 24  # lo propuesto queda para auditoría
    assert garantias["inyeccion"].estado == "no_verificado"  # cita en línea sospechosa
    assert resumen.consultados == 3
    # Lo que encontraron las reglas no se toca.
    assert [c for c in campos if c.metodo.startswith("regla:")] == [
        c for c in reglas if c.estado != "no_indicado"
    ]

    a = _lineas(ruta, "cotizacion_A.txt")
    b = _lineas(ruta, "cotizacion_B.pdf")
    valida = CampoIA(
        campo="garantia_meses",
        valor=12,
        estado="extraido",
        cita=CitaIA(linea=16, texto="12 meses"),
    )
    otro_valor = valida.model_copy(update={"valor": 24})
    convertida = CampoIA(
        campo="potencia",
        valor=1500,
        unidad="kW",
        regimen="COP",
        estado="extraido",
        cita=CitaIA(pagina=1, linea=6, texto="1.500 kVA"),
    )
    assert verificar(valida, "A", "cotizacion_A.txt", a, "ia:x").estado == "extraido"
    assert verificar(otro_valor, "A", "cotizacion_A.txt", a, "ia:x").estado == "no_verificado"
    assert verificar(convertida, "B", "cotizacion_B.pdf", b, "ia:x").estado == "no_verificado"


class ExtractorContador(ExtractorSimulado):
    def __init__(self):
        super().__init__()
        self.llamadas = 0

    def extraer(self, archivo, lineas, campos):
        self.llamadas += 1
        return super().extraer(archivo, lineas, campos)


def test_segunda_ejecucion_usa_la_cache(tmp_path):
    ruta = escribir_bronze(Path("data/cotizaciones"), tmp_path / "lake", SOLICITUD).ruta
    for esperadas in (2, 0):
        extractor = ExtractorContador()
        completar_con_ia(extraer_bronze(ruta), ruta, extractor, tmp_path / "cache")
        assert extractor.llamadas == esperadas


def test_modo_ia_sin_clave(tmp_path, monkeypatch, capsys):
    raiz = Path.cwd()
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)  # sin .env
    argumentos = ["--modo", "ia", "--lake", str(tmp_path / "lake")]
    argumentos += ["--entrada", str(raiz / "data/cotizaciones")]
    argumentos += ["--solicitud", str(raiz / "data/solicitud.yaml")]

    assert main(argumentos) == 1
    error = capsys.readouterr().err
    assert "falta ANTHROPIC_API_KEY" in error
    assert "Traceback" not in error
