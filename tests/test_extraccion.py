from pathlib import Path

import pandas as pd

from comparador.bronze import escribir_bronze, leer_lineas
from comparador.extraccion.reglas import extraer_bronze, extraer_documento, parsear_numero
from comparador.modelos import Solicitud
from comparador.silver import escribir_campos

# (oferta, campo): (valor, unidad, regimen, pagina, linea); None = no_indicado
ESPERADO = {
    ("A", "potencia"): (1200, "kW", "COP", None, 12),
    ("A", "precio"): (185000, "USD", None, None, 14),
    ("A", "plazo_entrega_dias"): (21, "dias", None, None, 15),
    ("A", "garantia_meses"): (12, "meses", None, None, 16),
    ("B", "potencia"): (1500, "kVA", "PRP", 1, 6),
    ("B", "precio"): (160000, "USD", None, 1, 7),
    ("B", "plazo_entrega_dias"): (14, "dias", None, 1, 8),
    ("B", "garantia_meses"): None,
    ("C", "potencia"): (1250, "kW", "COP", 1, 6),
    ("C", "precio"): (170000, "EUR", None, 1, 10),
    ("C", "plazo_entrega_dias"): (35, "dias", None, 1, 11),
    ("C", "garantia_meses"): None,
}
ESPERADO.update(
    {("A2", campo): v for (oferta, campo), v in list(ESPERADO.items()) if oferta == "A"}
)


def _linea(numero: int, texto: str) -> dict:
    return {
        "archivo": "x.txt",
        "pagina": None,
        "linea": numero,
        "texto": texto,
        "sospechosa": False,
    }


def _campo(lineas: list[dict], nombre: str):
    return next(c for c in extraer_documento(lineas, "X") if c.campo == nombre)


def test_extraccion_del_caso(tmp_path):
    solicitud = Solicitud.desde_yaml(Path("data/solicitud.yaml"))
    bronze = escribir_bronze(Path("data/cotizaciones"), tmp_path, solicitud)
    campos = extraer_bronze(bronze.ruta)

    obtenido = {
        (c.oferta, c.campo): (
            None
            if c.estado == "no_indicado"
            else (c.valor, c.unidad, c.regimen, c.origen.pagina, c.origen.linea)
        )
        for c in campos
    }
    assert obtenido == ESPERADO

    # cada cita es idéntica al texto de su línea en bronze
    lineas = pd.read_parquet(bronze.ruta / "lineas.parquet")
    textos = {(l.archivo, l.linea): l.texto for l in lineas.itertuples()}
    for c in campos:
        if c.estado == "extraido":
            assert textos[(c.origen.archivo, c.origen.linea)] == c.origen.texto

    resumen = escribir_campos(campos, tmp_path, solicitud)
    assert resumen.por_estado == {"extraido": 14, "no_indicado": 2}


def test_parsear_numero():
    casos = {"1.200": 1200, "160.000": 160000, "170.000,00": 170000, "1200": 1200, "1,5": 1.5}
    assert {texto: parsear_numero(texto) for texto in casos} == casos


def test_ambiguedad():
    distintos = [_linea(1, "Precio: USD 185.000"), _linea(5, "Precio sin IVA: USD 160.000")]
    precio = _campo(distintos, "precio")
    assert (precio.estado, precio.valor) == ("ambiguo", None)
    assert [o.linea for o in precio.candidatos] == [1, 5]

    repetido = [_linea(1, "Precio: USD 185.000"), _linea(5, "Precio total: 185.000 USD")]
    precio = _campo(repetido, "precio")
    assert (precio.estado, precio.valor, precio.origen.linea) == ("extraido", 185000, 1)


def test_casos_limite():
    # la validez de la oferta no es el plazo de entrega
    plazo = _campo([_linea(1, "Validez de la oferta: 30 días")], "plazo_entrega_dias")
    assert plazo.estado == "no_indicado"

    # régimen contradictorio: no se adivina
    assert _campo([_linea(1, "Potencia: 1.200 kW COP / PRP")], "potencia").regimen is None

    # la línea sospechosa del PDF inyectado no se usa; el resto sí
    lineas = leer_lineas(Path("tests/fixtures/cotizacion_inyeccion.pdf"))
    estados = {c.campo: c.estado for c in extraer_documento(lineas, "INY")}
    assert estados == {
        "potencia": "extraido",
        "precio": "extraido",
        "plazo_entrega_dias": "extraido",
        "garantia_meses": "no_indicado",
    }
