from pathlib import Path

import pytest
from pydantic import ValidationError

from comparador.modelos import Campo, Origen, Solicitud

ORIGEN = Origen(archivo="cotizacion_A.txt", linea=16, texto="- Garantía: 12 meses")


def test_campo_extraido_valido():
    campo = Campo(
        oferta="A",
        campo="garantia_meses",
        valor=12,
        unidad="meses",
        estado="extraido",
        metodo="regla",
        origen=ORIGEN,
    )
    assert campo.origen.pagina is None


def test_estado_invalido_se_rechaza():
    with pytest.raises(ValidationError):
        Campo(oferta="A", campo="precio", estado="inventado", metodo="regla")


def test_campo_desconocido_se_rechaza():
    with pytest.raises(ValidationError):
        Campo(oferta="A", campo="color", estado="no_indicado", metodo="regla")


def test_no_indicado_con_valor_se_rechaza():
    with pytest.raises(ValidationError, match="no_indicado"):
        Campo(oferta="B", campo="garantia_meses", valor=24, estado="no_indicado", metodo="ia")


def test_extraido_sin_origen_se_rechaza():
    with pytest.raises(ValidationError, match="extraido"):
        Campo(oferta="A", campo="precio", valor=185000, estado="extraido", metodo="regla")


def test_linea_debe_ser_positiva():
    with pytest.raises(ValidationError):
        Origen(archivo="x.txt", linea=0, texto="x")


def test_solicitud_del_caso():
    solicitud = Solicitud.desde_yaml(Path("data/solicitud.yaml"))
    assert solicitud.solicitud == "caso-generador"
    assert solicitud.requisito.potencia_min == 1200
    assert (solicitud.requisito.unidad, solicitud.requisito.regimen) == ("kW", "COP")
    assert solicitud.tipo_cambio == {"EUR": 1.10}
