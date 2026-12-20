"""CLI: python -m comparador

Conecta las etapas en orden. No contiene lógica propia: cada etapa vive en su módulo.
"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from comparador import __version__
from comparador.bronze import BronzeInmutable, FormatoNoSoportado, escribir_bronze
from comparador.extraccion.ia import ErrorIA, ExtractorClaude, ExtractorSimulado, completar_con_ia
from comparador.extraccion.reglas import extraer_bronze
from comparador.modelos import Solicitud
from comparador.silver import escribir_campos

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
        bronze = escribir_bronze(args.entrada, args.lake, solicitud)
        extraidos = extraer_bronze(bronze.ruta)
        ia = None
        if args.modo != "reglas":
            extractor = ExtractorSimulado() if args.modo == "simulado" else ExtractorClaude()
            extraidos, ia = completar_con_ia(extraidos, bronze.ruta, extractor, args.cache)
        campos = escribir_campos(extraidos, args.lake, solicitud)
    except (
        FileNotFoundError,
        ValidationError,
        FormatoNoSoportado,
        BronzeInmutable,
        ErrorIA,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"solicitud: {solicitud.solicitud} (modo {args.modo})")
    print(
        f"bronze: {bronze.documentos} documentos, {bronze.lineas} líneas, "
        f"{bronze.sospechosas} sospechosas en {bronze.ruta}"
    )
    if ia:
        print(f"ia ({args.modo}): {ia.consultados} campos consultados, {_estados(ia.por_estado)}")
    ambiguos = campos.por_estado.get("ambiguo", 0)
    print(f"silver: {campos.total} campos ({_estados(campos.por_estado)}, {ambiguos} ambiguos)")
    print("Siguientes etapas aún no implementadas.")
    return 0


if __name__ == "__main__":
    # En Windows, al redirigir la salida Python usa cp1252; se fuerza UTF-8 para las tildes.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
