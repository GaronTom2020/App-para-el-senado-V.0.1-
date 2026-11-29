"""Autoría de un expediente como categoría: de qué bloque(s) son sus autores, o qué origen tiene.

Cada ficha del Senado trae sus autores con el enlace a la página del senador (`/senadores/senador/{id}`).
Con ese ID se busca el bloque en el listado «agrupados por bloques» (senadores.bloques), que se pide una
sola vez y queda un día en la caché. No hay ningún pedido nuevo por expediente.

La categoría de un expediente es:
- el bloque de cada senador que lo firma («Justicialista», «UCR - Unión Cívica Radical»…), o
- si no lo firma ningún senador, su origen («Poder Ejecutivo Nacional», «Cámara de Diputados»…).

Dos límites que el informe debe decir:
- Los bloques son los de hoy: un senador que cambió de bloque figura en el actual, y uno que ya no está en
  funciones figura como «Sin bloque actual».
- El primer autor de la ficha se toma como primer firmante. El sitio no lo rotula, pero así ordena la lista.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config, senadores
from .cliente import ErrorRed
from .modelos import Ficha

SIN_BLOQUE = "Sin bloque actual"
AVISO = ("Autoría: los bloques son los actuales (quien cambió de bloque figura donde está hoy; quien ya no está en "
         "funciones, como «Sin bloque actual»). Se toma como primer firmante al primer autor de la ficha.")
_RE_ID = re.compile(r"/senador/(\d+)")
MAX_BLOQUES = 3          # más bloques que estos: la celda dice «Transversal»
MAX_NOMBRES = 2          # firmantes que se nombran en una celda; el resto, «y N más»


@dataclass
class Autoria:
    bloque_de: dict[int, str] = field(default_factory=dict)      # ID de senador → bloque actual

    def firmantes(self, ficha: Ficha) -> list[tuple[str, str]]:
        """[(nombre del autor, bloque)] de una ficha, en el orden de la ficha y sin repetir."""
        vistos, salida = set(), []
        for a in ficha.autores:
            m = _RE_ID.search(a.url or "")
            if m and int(m.group(1)) not in vistos:
                vistos.add(int(m.group(1)))
                salida.append((a.nombre, self.bloque_de.get(int(m.group(1)), SIN_BLOQUE)))
        return salida

    def categoria(self, ficha: Ficha) -> list[str]:
        """Los bloques de sus autores, o el origen del expediente si no lo firma ningún senador."""
        bloques = list(dict.fromkeys(b for _n, b in self.firmantes(ficha)))
        return bloques or [config.ORIGENES.get(ficha.id.origen, ficha.id.origen)]

    def etiqueta(self, ficha: Ficha) -> str:
        """La categoría para una celda: los bloques, o «Transversal (N bloques)» si son muchos."""
        bloques = self.categoria(ficha)
        if len(bloques) > MAX_BLOQUES:
            return f"Transversal ({len(bloques)} bloques)"
        return " · ".join(bloques)

    def quienes(self, ficha: Ficha) -> str:
        """«Royon, Flavia Gabriela y 2 más»: el primer firmante y cuántos más firman."""
        nombres = [n for n, _b in self.firmantes(ficha)]
        if len(nombres) <= MAX_NOMBRES:
            return " y ".join(nombres)
        return f"{', '.join(nombres[:MAX_NOMBRES])} y {len(nombres) - MAX_NOMBRES} más"

    def texto(self, ficha: Ficha) -> str:
        """Una línea para una planilla: «Primero los Salteños · Despierta Chubut (Royon… y 2 más)»."""
        quienes = self.quienes(ficha)
        return " · ".join(self.categoria(ficha)) + (f" — {quienes}" if quienes else "")


def hay_senadores(fichas: list[Ficha]) -> bool:
    return any(_RE_ID.search(a.url or "") for f in fichas for a in f.autores)


def para_fichas(cliente, fichas: list[Ficha], avisar=None) -> Autoria | None:
    """La autoría de las fichas, o None si ninguna tiene senadores o no se pudo leer la composición."""
    avisar = avisar or (lambda *a, **k: None)
    if not hay_senadores(fichas):
        return None
    try:
        composicion = senadores.bloques(cliente)
    except ErrorRed as e:
        avisar("advertencia", f"No se pudo leer la composición de los bloques: el informe no trae la autoría ({e})")
        return None
    return Autoria({s.id: nombre for nombre, integrantes in composicion.items() for s in integrantes})


__all__ = ["Autoria", "para_fichas", "hay_senadores", "SIN_BLOQUE", "AVISO"]
