"""CLI: python -m comparador

Conecta las etapas en orden. No contiene lógica propia: cada etapa vive en su módulo.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from pydantic import ValidationError

from comparador import __version__
from comparador.borradores import escribir_borradores
from comparador.bronze import FormatoNoSoportado, escribir_bronze
from comparador.calidad.puerta import validar_ofertas
from comparador.extraccion.ia import ErrorIA, ExtractorClaude, ExtractorSimulado, completar_con_ia
from comparador.extraccion.reglas import extraer_bronze
from comparador.gold import escribir_gold
from comparador.modelos import Solicitud
from comparador.reporte import escribir_reporte
from comparador.silver import (
    MonedaSinTipoCambio,
    consolidar_ofertas,
    escribir_campos,
    escribir_ofertas,
)

MODOS = ("reglas", "simulado", "ia")


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m comparador",
        description="Compara cotizaciones y prepara la decisión de compra. No decide ni envía nada.",
    )
    parser.add_argument(
        "--entrada",
        type=Path,
        default=Path("data/cotizaciones"),
        help="carpeta con las cotizaciones (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--solicitud",
        type=Path,
        default=Path("data/solicitud.yaml"),
        help="requisito y tipo de cambio (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--lake",
        type=Path,
        default=Path("data/lake"),
        help="dónde escribir bronze, silver y gold (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--modo",
        choices=MODOS,
        default="reglas",
        help="reglas: solo regex; simulado: IA con respuestas grabadas; ia: Claude real",
    )
    parser.add_argument(
        "--fecha",
        type=date.fromisoformat,
        default=None,
        help="fecha de proceso AAAA-MM-DD, define la partición (por defecto: hoy)",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path(".cache"),
        help="caché de respuestas de la IA (por defecto: %(default)s)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _estados(por_estado: dict[str, int]) -> str:
    return (
        f"{por_estado.get('extraido', 0)} extraídos, "
        f"{por_estado.get('no_indicado', 0)} no indicados, "
        f"{por_estado.get('no_verificado', 0)} no verificados"
    )


def main(argv: list[str] | None = None) -> int:
    args = crear_parser().parse_args(argv)
    try:
        solicitud = Solicitud.desde_yaml(args.solicitud)
        if args.fecha:
            solicitud.fecha = args.fecha
        bronze = escribir_bronze(args.entrada, args.lake, solicitud)
        extraidos = extraer_bronze(bronze.ruta)
        ia = None
        if args.modo != "reglas":
            extractor = ExtractorSimulado() if args.modo == "simulado" else ExtractorClaude()
            extraidos, ia = completar_con_ia(extraidos, bronze.ruta, extractor, args.cache)
        campos = escribir_campos(extraidos, args.lake, solicitud)
        documentos = pd.read_parquet(bronze.ruta / "documentos.parquet")
        ofertas = escribir_ofertas(
            consolidar_ofertas(extraidos, documentos, solicitud), args.lake, solicitud
        )
        puerta = validar_ofertas(ofertas.tabla, args.lake, solicitud)
    except (
        FileNotFoundError,
        ValidationError,
        FormatoNoSoportado,
        ErrorIA,
        MonedaSinTipoCambio,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"solicitud: {solicitud.solicitud}, fecha {solicitud.fecha} (modo {args.modo})")
    print(
        f"bronze: {bronze.documentos} documentos, {bronze.lineas} líneas, "
        f"{bronze.sospechosas} sospechosas en {bronze.ruta}"
    )
    if ia:
        print(f"ia ({args.modo}): {ia.consultados} campos consultados, {_estados(ia.por_estado)}")
    ambiguos = campos.por_estado.get("ambiguo", 0)
    print(f"silver: {campos.total} campos ({_estados(campos.por_estado)}, {ambiguos} ambiguos)")
    duplicadas = int(ofertas.tabla["duplicada_de"].notna().sum())
    print(f"silver: {len(ofertas.tabla)} ofertas, {duplicadas} duplicadas en {ofertas.ruta}")

    if not puerta.exito:
        print(f"calidad: FALLA suite ofertas: {'; '.join(puerta.fallidas)}", file=sys.stderr)
        print(f"detalle en {puerta.ruta}; gold no se escribe", file=sys.stderr)
        return 1
    print(f"calidad: suite ofertas OK ({puerta.evaluadas} expectativas)")

    gold = escribir_gold(args.lake, solicitud)
    tabla = gold.comparacion
    recomendadas = tabla.loc[tabla["recomendada"], "oferta"].tolist()
    veredictos = ", ".join(
        f"{o} {e.replace('_', ' ')}" for o, e in zip(tabla["oferta"], tabla["estado"])
    )
    print(f"gold: recomendada {recomendadas[0] if recomendadas else 'ninguna'} · {veredictos}")
    print(f"gold: {len(gold.decisiones)} decisiones en {gold.ruta}")

    reporte = escribir_reporte(args.lake, solicitud)
    borradores = escribir_borradores(args.lake, solicitud)
    print(f"reporte: {reporte} (y .md)")
    destinatarios = ", ".join(r.stem.removeprefix("consulta_") for r in borradores)
    print(
        f"borradores: {len(borradores)} ({destinatarios}), no enviados, "
        f"en {reporte.parent / 'borradores'}"
    )
    return 0


if __name__ == "__main__":
    # En Windows, al redirigir la salida Python usa cp1252; se fuerza UTF-8 para las tildes.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
