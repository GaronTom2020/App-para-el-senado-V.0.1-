"""Votaciones de una sesión, por grupos de senadores (bloque, provincia, partido o alianza, fin de mandato).

Dónde está cada dato:
- El listado anual de votaciones (`votaciones/actas`) dice qué actas son de la sesión: las que llevan su fecha
  (también las posteriores a la medianoche) y su número dentro de la sesión.
- El PDF de cada acta trae el voto de cada senador por nombre, que se cruza con el listado oficial de senadores
  (senadores.padron): bloque, provincia, partido o alianza con que ingresó y año en que vence su mandato.

Qué se calcula, para cada votación y para el grupo elegido:
- los votos del grupo (a favor, en contra, abstenciones, ausentes);
- su cohesión: el porcentaje de los presentes que votó como la mayoría del grupo;
- quiénes votaron distinto de su grupo.
Y de toda la sesión: las votaciones más ajustadas, los senadores que más se apartaron de su grupo y el
ausentismo por grupo.

Las votaciones «en particular» (artículo por artículo) se dejan afuera salvo que se pidan: son la mayoría y
casi siempre repiten lo que se votó en general. De la sesión de prueba, 21 de 26.
"""

from __future__ import annotations

import json
import os
import threading
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from . import alineamientos as alin_mod, config, senadores
from .alineamientos import Alineamientos
from .cliente import Cancelado, Cliente, ErrorRed
from .modelos import Votacion
from .senadores import Legislador, Padron
from .votaciones import Indice, ErrorVotaciones, _a_dict, _de_dict, _mezclar, parsear_pdf, texto_pdf, votos_nominales

SIN_IDENTIFICAR = "Sin identificar"
AFIRMATIVO, NEGATIVO, ABSTENCION, AUSENTE = "AFIRMATIVO", "NEGATIVO", "ABSTENCION", "AUSENTE"
VOTOS = (AFIRMATIVO, NEGATIVO, ABSTENCION, AUSENTE)
MAX_BYTES_ACTA = 5 * 1024 * 1024
VERSION_CACHE = 1
MAX_DISIDENTES = 12

# Cómo se agrupa a los senadores: clave → (nombre en el informe, función de (senador, alineamientos)).
DIMENSIONES = {
    "alineamiento": ("Oficialismo y oposición", lambda x, a: a.de(x)),
    "bloque": ("Bloque", lambda x, a: x.bloque),
    "provincia": ("Provincia", lambda x, a: x.provincia),
    "alianza": ("Partido o alianza", lambda x, a: x.alianza),
    "mandato": ("Fin de mandato", lambda x, a: x.mandato),
}


@dataclass
class OpcionesVotos:
    incluir_particulares: bool = False          # las votaciones artículo por artículo
    alineamientos: Alineamientos | None = None  # quién es oficialismo, simpatizante u oposición; None = lo guardado
    formatos: tuple[str, ...] = ("xlsx", "html", "csv")
    carpeta_salida: Path = field(default_factory=config.carpeta_informes_por_defecto)
    nombre_archivo: str | None = None


@dataclass
class Voto:
    nombre: str                                 # como figura en el acta: «Royon, Flavia»
    voto: str                                   # AFIRMATIVO · NEGATIVO · ABSTENCION · AUSENTE
    senador: Legislador | None = None

    def grupo(self, dimension: str, alineamientos: Alineamientos) -> str:
        return DIMENSIONES[dimension][1](self.senador, alineamientos) if self.senador else SIN_IDENTIFICAR


@dataclass
class VotacionNominal:
    acta: Votacion
    votos: list[Voto]

    def cuenta(self, voto: str) -> int:
        return sum(1 for v in self.votos if v.voto == voto)

    @property
    def afirmativos(self) -> int:
        return self.cuenta(AFIRMATIVO)

    @property
    def negativos(self) -> int:
        return self.cuenta(NEGATIVO)

    @property
    def abstenciones(self) -> int:
        return self.cuenta(ABSTENCION)

    @property
    def ausentes(self) -> int:
        return self.cuenta(AUSENTE)

    @property
    def margen(self) -> int:
        """Diferencia entre afirmativos y negativos: cuanto menor, más ajustada."""
        return abs(self.afirmativos - self.negativos)

    @property
    def particular(self) -> bool:
        a = self.acta
        return a.en_particular and not a.en_general and not a.insistencia

    @property
    def titulo(self) -> str:
        return self.acta.titulo or self.acta.tipo or f"Votación {self.acta.numero_en_sesion}"


