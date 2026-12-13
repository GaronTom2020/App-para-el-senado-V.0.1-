"""Calendario de las reuniones de comisión ya convocadas.

Lee la agenda de cada comisión (comisiones/agenda/{id}) y arma una lista de reuniones por día, sin repetir las
plenarias (que figuran en la agenda de cada comisión que participa). No incluye sesiones del recinto: el sitio
no las publica como agenda.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import config
from .cliente import Cancelado, Cliente, ErrorRed
from .comisiones import _RE_DIA, _RE_HORA, _fecha_agenda, nombres_de_comisiones
from .paginas import sopa
from .util import limpiar, nombre_comision, normalizar

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES_TEXTO = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
               "noviembre", "diciembre")
_RE_EXP = re.compile(r"\b(S|CD|PE|OV|JGM|P)\s*-\s*(\d{1,5})\s*/\s*(\d{2,4})\b")


@dataclass
class LineaTemario:
    """Una línea del temario: un título de apartado, o un expediente con su carátula."""
    texto: str
    expediente: str = ""
    titulo: bool = False
    url: str = ""                         # la ficha del expediente, si el temario la enlaza


@dataclass
class ReunionAgenda:
    fecha: date
    hora: str
    comisiones: list[str]
    lugar: str = ""
    asesores: bool = False
    titulo: str = ""
    expedientes: list[str] = field(default_factory=list)
    url: str = ""
    temario: list[LineaTemario] = field(default_factory=list)

    @property
    def comision(self) -> str:
        return " + ".join(self.comisiones)


def _expedientes(lineas: list[str]) -> list[str]:
    texto = " ".join(lineas)
    vistos: list[str] = []
    for m in _RE_EXP.finditer(texto):
        anio = m.group(3)[-2:]
        clave = f"{m.group(1)}-{int(m.group(2))}/{anio}"
        if clave not in vistos:
            vistos.append(clave)
    return vistos


def _hora(linea: str) -> str:
    m = _RE_HORA.match(normalizar(linea))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def _texto_de(nodo) -> str:
    return limpiar(nodo.get_text(" ")) if nodo is not None else ""


def _clave_expediente(texto: str) -> str:
    m = _RE_EXP.search(texto)
    return f"{m.group(1)}-{int(m.group(2))}/{m.group(3)[-2:]}" if m else ""


def _lineas_de_temario(bloque) -> list[LineaTemario]:
    """Los párrafos del temario: los que traen un expediente son ítems; el resto, títulos de apartado."""
    salida: list[LineaTemario] = []
    for p in bloque.find_all(["p", "h1", "h2", "h3", "h4", "li"]):
        if p.find(["p", "li"]) is not None:
            continue                                            # solo las hojas
        texto = limpiar(p.get_text(""))
        if not texto:
            continue
        clave = _clave_expediente(texto)
        if clave:
            enlace = p.find("a", href=True)
            salida.append(LineaTemario(texto, clave, False, (enlace["href"] if enlace else "").strip()))
        else:
            salida.append(LineaTemario(texto, "", True))
    return salida


def _parsear_por_filas(s, url: str, comision: str, hoy: date) -> list[ReunionAgenda]:
    """Lee la estructura real de la página: una fila `agenda-row` por reunión, con su temario oculto."""
    reuniones: list[ReunionAgenda] = []
    fecha: date | None = None
    for nodo in s.find_all(class_=["agenda-date", "agenda-row"]):
        clases = nodo.get("class") or []
        if "agenda-date" in clases:
            m = _RE_DIA.search(normalizar(_texto_de(nodo)))
            fecha = _fecha_agenda(m.group(1), m.group(2), m.group(3), hoy) if m else None
            continue
        if fecha is None:
            continue
        nombre = _texto_de(nodo.find(class_="agenda-commission"))
        hora = _hora(_texto_de(nodo.find(class_="agenda-time")))
        lugar = _texto_de(nodo.find(class_="agenda-place"))
        datos = nodo.find(class_="agenda-temario-data")
        titulo = ""
        lineas: list[LineaTemario] = []
        if datos is not None:
            meta = datos.find(class_="temario-reunion-meta")
            titulo = _texto_de(meta.find(class_="temario-reunion-title")) if meta is not None else ""
            if meta is not None:
                meta.extract()                                  # «Fecha / Hora / Ubicación» no es temario
            lineas = _lineas_de_temario(datos)
        asesores = normalizar(titulo).startswith("REUNION DE ASESORES") or normalizar(nombre).startswith("REUNION DE ASESORES")
        if asesores:
            nombre = nombre_comision(re.sub(r"(?i)^reuni[oó]n de asesores( de)?\s*", "", nombre or titulo)) or comision
        else:
            nombre = nombre_comision(nombre) or comision
        reuniones.append(ReunionAgenda(fecha, hora, [nombre], lugar, asesores, titulo if asesores else "",
                                       _expedientes([l.expediente for l in lineas if l.expediente]), url, lineas))
    return reuniones


def parsear_agenda_completa(html: str, url: str, comision: str, hoy: date) -> list[ReunionAgenda]:
    """Todas las reuniones que muestra la agenda de una comisión (con su temario)."""
    s = sopa(html)
    if s.find(class_="agenda-row") is not None:
        return _parsear_por_filas(s, url, comision, hoy)
    return _parsear_por_texto(html, url, comision, hoy)


def _parsear_por_texto(html: str, url: str, comision: str, hoy: date) -> list[ReunionAgenda]:
    """Respaldo para páginas sin la estructura de filas: se lee el texto corrido."""
    contenido = sopa(html).get_text("\n")
    lineas = [limpiar(x) for x in contenido.split("\n")]
    lineas = [x for x in lineas if x]
    normal = [normalizar(x) for x in lineas]
    # Líneas de fecha: «Martes 20 de octubre». La que sigue a «Fecha:» pertenece a una reunión de asesores.
    fechas: list[tuple[int, date]] = []
    for i, n in enumerate(normal):
        m = _RE_DIA.search(n)
        if m and not n.startswith("FECHA") and not (i and normal[i - 1].startswith("FECHA")):
            f = _fecha_agenda(m.group(1), m.group(2), m.group(3), hoy)
            if f:
                fechas.append((i, f))
    reuniones: list[ReunionAgenda] = []
    for k, (inicio, fecha) in enumerate(fechas):
        fin = fechas[k + 1][0] if k + 1 < len(fechas) else len(lineas)
        # La última sección (órdenes del día, pie) no es parte del temario.
        for j in range(inicio + 1, fin):
            if normal[j] in ("ORDENES DEL DIA", "AGENDA") or normal[j].startswith("HONORABLE SENADO"):
                fin = j
                break
        consumidas: set[int] = set()
        asesores: list[ReunionAgenda] = []
        for j in range(inicio + 1, fin):
            if normal[j].startswith("REUNION DE ASESORES"):
                hora = lugar = ""
                for q in range(j + 1, min(fin, j + 10)):
                    if normal[q].startswith("HORA") and q + 1 < fin:
                        hora = _hora(lineas[q + 1]) or lineas[q + 1]
                    if normal[q].startswith("UBICACION") and q + 1 < fin:
                        lugar = lineas[q + 1]
                    consumidas.add(q)
                consumidas.add(j)
                asesores.append(ReunionAgenda(fecha, hora, [nombre_comision(lineas[j].split(" DE ", 1)[-1]) or comision],
                                              lugar, True, lineas[j], url=url))
        horas = [j for j in range(inicio + 1, fin) if j not in consumidas and _RE_HORA.match(normal[j])]
        for n, j in enumerate(horas):
            limite = (horas[n + 1] - 1) if n + 1 < len(horas) else fin       # la línea de antes de la próxima hora es su comisión
            anterior = lineas[j - 1] if j - 1 > inicio else ""
            nombre = nombre_comision(anterior) if anterior and not _RE_HORA.match(normal[j - 1]) else comision
            lugar = lineas[j + 1] if j + 1 < limite and "TEMARIO" not in normal[j + 1] else ""
            cuerpo = [lineas[q] for q in range(j + 1, limite) if q not in consumidas]
            reuniones.append(ReunionAgenda(fecha, _hora(lineas[j]), [nombre or comision], lugar, False, "",
                                           _expedientes(cuerpo), url))
        reuniones += asesores
    return reuniones


def fusionar(reuniones: list[ReunionAgenda]) -> list[ReunionAgenda]:
    """Una plenaria figura en la agenda de cada comisión que participa: se junta en una sola fila."""
    juntas: dict[tuple, ReunionAgenda] = {}
    for r in reuniones:
        clave = (r.fecha, r.hora, normalizar(r.lugar) or normalizar(r.comision), r.asesores)
        if clave not in juntas:
            juntas[clave] = ReunionAgenda(r.fecha, r.hora, list(r.comisiones), r.lugar, r.asesores, r.titulo,
                                          list(r.expedientes), r.url, list(r.temario))
            continue
        j = juntas[clave]
        j.comisiones += [c for c in r.comisiones if c not in j.comisiones]
        j.expedientes += [e for e in r.expedientes if e not in j.expedientes]
        j.temario += [l for l in r.temario if l not in j.temario]
    return sorted(juntas.values(), key=lambda r: (r.fecha, r.hora, r.comision))


def cargar(cliente: Cliente, hoy: date | None = None, avisar=None, hilos: int = 6) -> tuple[list[ReunionAgenda], list[str]]:
    """Lee la agenda de todas las comisiones. Devuelve (reuniones, comisiones que no se pudieron leer)."""
    hoy = hoy or date.today()
    avisar = avisar or (lambda *a, **k: None)
    comisiones = nombres_de_comisiones()
    fallidas: list[str] = []
    todas: list[ReunionAgenda] = []

    def una(cid: int, nombre: str):
        url = config.URL_AGENDA.format(id=cid)
        r = cliente.get(url, ttl=config.TTL_AGENDA)
        return parsear_agenda_completa(r.texto, url, nombre_comision(nombre), hoy)

    with ThreadPoolExecutor(max_workers=hilos) as ejecutor:
        futuros = {ejecutor.submit(una, cid, n): n for cid, n in comisiones.items()}
        try:
            for hecho, futuro in enumerate(as_completed(futuros), 1):
                try:
                    todas += futuro.result()
                except ErrorRed:
                    fallidas.append(nombre_comision(futuros[futuro]))
                except Cancelado:
                    raise
                except Exception:  # noqa: BLE001 - una comisión mal leída no frena el calendario
                    fallidas.append(nombre_comision(futuros[futuro]))
                avisar("progreso", actual=hecho, total=len(futuros))
        except Cancelado:
            for f in futuros:
                f.cancel()
            raise
    return fusionar(todas), sorted(fallidas)


def lunes_de(d: date) -> date:
    return d - timedelta(days=d.weekday())


def titulo_semana(lunes: date) -> str:
    domingo = lunes + timedelta(days=6)
    if lunes.month == domingo.month:
        return f"{lunes.day} al {domingo.day} de {MESES_TEXTO[domingo.month - 1]} de {domingo.year}"
    return f"{lunes.day} de {MESES_TEXTO[lunes.month - 1]} al {domingo.day} de {MESES_TEXTO[domingo.month - 1]} de {domingo.year}"


def titulo_dia(d: date) -> str:
    return f"{DIAS[d.weekday()].capitalize()} {d.day} de {MESES_TEXTO[d.month - 1]}"


def clave_de(texto: str) -> str:
    """«pe 298/26» no; «PE-298/26» sí: el expediente que nombra el texto, normalizado, o vacío."""
    return _clave_expediente(texto)


def de_la_semana(reuniones: list[ReunionAgenda], lunes: date, comision: str = "", seguidos: set[str] | None = None,
                 solo_seguidos: bool = False, hasta: date | None = None) -> list[ReunionAgenda]:
    """Las reuniones de la semana que empieza en `lunes` (o hasta `hasta`), con el filtro de comisión y de seguimiento."""
    domingo = hasta or lunes + timedelta(days=6)
    clave = normalizar(comision)
    salida = []
    for r in reuniones:
        if not lunes <= r.fecha <= domingo:
            continue
        if clave and not any(clave in normalizar(c) for c in r.comisiones):
            continue
        if solo_seguidos and not (seguidos and set(r.expedientes) & seguidos):
            continue
        salida.append(r)
    return salida


def buscar_en_temarios(reuniones: list[ReunionAgenda], consulta: str) -> list[ReunionAgenda]:
    """Las reuniones cuyo temario (o comisión) contiene el expediente o el texto buscado, de cualquier fecha."""
    clave = normalizar(consulta)
    if not clave:
        return []
    tipo = _clave_expediente(consulta)
    salida = []
    for r in reuniones:
        if tipo:
            ok = tipo in r.expedientes
        else:
            ok = clave in normalizar(r.comision) or any(clave in normalizar(l.texto) for l in r.temario) \
                or any(clave in normalizar(e) for e in r.expedientes)
        if ok:
            salida.append(r)
    return sorted(salida, key=lambda r: (r.fecha, r.hora, r.comision))
