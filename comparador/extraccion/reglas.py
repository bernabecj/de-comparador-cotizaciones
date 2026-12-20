"""Extracción por reglas: expresiones regulares sobre las líneas de bronze.

La búsqueda se hace sobre el texto en minúsculas y sin tildes; la cita guarda el texto original.
Las líneas sospechosas nunca se usan.
"""

import re
from collections.abc import Callable, Iterable
from pathlib import Path

import pandas as pd

from comparador.bronze import sin_tildes
from comparador.modelos import Campo, NombreCampo, Origen

NUMERO = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"

_POTENCIA = re.compile(NUMERO + r"\s*(kva|kw)\b")
_PRECIO = re.compile(r"(usd|eur|€)\s*" + NUMERO + r"|" + NUMERO + r"\s*(usd|eur|€)")
_PLAZO = re.compile(NUMERO + r"\s*dias\b")
_GARANTIA = re.compile(NUMERO + r"\s*meses\b")

UNIDADES = {"kw": "kW", "kva": "kVA"}
MONEDAS = {"usd": "USD", "eur": "EUR", "€": "EUR"}

# (valor, unidad, regimen) encontrado en una línea, o None.
Hallazgo = tuple[float, str, str | None]


def parsear_numero(texto: str) -> float:
    """1.200 → 1200; 160.000 → 160000; 170.000,00 → 170000; 1,5 → 1.5"""
    if "." in texto and "," in texto:
        decimal = "." if texto.rfind(".") > texto.rfind(",") else ","
        miles = "," if decimal == "." else "."
        return float(texto.replace(miles, "").replace(decimal, "."))
    for separador in ".,":
        if separador in texto:
            partes = texto.split(separador)
            if all(len(parte) == 3 for parte in partes[1:]):
                return float("".join(partes))
            return float(texto.replace(separador, "."))
    return float(texto)


def _regimen(linea: str) -> str | None:
    cop = re.search(r"\bcop\b", linea) is not None
    prp = re.search(r"\b(prp|prime)\b", linea) is not None
    if cop == prp:  # ninguno, o los dos a la vez
        return None
    return "COP" if cop else "PRP"


def _potencia(linea: str) -> Hallazgo | None:
    if "potencia" not in linea or not (m := _POTENCIA.search(linea)):
        return None
    return parsear_numero(m.group(1)), UNIDADES[m.group(2)], _regimen(linea)


def _precio(linea: str) -> Hallazgo | None:
    if not re.search(r"\b(precio|importe)\b", linea) or not (m := _PRECIO.search(linea)):
        return None
    moneda, numero = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    return parsear_numero(numero), MONEDAS[moneda], None


def _plazo(linea: str) -> Hallazgo | None:
    if "entrega" not in linea or not (m := _PLAZO.search(linea)):
        return None
    return parsear_numero(m.group(1)), "dias", None


def _garantia(linea: str) -> Hallazgo | None:
    if "garantia" not in linea or not (m := _GARANTIA.search(linea)):
        return None
    return parsear_numero(m.group(1)), "meses", None


REGLAS: dict[NombreCampo, Callable[[str], Hallazgo | None]] = {
    "potencia": _potencia,
    "precio": _precio,
    "plazo_entrega_dias": _plazo,
    "garantia_meses": _garantia,
}


def _origen(linea: dict) -> Origen:
    pagina = linea.get("pagina")
    return Origen(
        archivo=linea["archivo"],
        pagina=None if pagina is None or pd.isna(pagina) else int(pagina),
        linea=int(linea["linea"]),
        texto=linea["texto"],
    )


def extraer_documento(lineas: Iterable[dict], oferta: str) -> list[Campo]:
    """Un Campo por cada uno de los 4 campos: extraido, no_indicado o ambiguo."""
    utiles = [l for l in lineas if not l["sospechosa"]]
    campos = []
    for nombre, regla in REGLAS.items():
        hallazgos = [
            (hallazgo, _origen(l)) for l in utiles if (hallazgo := regla(sin_tildes(l["texto"])))
        ]
        metodo = f"regla:{nombre}_v1"
        distintos = {hallazgo for hallazgo, _ in hallazgos}

        if not hallazgos:
            campos.append(Campo(oferta=oferta, campo=nombre, estado="no_indicado", metodo=metodo))
        elif len(distintos) == 1:
            (valor, unidad, regimen), origen = hallazgos[0]
            campos.append(
                Campo(
                    oferta=oferta,
                    campo=nombre,
                    valor=valor,
                    unidad=unidad,
                    regimen=regimen,
                    estado="extraido",
                    metodo=metodo,
                    origen=origen,
                )
            )
        else:
            campos.append(
                Campo(
                    oferta=oferta,
                    campo=nombre,
                    estado="ambiguo",
                    metodo=metodo,
                    candidatos=[origen for _, origen in hallazgos],
                )
            )
    return campos


def extraer_bronze(ruta_bronze: Path) -> list[Campo]:
    """Extrae los campos de todos los documentos de una partición de bronze."""
    documentos = pd.read_parquet(ruta_bronze / "documentos.parquet")
    lineas = pd.read_parquet(ruta_bronze / "lineas.parquet")
    campos = []
    for documento in documentos.itertuples():
        del_documento = lineas[lineas["archivo"] == documento.archivo].to_dict("records")
        campos.extend(extraer_documento(del_documento, documento.oferta))
    return campos