@dataclass
class FilaGrupo:
    grupo: str
    integrantes: int
    afirmativos: int
    negativos: int
    abstenciones: int
    ausentes: int
    postura: str                                # «A favor», «En contra», «Se abstiene», «Dividido» o «Ausente»
    cohesion: float | None                      # 0-1; None si todos estaban ausentes
    disidentes: list[Voto] = field(default_factory=list)


@dataclass
class ResultadoVotos:
    fecha: date
    votaciones: list[VotacionNominal]
    padron: Padron
    alineamientos: Alineamientos = field(default_factory=Alineamientos)
    incluir_particulares: bool = False
    generado: datetime = field(default_factory=datetime.now)
    archivos: dict[str, Path] = field(default_factory=dict)
    advertencias: list[str] = field(default_factory=list)
    leidas: int = 0                             # actas de la sesión que se pudieron leer, sean o no las mostradas
    total_actas: int = 0

    @property
    def mostradas(self) -> list[VotacionNominal]:
        return [v for v in self.votaciones if self.incluir_particulares or not v.particular]

    @property
    def sin_identificar(self) -> list[str]:
        return sorted({v.nombre for vn in self.votaciones for v in vn.votos if v.senador is None})

    @property
    def titulo(self) -> str:
        return f"Votaciones del {self.fecha:%d/%m/%Y}"


# ==================================================================== lectura

_cerrojo = threading.Lock()


def _archivo_cache(cliente) -> Path | None:
    carpeta = getattr(cliente, "carpeta_cache", None)
    return Path(carpeta) / "votos_nominales.json" if carpeta and getattr(cliente, "usar_cache", False) else None


def _leer_cache(archivo: Path | None) -> dict:
    if archivo and archivo.exists():
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            if datos.get("version") == VERSION_CACHE:
                return datos.get("actas", {})
        except (OSError, ValueError):
            pass
    return {}


def _guardar_cache(archivo: Path | None, nuevas: dict) -> None:
    if not archivo or not nuevas:
        return
    with _cerrojo:
        actas = _leer_cache(archivo)
        actas.update(nuevas)
        try:
            archivo.parent.mkdir(parents=True, exist_ok=True)
            temporal = archivo.with_suffix(".tmp")
            temporal.write_text(json.dumps({"version": VERSION_CACHE, "actas": actas}, ensure_ascii=False),
                                encoding="utf-8")
            os.replace(temporal, archivo)
        except OSError:
            pass


def _identificar(votos: list[tuple[str, str]], padron: Padron) -> list[Voto]:
    return [Voto(nombre, voto, padron.buscar(nombre)) for nombre, voto in votos]


