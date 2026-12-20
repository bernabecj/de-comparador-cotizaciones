"""CLI: python -m comparador

Conecta las etapas en orden. No contiene lógica propia: cada etapa vive en su módulo.
"""

import argparse
import sys
from pathlib import Path

from comparador import __version__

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
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = crear_parser().parse_args(argv)
    print(f"entrada:   {args.entrada}")
    print(f"solicitud: {args.solicitud}")
    print(f"lake:      {args.lake}")
    print(f"modo:      {args.modo}")
    print("Etapas aún no implementadas (bloque 0).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
