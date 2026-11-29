"""Quién es oficialismo, simpatizante, oposición dialoguista u oposición: lo define el usuario, no el programa.

«Simpatizante» es el dialoguista que acompaña al gobierno; «Oposición dialoguista», el que negocia pero se inclina
hacia la oposición.

Se clasifica por bloque y, si hace falta, senador por senador (el ajuste de un senador manda sobre su bloque).
Lo elegido se guarda en `alineamientos.json` en la carpeta del programa y se usa en el informe de votaciones.

Punto de partida, que el usuario puede cambiar: solo el bloque La Libertad Avanza figura como oficialismo;
todo lo demás queda «Sin clasificar» hasta que se defina. El programa no decide quién es aliado u opositor.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import config
from .senadores import Legislador

CATEGORIAS = ("Oficialismo", "Simpatizante", "Oposición dialoguista", "Oposición")   # de más a menos cerca del gobierno
SIN_CLASIFICAR = "Sin clasificar"
OPCIONES = CATEGORIAS + (SIN_CLASIFICAR,)
BLOQUES_INICIALES = {"La Libertad Avanza": "Oficialismo"}


def archivo_por_defecto() -> Path:
    return config.carpeta_app() / "alineamientos.json"


@dataclass
class Alineamientos:
    bloques: dict[str, str] = field(default_factory=lambda: dict(BLOQUES_INICIALES))
    senadores: dict[int, str] = field(default_factory=dict)          # ajustes por senador (ID → categoría)

    def del_bloque(self, bloque: str) -> str:
        return self.bloques.get(bloque, SIN_CLASIFICAR)

    def ajuste(self, senador: Legislador) -> str:
        """El ajuste propio del senador, o «» si sigue a su bloque."""
        return self.senadores.get(senador.id, "")

    def de(self, senador: Legislador) -> str:
        """Categoría de un senador: su ajuste si lo tiene; si no, la de su bloque."""
        return self.ajuste(senador) or self.del_bloque(senador.bloque)

    def fijar_bloque(self, bloque: str, categoria: str) -> None:
        self._validar(categoria)
        if categoria == SIN_CLASIFICAR:
            self.bloques.pop(bloque, None)
        else:
            self.bloques[bloque] = categoria

    def fijar_senador(self, id_: int, categoria: str) -> None:
        """«» quita el ajuste: el senador vuelve a seguir a su bloque."""
        if categoria:
            self._validar(categoria)
            self.senadores[id_] = categoria
        else:
            self.senadores.pop(id_, None)

    @staticmethod
    def _validar(categoria: str) -> None:
        if categoria not in OPCIONES:
            raise ValueError(f"«{categoria}» no es una categoría: {', '.join(OPCIONES)}.")


def cargar(archivo: Path | None = None) -> Alineamientos:
    """Lo guardado, o el punto de partida si todavía no se definió nada (o el archivo no se puede leer)."""
    archivo = Path(archivo) if archivo else archivo_por_defecto()
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        bloques = {str(k): v for k, v in datos.get("bloques", {}).items() if v in OPCIONES}
        senadores = {int(k): v for k, v in datos.get("senadores", {}).items() if v in OPCIONES}
    except (OSError, ValueError, AttributeError):
        return Alineamientos()
    return Alineamientos(bloques, senadores)


def guardar(alineamientos: Alineamientos, archivo: Path | None = None) -> None:
    archivo = Path(archivo) if archivo else archivo_por_defecto()
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(json.dumps({"bloques": alineamientos.bloques,
                                       "senadores": {str(k): v for k, v in alineamientos.senadores.items()}},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


__all__ = ["Alineamientos", "CATEGORIAS", "OPCIONES", "SIN_CLASIFICAR", "cargar", "guardar"]
