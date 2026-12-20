from pathlib import Path

import pytest
from pydantic import ValidationError

from comparador.modelos import Campo, Origen, Solicitud

ORIGEN = Origen(archivo="x.txt", linea=1, texto="x")


def test_campo_rechaza_datos_incoherentes():
    with pytest.raises(ValidationError):  # estado fuera del dominio
        Campo(oferta="A", campo="precio", estado="inventado", metodo="regla")
    with pytest.raises(ValidationError):  # campo fuera del dominio
        Campo(oferta="A", campo="color", estado="no_indicado", metodo="regla")
    with pytest.raises(ValidationError, match="no_indicado"):
        Campo(oferta="B", campo="garantia_meses", valor=24, estado="no_indicado", metodo="ia")
    with pytest.raises(ValidationError, match="extraido"):
        Campo(oferta="A", campo="precio", valor=185000, estado="extraido", metodo="regla")
    with pytest.raises(ValidationError, match="ambiguo"):
        Campo(oferta="A", campo="precio", estado="ambiguo", metodo="regla")
    with pytest.raises(ValidationError, match="candidatos"):
        Campo(
            oferta="A",
            campo="precio",
            valor=1,
            estado="extraido",
            metodo="regla",
            origen=ORIGEN,
            candidatos=[ORIGEN, ORIGEN],
        )
    with pytest.raises(ValidationError):  # línea 0
        Origen(archivo="x.txt", linea=0, texto="x")


def test_solicitud_del_caso():
    solicitud = Solicitud.desde_yaml(Path("data/solicitud.yaml"))
    assert solicitud.solicitud == "caso-generador"
    assert solicitud.requisito.potencia_min == 1200
    assert (solicitud.requisito.unidad, solicitud.requisito.regimen) == ("kW", "COP")
    assert solicitud.tipo_cambio == {"EUR": 1.10}