def leer(cliente: Cliente, fecha: date, opciones: OpcionesVotos | None = None, avisar=None,
         hoy: date | None = None) -> ResultadoVotos:
    """Las votaciones nominales de la sesión del `fecha`, con el voto de cada senador."""
    opciones = opciones or OpcionesVotos()
    avisar = avisar or (lambda *a, **k: None)
    hoy = hoy or date.today()
    avisar("etapa", "Leyendo el listado de senadores…")
    padron = senadores.padron(cliente)
    alineamientos = opciones.alineamientos if opciones.alineamientos is not None else alin_mod.cargar()
    res = ResultadoVotos(fecha, [], padron, alineamientos, opciones.incluir_particulares)

    avisar("etapa", "Buscando las votaciones de la sesión…")
    filas = [f for f in Indice.para(cliente).filas(cliente, fecha.year, hoy) if f.fecha == fecha]
    filas.sort(key=lambda f: (int(f.numero_en_sesion) if f.numero_en_sesion.isdigit() else 10 ** 6, f.id))
    res.total_actas = len(filas)
    archivo = _archivo_cache(cliente)
    guardadas = _leer_cache(archivo)
    nuevas, fallidas = {}, []
    for i, fila in enumerate(filas, 1):
        cliente.verificar_cancelacion()
        avisar("progreso", actual=i - 1, total=len(filas))
        avisar("etapa", f"Acta {i} de {len(filas)}…")
        guardada = guardadas.get(str(fila.id))
        try:
            if guardada:
                pdf, votos = _de_dict(guardada["pdf"]), [tuple(x) for x in guardada["votos"]]
            else:
                if not fila.url_pdf:
                    raise ErrorVotaciones("el acta no tiene PDF")
                texto = texto_pdf(cliente.get(fila.url_pdf, binario=True, max_bytes=MAX_BYTES_ACTA).contenido or b"")
                pdf, votos = parsear_pdf(texto, fila.id), votos_nominales(texto)
                if votos and fecha < hoy:
                    nuevas[str(fila.id)] = {"pdf": _a_dict(pdf), "votos": votos}
            if not votos:
                raise ErrorVotaciones("el acta no trae la lista nominal")
        except Cancelado:
            raise
        except (ErrorRed, ErrorVotaciones):
            fallidas.append(fila.id)
            continue
        res.votaciones.append(VotacionNominal(_mezclar(fila, pdf), _identificar(votos, padron)))
    avisar("progreso", actual=len(filas), total=len(filas))
    _guardar_cache(archivo, nuevas)
    res.leidas = len(res.votaciones)
    if fallidas:
        cuales = ", ".join(str(x) for x in fallidas[:6]) + ("…" if len(fallidas) > 6 else "")
        res.advertencias.append(f"No se pudo leer el voto nominal de {len(fallidas)} de las {len(filas)} actas de la "
                                f"sesión ({cuales}): no figuran en el informe.")
    if not filas:
        res.advertencias.append(f"El listado de votaciones no tiene actas del {fecha:%d/%m/%Y}: la sesión no se hizo "
                                "o el sitio todavía no las publicó.")
    sin = res.sin_identificar
    if sin:
        res.advertencias.append("No se pudo identificar a " + ", ".join(sin[:5]) + ("…" if len(sin) > 5 else "")
                                + f": figuran como «{SIN_IDENTIFICAR}» y no entran en su bloque.")
    return res


# =================================================================== análisis

def _postura(a: int, n: int, ab: int) -> str:
    if a == n == ab == 0:
        return "Ausente"
    mayor = max(a, n, ab)
    if sorted((a, n, ab), reverse=True)[1] == mayor:      # empate en el primer lugar
        return "Dividido"
    return {a: "A favor", n: "En contra", ab: "Se abstiene"}[mayor]


def _voto_mayoritario(cuentas: Counter) -> str | None:
    presentes = [(cuentas[v], v) for v in (AFIRMATIVO, NEGATIVO, ABSTENCION) if cuentas[v]]
    if not presentes:
        return None
    presentes.sort(reverse=True)
    return presentes[0][1] if len(presentes) == 1 or presentes[0][0] > presentes[1][0] else None


def _orden_grupos(dimension: str, filas: list) -> list:
    """Alineamiento en su orden fijo; bloque y partido por tamaño; provincia y mandato por nombre."""
    if dimension == "alineamiento":
        orden = {c: i for i, c in enumerate(alin_mod.OPCIONES)}
        return sorted(filas, key=lambda f: (f.grupo == SIN_IDENTIFICAR, orden.get(f.grupo, 99)))
    if dimension in ("bloque", "alianza"):
        return sorted(filas, key=lambda f: (f.grupo == SIN_IDENTIFICAR, -f.integrantes, f.grupo))
    return sorted(filas, key=lambda f: (f.grupo == SIN_IDENTIFICAR, f.grupo))


