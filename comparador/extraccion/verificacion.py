"""R03: toda cita de la IA se verifica contra bronze antes de entrar en silver.

Un valor de la IA queda `extraido` solo si la línea citada existe, contiene el texto citado,
no es sospechosa y muestra el valor (y, en la potencia, la unidad y el régimen) declarado.
Si no, queda `no_verificado`: se guarda lo propuesto para auditoría, pero no se usa.
"""

import re

import pandas as pd

from comparador.bronze import sin_tildes
from comparador.extraccion.esquema import CampoIA
from comparador.extraccion.reglas import NUMERO, parsear_numero, regimen
from comparador.modelos import Campo, Origen

UNIDAD_POR_DEFECTO = {"plazo_entrega_dias": "dias", "garantia_meses": "meses"}


def _normalizar(texto: str) -> str:
    return " ".join(texto.split())


def _pagina(linea: dict) -> int | None:
    pagina = linea.get("pagina")
    return None if pagina is None or pd.isna(pagina) else int(pagina)


def _buscar_linea(lineas: list[dict], pagina: int | None, numero: int) -> dict | None:
    for linea in lineas:
        # En un .txt la página es nula; se acepta que la IA la cite como 1.
        if int(linea["linea"]) == numero and (_pagina(linea) or 1) == (pagina or 1):
            return linea
    return None


def _motivo_rechazo(campo_ia: CampoIA, linea: dict | None) -> str | None:
    cita = campo_ia.cita
    if campo_ia.valor is None or cita is None:
        return "sin valor o sin cita"
    if linea is None:
        return "la línea citada no existe"
    if linea["sospechosa"]:
        return "la línea citada es sospechosa"
    if _normalizar(cita.texto) not in _normalizar(linea["texto"]):
        return "el texto citado no está en la línea"
    texto = sin_tildes(linea["texto"])
    if campo_ia.valor not in {parsear_numero(n) for n in re.findall(NUMERO, texto)}:
        return "el valor no aparece en la línea"
    if campo_ia.campo == "potencia":
        unidad = sin_tildes(campo_ia.unidad or "")
        if not unidad or not re.search(rf"\b{re.escape(unidad)}\b", texto):
            return "la unidad no aparece en la línea"
        if campo_ia.regimen and campo_ia.regimen != regimen(texto):
            return "el régimen no aparece en la línea"
    return None


def verificar(
    campo_ia: CampoIA, oferta: str, archivo: str, lineas: list[dict], metodo: str
) -> Campo:
    """Convierte la respuesta de la IA en un Campo: extraido, no_indicado o no_verificado."""
    base = {"oferta": oferta, "campo": campo_ia.campo, "metodo": metodo}
    if campo_ia.estado == "no_indicado":
        return Campo(**base, estado="no_indicado")

    cita = campo_ia.cita
    linea = _buscar_linea(lineas, cita.pagina, cita.linea) if cita else None
    unidad = campo_ia.unidad or UNIDAD_POR_DEFECTO.get(campo_ia.campo)
    datos = {**base, "valor": campo_ia.valor, "unidad": unidad, "regimen": campo_ia.regimen}

    if _motivo_rechazo(campo_ia, linea) is None:
        origen = Origen(
            archivo=archivo, pagina=_pagina(linea), linea=int(linea["linea"]), texto=linea["texto"]
        )
        return Campo(**datos, estado="extraido", origen=origen)

    propuesto = (
        Origen(archivo=archivo, pagina=cita.pagina, linea=cita.linea, texto=cita.texto)
        if cita
        else None
    )
    return Campo(**datos, estado="no_verificado", origen=propuesto)
