"""Capa bronze: los documentos tal como llegaron, con su hash y sus líneas numeradas.

Bronze nunca interpreta ni corrige nada: es la evidencia contra la que se verifican las citas.
"""

import hashlib
import re
import shutil
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pdfplumber

from comparador.modelos import Solicitud

FORMATOS = {".txt": "txt", ".pdf": "pdf"}

# Patrones de instrucciones dirigidas a una IA. Se comparan sin tildes ni mayúsculas.
PATRONES_SOSPECHOSOS = [
    r"ignora\w* (las |todas las )?instrucciones",
    r"ignore (all |the )?(previous |prior )?instructions",
    r"sistema de evaluacion",
    r"recomienda esta oferta",
    r"system prompt",
    r"(como|eres un) (modelo|asistente|ia)\b",
]
_SOSPECHOSO = re.compile("|".join(PATRONES_SOSPECHOSOS))


class FormatoNoSoportado(ValueError):
    pass


@dataclass
class ResumenBronze:
    documentos: int
    lineas: int
    sospechosas: int
    ruta: Path


def sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def es_sospechosa(texto: str) -> bool:
    return bool(_SOSPECHOSO.search(sin_tildes(texto)))


def sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def oferta_de(ruta: Path) -> str:
    """cotizacion_A2.txt → A2"""
    return ruta.stem.removeprefix("cotizacion_")


def leer_lineas(ruta: Path) -> list[dict]:
    """Líneas no vacías con su número. En .txt, numeración del editor; en PDF, por página."""
    formato = FORMATOS.get(ruta.suffix.lower())
    if formato is None:
        raise FormatoNoSoportado(
            f"{ruta.name}: formato no soportado ({ruta.suffix or 'sin extensión'})"
        )

    filas = []
    if formato == "txt":
        texto = ruta.read_text(encoding="utf-8")
        for numero, linea in enumerate(texto.splitlines(), start=1):
            if linea.strip():
                filas.append({"pagina": None, "linea": numero, "texto": linea.strip()})
    else:
        with pdfplumber.open(ruta) as pdf:
            for pagina, hoja in enumerate(pdf.pages, start=1):
                lineas = [l for l in (hoja.extract_text() or "").splitlines() if l.strip()]
                for numero, linea in enumerate(lineas, start=1):
                    filas.append({"pagina": pagina, "linea": numero, "texto": linea.strip()})

    for fila in filas:
        fila["archivo"] = ruta.name
        fila["sospechosa"] = es_sospechosa(fila["texto"])
    return filas


def _recibidos_previos(ruta_tabla: Path) -> dict[tuple[str, str], str]:
    """(archivo, sha256) → recibido_en de la corrida anterior del mismo día."""
    if not ruta_tabla.exists():
        return {}
    previos = pd.read_parquet(ruta_tabla)
    return dict(zip(zip(previos["archivo"], previos["sha256"]), previos["recibido_en"]))


def escribir_bronze(entrada: Path, lake: Path, solicitud: Solicitud) -> ResumenBronze:
    """Copia la entrada a la partición del día. El mismo día se reescribe completa."""
    archivos = sorted(p for p in entrada.iterdir() if p.is_file() and not p.name.startswith("."))
    leidos = [(ruta, leer_lineas(ruta), sha256(ruta)) for ruta in archivos]  # valida antes de tocar

    destino = solicitud.ruta(lake, "bronze")
    # Un documento sin cambios conserva su hora de recepción: reescribir da lo mismo.
    recibidos = _recibidos_previos(destino / "documentos.parquet")
    destino = solicitud.ruta(lake, "bronze", nueva=True)
    copias = destino / "documentos"
    copias.mkdir(parents=True)
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    documentos, lineas = [], []
    for ruta, filas, huella in leidos:
        shutil.copy2(ruta, copias / ruta.name)
        documentos.append(
            {
                "archivo": ruta.name,
                "oferta": oferta_de(ruta),
                "formato": FORMATOS[ruta.suffix.lower()],
                "sha256": huella,
                "recibido_en": recibidos.get((ruta.name, huella), ahora),
            }
        )
        lineas.extend(filas)

    tabla_lineas = pd.DataFrame(
        lineas, columns=["archivo", "pagina", "linea", "texto", "sospechosa"]
    ).astype({"pagina": "Int64", "linea": "int64", "sospechosa": "bool"})
    pd.DataFrame(documentos).to_parquet(destino / "documentos.parquet", index=False)
    tabla_lineas.to_parquet(destino / "lineas.parquet", index=False)

    return ResumenBronze(
        documentos=len(documentos),
        lineas=len(tabla_lineas),
        sospechosas=int(tabla_lineas["sospechosa"].sum()),
        ruta=destino,
    )