def por_grupo(vn: VotacionNominal, dimension: str, alineamientos: Alineamientos | None = None) -> list[FilaGrupo]:
    """Una fila por grupo: sus votos en esta votación, su cohesión y quiénes votaron distinto."""
    alineamientos = alineamientos or Alineamientos()
    grupos: dict[str, list[Voto]] = {}
    for v in vn.votos:
        grupos.setdefault(v.grupo(dimension, alineamientos), []).append(v)
    filas = []
    for nombre, votos in grupos.items():
        c = Counter(v.voto for v in votos)
        presentes = c[AFIRMATIVO] + c[NEGATIVO] + c[ABSTENCION]
        mayoritario = _voto_mayoritario(c)
        disidentes = [v for v in votos if v.voto in (AFIRMATIVO, NEGATIVO, ABSTENCION)
                      and mayoritario is not None and v.voto != mayoritario]
        cohesion = (max(c[AFIRMATIVO], c[NEGATIVO], c[ABSTENCION]) / presentes) if presentes else None
        filas.append(FilaGrupo(nombre, len(votos), c[AFIRMATIVO], c[NEGATIVO], c[ABSTENCION], c[AUSENTE],
                               _postura(c[AFIRMATIVO], c[NEGATIVO], c[ABSTENCION]), cohesion, disidentes))
    return _orden_grupos(dimension, filas)


def mas_ajustadas(res: ResultadoVotos, cuantas: int = 5) -> list[VotacionNominal]:
    """Las votaciones mostradas con menor diferencia entre afirmativos y negativos (con algún negativo)."""
    candidatas = [v for v in res.mostradas if v.negativos]
    return sorted(candidatas, key=lambda v: (v.margen, v.acta.id))[:cuantas]


@dataclass
class ResumenSenador:
    senador: Legislador
    votaciones: int = 0                         # en las que estuvo presente
    disidencias: int = 0                        # veces que votó distinto de la mayoría de su grupo
    ausencias: int = 0


def por_senador(res: ResultadoVotos, dimension: str = "bloque") -> list[ResumenSenador]:
    """Por senador identificado: cuántas veces se apartó de su grupo y cuántas faltó, en las votaciones mostradas."""
    filas: dict[int, ResumenSenador] = {}
    for vn in res.mostradas:
        distintos = {id(v) for f in por_grupo(vn, dimension, res.alineamientos) for v in f.disidentes}
        for v in vn.votos:
            if v.senador is None:
                continue
            r = filas.setdefault(v.senador.id, ResumenSenador(v.senador))
            if v.voto == AUSENTE:
                r.ausencias += 1
            else:
                r.votaciones += 1
                r.disidencias += id(v) in distintos
    return sorted(filas.values(), key=lambda r: (-r.disidencias, -r.ausencias, r.senador.legible))


@dataclass
class AusentismoGrupo:
    grupo: str
    integrantes: int
    ausencias: int
    posibles: int

    @property
    def porcentaje(self) -> float:
        return self.ausencias / self.posibles if self.posibles else 0.0


def ausentismo(res: ResultadoVotos, dimension: str = "bloque") -> list[AusentismoGrupo]:
    """Ausencias sobre el total posible (integrantes × votaciones mostradas), por grupo."""
    filas: dict[str, AusentismoGrupo] = {}
    for vn in res.mostradas:
        for f in por_grupo(vn, dimension, res.alineamientos):
            a = filas.setdefault(f.grupo, AusentismoGrupo(f.grupo, f.integrantes, 0, 0))
            a.integrantes = max(a.integrantes, f.integrantes)
            a.ausencias += f.ausentes
            a.posibles += f.integrantes
    return sorted(filas.values(), key=lambda a: (a.grupo == SIN_IDENTIFICAR, -a.porcentaje, a.grupo))


def generar_votos(cliente: Cliente, fecha: date, opciones: OpcionesVotos, avisar=None, hoy: date | None = None,
                  escribir: bool = True) -> ResultadoVotos:
    res = leer(cliente, fecha, opciones, avisar, hoy)
    if escribir:
        from .informe_votos import escribir_informes
        escribir_informes(res, opciones, avisar or (lambda *a, **k: None))
    return res


__all__ = ["OpcionesVotos", "ResultadoVotos", "VotacionNominal", "Voto", "FilaGrupo", "DIMENSIONES", "leer",
           "por_grupo", "mas_ajustadas", "por_senador", "ausentismo", "generar_votos"]
