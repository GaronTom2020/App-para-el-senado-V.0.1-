"""Sube sola la versión y el README de un PR.

Lo corre el workflow «Versión del PR». El esquema es lanzamiento.función.parche: un PR con la etiqueta «lanzamiento»
sube el primero (y pone los otros en 0), con «funcion» sube el del medio (y pone el último en 0); cualquier otro sube el último. La base es la versión que ya tiene
`main`. Si el PR ya subió la versión a mano, no se toca; si la subió este mismo script y cambia la etiqueta, se
corrige. Se actualizan `informe_expedientes/__init__.py`, la línea «Versión actual» y la tabla de versiones del README.

    python controles/subir_version.py --base 1.14.0 --pr 59 --titulo "Un arreglo" [--funcion | --lanzamiento]

Imprime la versión resultante («1.14.1») o nada si no hubo cambios.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_VERSION = re.compile(r'^__version__ = "(\d+)\.(\d+)\.(\d+)"', re.M)
_ACTUAL = re.compile(r"Versión actual: \*\*[\d.]+\*\*")


def partes(version: str) -> tuple[int, int, int]:
    a, b, c = (int(x) for x in version.split("."))
    return a, b, c


def siguiente(base: str, funcion: bool, lanzamiento: bool = False) -> str:
    a, b, c = partes(base)
    if lanzamiento:
        return f"{a + 1}.0.0"
    return f"{a}.{b + 1}.0" if funcion else f"{a}.{b}.{c + 1}"


def _fila(version: str, tipo: str, pr: int, titulo: str) -> str:
    titulo = re.sub(r"^Versi[oó]n\s+[\d.]+\s*[:\-–]\s*", "", titulo.strip()).replace("|", "/")
    return f"| {version} | {tipo} | #{pr} | {titulo} | |"


def aplicar(raiz: Path, base: str, pr: int, titulo: str, funcion: bool, lanzamiento: bool = False) -> str | None:
    """Devuelve la versión puesta, o None si no había nada que hacer."""
    init = raiz / "informe_expedientes" / "__init__.py"
    readme = raiz / "README.md"
    texto = init.read_text(encoding="utf-8")
    m = _VERSION.search(texto)
    if m is None:
        raise SystemExit("No se encontró __version__")
    actual = ".".join(m.groups())
    objetivo = siguiente(base, funcion, lanzamiento)
    tipo = "Lanzamiento" if lanzamiento else "Función" if funcion else "Parche"
    md = readme.read_text(encoding="utf-8")
    lineas = md.split("\n")
    propia = next((i for i, x in enumerate(lineas) if re.match(rf"\| [\d.]+ \| (Función|Parche|Lanzamiento) \| #{pr} \|", x)), None)
    if propia is None and partes(actual) > partes(base):
        return None                                   # la versión la subió una persona: no se pisa
    if propia is not None and actual == objetivo:
        return None                                   # ya está al día
    fila = _fila(objetivo, tipo, pr, titulo)
    if propia is not None:
        previa = lineas[propia].split("|")
        lineas[propia] = fila if len(previa) < 5 else "|".join(fila.split("|")[:4] + [previa[4]] + fila.split("|")[5:])
    else:
        ultima = max(i for i, x in enumerate(lineas) if re.match(r"\| \d+\.\d+\.\d+ \|", x))
        lineas.insert(ultima + 1, fila)
    md = _ACTUAL.sub(f"Versión actual: **{objetivo}**", "\n".join(lineas), count=1)
    readme.write_text(md, encoding="utf-8")
    init.write_text(_VERSION.sub(f'__version__ = "{objetivo}"', texto, count=1), encoding="utf-8")
    return objetivo


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True, help="versión de main")
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--titulo", required=True)
    p.add_argument("--funcion", action="store_true")
    p.add_argument("--lanzamiento", action="store_true")
    a = p.parse_args()
    nueva = aplicar(RAIZ, a.base, a.pr, a.titulo, a.funcion, a.lanzamiento)
    if nueva:
        print(nueva)
    return 0


if __name__ == "__main__":
    sys.exit(main())
