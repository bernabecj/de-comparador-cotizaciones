"""Borradores de consulta (R10) como archivos .eml. Nada se envía.

`EmailMessage` de la librería estándar solo da formato. El destinatario queda vacío: una
dirección tomada de un documento no confiable no se usa; la completa una persona.
"""

from email.message import EmailMessage
from pathlib import Path

import pandas as pd

from comparador.gold import num
from comparador.modelos import Solicitud

ESTADO = "BORRADOR - NO ENVIADO"


def _pedido(consulta: str, oferta, solicitud: Solicitud) -> str:
    requisito = solicitud.requisito
    if consulta.startswith("potencia en"):
        if pd.isna(oferta.potencia):
            indicado = "Su cotización no indica la potencia."
        else:
            indicado = (
                f"Su cotización indica {num(oferta.potencia)} {oferta.unidad_potencia} "
                f"{oferta.regimen or 'sin régimen'}."
            )
        return (
            f"Potencia: {indicado} Requerimos la potencia continua en {requisito.unidad} "
            f"{requisito.regimen} (ISO 8528-1). No convertimos entre unidades ni regímenes sin "
            "datos del fabricante."
        )
    textos = {
        "garantía": "Garantía: el plazo de garantía, en meses, y desde cuándo se cuenta.",
        "precio": "Precio: el precio total, con su moneda.",
        "plazo de entrega": "Plazo de entrega: el plazo, en días.",
        "potencia": "Potencia: la potencia del equipo, con su unidad y régimen.",
    }
    return textos[consulta]


def _borrador(oferta, solicitud: Solicitud) -> EmailMessage:
    pedidos = "\n".join(f"- {_pedido(c, oferta, solicitud)}" for c in oferta.consultas)
    cuerpo = (
        "Estimados señores:\n\n"
        f"En relación con su cotización ({oferta.archivo}) para la solicitud "
        f"{solicitud.solicitud}, necesitamos que nos confirmen lo siguiente:\n\n"
        f"{pedidos}\n\n"
        "Con esta información podremos completar la evaluación de su oferta.\n\n"
        "Atentamente,\n"
        "Departamento de Compras\n"
    )
    mensaje = EmailMessage()
    mensaje["Subject"] = f"[BORRADOR] Consulta sobre su cotización ({solicitud.solicitud})"
    mensaje["X-Estado"] = ESTADO
    mensaje["X-Destinatario"] = "completar con el contacto registrado del proveedor"
    mensaje["X-Oferta"] = oferta.oferta
    mensaje.set_content(cuerpo, charset="utf-8", cte="8bit")
    return mensaje


def escribir_borradores(lake: Path, solicitud: Solicitud) -> list[Path]:
    particion = f"solicitud={solicitud.solicitud}"
    gold = lake / "gold" / particion
    comparacion = pd.read_parquet(gold / "comparacion.parquet")
    archivos = pd.read_parquet(lake / "silver" / particion / "ofertas.parquet")
    tabla = comparacion.merge(archivos[["oferta", "archivo"]], on="oferta")

    destino = gold / "borradores"
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.eml"):  # al regenerar no quedan borradores obsoletos
        viejo.unlink()

    rutas = []
    for oferta in tabla[tabla["consultas"].map(len) > 0].itertuples():
        ruta = destino / f"consulta_{oferta.oferta}.eml"
        ruta.write_bytes(bytes(_borrador(oferta, solicitud)))
        rutas.append(ruta)
    return rutas
