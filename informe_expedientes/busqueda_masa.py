"""Búsqueda en masa: listados completos del Senado, con filtros, conteos y exportación.

Cuatro búsquedas, todas con el mismo resultado (una tabla, conteos por categoría y archivos Excel, CSV, HTML y PDF):

- Reuniones de comisión: todas las comisiones (o una) en un período. Las plenarias van señaladas, las de asesores se
  incluyen o no (y se aclara), las notas repetidas de una misma reunión se juntan en una sola fila y, de cada nota, se
  trae el texto que cuenta la reunión, los expedientes que nombra y los enlaces a la versión taquigráfica y al video.
- Votaciones: las actas de votación del recinto, con el enlace a la versión taquigráfica de la sesión.
- Sesiones: el listado de sesiones con su tipo, la versión taquigráfica y el diario de sesiones.
- Órdenes del día: el listado oficial (www.senado.gob.ar/parlamentario/parlamentaria/ordenDelDia).

Los conteos (por tipo, por resultado, por comisión…) salen de la misma tabla que se ve: lo que se cuenta es lo que se
lista, con los filtros puestos.
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import urljoin

from . import __version__, comisiones, config, reuniones_anio
from .busqueda import separar_palabras
from .cliente import Cancelado, Cliente, ErrorRed
from .paginas import sopa, texto
from .util import (
    fmt_fecha, limpiar, nombre_archivo_seguro, nombre_comision, normalizar, parsear_fecha, sin_acentos,
)

REUNIONES, VOTACIONES, SESIONES, ORDENES = ("Reuniones de comisión", "Votaciones", "Sesiones", "Órdenes del día")
BUSQUEDAS = (REUNIONES, VOTACIONES, SESIONES, ORDENES)

URL_SESIONES = config.BASE + "/parlamentario/sesiones/busquedaTac"
URL_ORDENES = config.BASE + "/parlamentario/parlamentaria/ordenDelDia"
URL_ORDENES_RESULTADO = config.BASE + "/parlamentario/parlamentaria/ordenDelDiaResultado"
MAX_PAGINAS_ORDENES = 120
RE_PLENARIA = re.compile(r"\bPLENARI[AO]S?\b|\bREUNION(?:ES)? CONJUNTAS?\b|\bSE REUNIERON CONJUNTAMENTE\b")
LARGO_TEXTO_CELDA = 600          # lo que entra del texto de la nota en una celda de la tabla (el resto, en «ver texto»)

TIPOS_REUNION = ("Comisión", "Plenario", "Asesores")
AMBITOS = ("Unicameral", "Bicameral")
TIPOS_VOTACION = ("EN GENERAL", "EN PARTICULAR", "EN GENERAL Y EN PARTICULAR", "OTRAS")
RESULTADOS_VOTACION = ("Afirmativo", "Negativo")
TIPOS_SESION = ("ORDINARIA", "ESPECIAL", "EXTRAORDINARIA", "INFORMATIVA", "EN MINORÍA", "ASAMBLEA", "PREPARATORIA",
                "FALTA DE QUORUM")
FORMATOS = ("xlsx", "csv", "html", "pdf")


def _nada(*_a, **_k) -> None:
    return None


@dataclass
class Filtros:
    que: str = REUNIONES
    desde: date | None = None
    hasta: date | None = None
    palabras: str = ""                    # reuniones: en el título, las comisiones y el texto de la nota
    tipo: str | None = None               # según la búsqueda (ver TIPOS_*; órdenes del día: código «PL»…)
    ambito: str | None = None             # reuniones: Unicameral · Bicameral
    comision_id: int | None = None        # reuniones
    incluir_asesores: bool = True         # reuniones
    numero: str = ""                      # órdenes del día
    juntar: bool = True                   # reuniones: una fila por reunión (junta las notas del mismo día y comisión)
    con_texto: bool = True                # reuniones: abre cada nota (texto, expedientes, taquigráfica, video)
    solo_con_vt: bool = False             # reuniones, votaciones y sesiones: solo las que tienen versión taquigráfica
    expediente: str = ""                  # reuniones y votaciones: que nombren ese expediente (S-1234/24)
    resultado: str = ""                   # votaciones: Afirmativo · Negativo
    mas_nuevas_primero: bool = False

    def anios(self, hoy: date) -> list[int]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        return list(range(desde.year, max(desde.year, hasta.year) + 1))

    def criterios(self, hoy: date) -> list[tuple[str, str]]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        filas = [("Búsqueda", self.que), ("Período", f"{fmt_fecha(desde)} a {fmt_fecha(hasta)}")]
        if self.palabras.strip():
            filas.append(("Palabras", self.palabras.strip()
                          + (" (en el título, las comisiones y el texto de la nota)"
                             if self.que == REUNIONES and self.con_texto else "")))
        if self.numero.strip():
            filas.append(("Número", self.numero.strip()))
        if self.expediente.strip():
            filas.append(("Expediente nombrado", self.expediente.strip()))
        if self.tipo:
            filas.append(("Tipo", self.tipo))
        if self.resultado:
            filas.append(("Resultado", self.resultado))
        if self.ambito:
            filas.append(("Ámbito", self.ambito))
        if self.comision_id:
            filas.append(("Comisión", nombre_comision(config.COMISIONES.get(self.comision_id, ""))))
        if self.solo_con_vt:
            filas.append(("Versión taquigráfica", "solo las que la tienen"))
        if self.que == REUNIONES:
            filas.append(("Reuniones de asesores", "incluidas" if self.incluir_asesores or self.tipo == "Asesores"
                          else "no incluidas"))
            filas.append(("Notas de una misma reunión", "juntas en una sola fila" if self.juntar
                          else "una fila por nota"))
            filas.append(("Texto de cada nota", "leído" if self.con_texto else "no leído (solo el listado)"))
        return filas


@dataclass
class Fila:
    valores: list[str]
    url: str | None = None                # el enlace principal (doble clic)
    fecha: date | None = None
    enlaces: dict[str, list[str]] = field(default_factory=dict)    # «Versión taquigráfica» → [urls]
    detalle: str = ""                     # el texto completo (para «ver el texto»)


@dataclass
class ResultadoMasa:
    que: str
    criterios: list[tuple[str, str]]
    columnas: list[str]
    pantalla: list[int]                   # columnas que entran en la lista de la pantalla (hasta 5)
    filas: list[Fila] = field(default_factory=list)
    conteos: list[tuple[str, list[tuple[str, int]]]] = field(default_factory=list)
    texto: str = ""
    advertencias: list[str] = field(default_factory=list)
    generado: datetime = field(default_factory=datetime.now)
    archivos: dict[str, Path] = field(default_factory=dict)
    enlaces: list[str] = field(default_factory=lambda: ["Enlace"])    # columnas de enlaces de los archivos

    @property
    def titulo(self) -> str:
        return f"Búsqueda: {self.que}"


def resumen(res: ResultadoMasa) -> str:
    return res.texto


def _enlaces_de(res: ResultadoMasa, fila: Fila) -> list[list[str]]:
    return [fila.enlaces.get(n) or ([fila.url] if n == "Enlace" and fila.url else []) for n in res.enlaces]


def _contar(valores) -> list[tuple[str, int]]:
    return sorted(Counter(v for v in valores if v).items(), key=lambda x: (-x[1], x[0]))


def _coincide(palabras: str, *textos: str) -> bool:
    """Todas las palabras (sin importar tildes ni mayúsculas) están en alguno de los textos."""
    pals = [normalizar(p) for p in separar_palabras(palabras)]
    if not pals:
        return True
    todo = normalizar(" ".join(textos))
    return all(p in todo for p in pals)


def _nombra(expediente: str, lista: list[str], *textos: str) -> bool:
    """El expediente pedido («s 2239/24», «S-2239/24») está entre los nombrados o en alguno de los textos."""
    m = re.match(r"^\s*([A-Za-z]+)\s*[-. ]?\s*0*(\d+)\s*/\s*(\d{2,4})\s*$", expediente or "")
    if not m:
        return not (expediente or "").strip() or _coincide(expediente, " ".join(lista), *textos)
    clave = f"{m.group(1).upper()}-{int(m.group(2))}/{int(m.group(3)) % 100:02d}"
    return clave in lista or bool(re.search(rf"(?<![A-Za-z]){m.group(1)}\s*-?\s*0*{int(m.group(2))}\s*/\s*"
                                            rf"(?:20)?{int(m.group(3)) % 100:02d}(?!\d)", " ".join(textos), re.I))


def _fragmento(cuerpo: str, palabras: str, ancho: int = LARGO_TEXTO_CELDA) -> str:
    """El comienzo del texto o, si se buscaron palabras, el pasaje donde aparecen."""
    cuerpo = limpiar(cuerpo)
    if len(cuerpo) <= ancho:
        return cuerpo
    pals = [sin_acentos(p).lower() for p in separar_palabras(palabras)]
    plano = sin_acentos(cuerpo).lower()
    if pals and len(plano) == len(cuerpo):
        posiciones = [plano.find(p) for p in pals if plano.find(p) >= 0]
        if posiciones:
            i = max(0, min(posiciones) - ancho // 4)
            if i:
                i = cuerpo.rfind(" ", 0, i) + 1
            corte = cuerpo[i:i + ancho]
            if i + ancho < len(cuerpo):
                corte = corte.rsplit(" ", 1)[0] + "…"
            return ("…" if i else "") + corte
    return cuerpo[:ancho - 1].rsplit(" ", 1)[0] + "…"


def _en_periodo(f: Filtros, d: date | None, hoy: date) -> bool:
    if d is None:
        return False
    return (f.desde or date(hoy.year, 1, 1)) <= d <= (f.hasta or hoy)


def _ordenar(filas: list, f: Filtros, clave) -> list:
    return sorted(filas, key=clave, reverse=f.mas_nuevas_primero)


# ===================================================================== reuniones

@dataclass
class Reunion:
    """Una reunión: una o varias notas del mismo día y comisión."""
    notas: list[reuniones_anio.ReunionAnual]
    leidas: list[comisiones.NotaReunion | None] = field(default_factory=list)

    @property
    def primera(self) -> reuniones_anio.ReunionAnual:
        return self.notas[0]

    @property
    def fecha(self) -> date:
        return self.primera.fecha

    @property
    def tipo(self) -> str:
        if any(n.tipo == "Asesores" for n in self.notas):
            return "Asesores"
        # Además de las comisiones del listado y del título, la nota suele decirlo: «se reunieron en una plenaria…».
        plenaria = any(n.plenaria for n in self.notas) or any(RE_PLENARIA.search(normalizar(t)) for t in self.textos)
        return "Plenario" if plenaria else "Comisión"

    @property
    def comisiones(self) -> list[str]:
        return sorted({c for n in self.notas for c in n.comisiones})

    @property
    def bicameral(self) -> bool:
        return all(n.bicameral for n in self.notas)

    @property
    def titulos(self) -> list[str]:
        return list(dict.fromkeys(limpiar(n.titulo) for n in self.notas if n.titulo))

    @property
    def textos(self) -> list[str]:
        return [n.texto for n in self.leidas if n and n.texto]

    @property
    def expedientes(self) -> list[str]:
        return list(dict.fromkeys(e for n in self.leidas if n for e in n.expedientes))

    @property
    def versiones(self) -> list[str]:
        return list(dict.fromkeys(d.url for n in self.leidas if n for d in n.versiones))

    @property
    def videos(self) -> list[str]:
        return list(dict.fromkeys(v for n in self.leidas if n for v in n.videos))

    @property
    def otros(self) -> list[str]:
        return list(dict.fromkeys(d.url for n in self.leidas if n for d in n.otros))

    @property
    def detalle(self) -> str:
        partes = []
        for nota, leida in zip(self.notas, self.leidas):
            if leida and leida.texto:
                partes.append((f"{limpiar(nota.titulo)}: " if len(self.notas) > 1 else "") + leida.texto)
        return "\n\n".join(partes)


def juntar_notas(notas: list[reuniones_anio.ReunionAnual]) -> list[list[reuniones_anio.ReunionAnual]]:
    """Agrupa las notas de una misma reunión: el mismo día y las mismas comisiones o un subconjunto de las de una
    plenaria (la nota de un dictamen suele figurar solo en una de las comisiones que se reunieron). Las de asesores
    se juntan solo entre sí."""
    grupos: list[list[reuniones_anio.ReunionAnual]] = []
    for nota in sorted(notas, key=lambda n: (n.fecha, -len(n.comisiones), n.nota_id)):
        propias = set(nota.comisiones)
        for g in grupos:
            if g[0].fecha == nota.fecha and (g[0].tipo == "Asesores") == (nota.tipo == "Asesores") \
                    and propias <= set(g[0].comisiones):
                g.append(nota)
                break
        else:
            grupos.append([nota])
    return grupos


def _leer_notas(cliente: Cliente, notas: list[reuniones_anio.ReunionAnual], avisar, hoy: date,
                advertencias: list[str]) -> dict[str, comisiones.NotaReunion | None]:
    """Abre cada nota (en paralelo; el sitio las sirve rápido y lo ya leído queda en caché)."""
    leidas: dict[str, comisiones.NotaReunion | None] = {}
    fallos = 0
    avisar("etapa", f"Leyendo el texto de {len(notas)} notas de reunión…")
    avisar("progreso", actual=0, total=max(1, len(notas)))
    with ThreadPoolExecutor(max_workers=config.HILOS_POR_DEFECTO) as ejecutor:
        futuros = {ejecutor.submit(comisiones.nota_reunion, cliente, n.url, n.fecha, hoy): n for n in notas}
        try:
            for hechas, futuro in enumerate(as_completed(futuros), 1):
                try:
                    leidas[futuros[futuro].nota_id] = futuro.result()
                except ErrorRed:
                    leidas[futuros[futuro].nota_id] = None
                    fallos += 1
                avisar("progreso", actual=hechas, total=len(notas))
        except Cancelado:
            for f in futuros:
                f.cancel()
            raise
    if fallos:
        advertencias.append(f"No se pudieron abrir {fallos} notas de reunión: figuran sin texto ni enlaces.")
    return leidas


def buscar_reuniones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    desde, hasta = f.desde or date(hoy.year, 1, 1), f.hasta or hoy
    con_asesores = f.incluir_asesores or f.tipo == "Asesores"
    bruto = reuniones_anio.recopilar(cliente, desde.year, con_asesores, avisar, hoy, desde=desde, hasta=hasta,
                                     comision_id=f.comision_id)
    res = ResultadoMasa(
        REUNIONES, f.criterios(hoy),
        ["Fecha", "Ámbito", "Tipo", "Plenaria", "Comisiones", "Reunión", "Notas", "Texto", "Expedientes nombrados",
         "Con versión taquigráfica", "Con video"], [0, 2, 5, 7, 4],
        enlaces=["Nota", "Versión taquigráfica", "Video", "Otros archivos"])
    res.advertencias = list(bruto.advertencias)
    previas = [r for r in bruto.reuniones if not f.ambito or r.ambito == f.ambito]
    # Cada nota se lee una vez; con la casilla apagada se lista sin abrirlas (más rápido, sin texto ni taquigráfica).
    leidas = _leer_notas(cliente, previas, avisar, hoy, res.advertencias) if f.con_texto and previas else {}
    grupos = juntar_notas(previas) if f.juntar else [[n] for n in sorted(previas, key=lambda n: (n.fecha, n.nota_id))]
    juntas = [Reunion(g, [leidas.get(n.nota_id) for n in g]) for g in grupos]
    if f.tipo:
        juntas = [r for r in juntas if r.tipo == f.tipo]
    elegidas = []
    for r in juntas:
        if not _coincide(f.palabras, " ".join(r.titulos), " ".join(r.comisiones), " ".join(r.textos)):
            continue
        if f.expediente.strip() and not _nombra(f.expediente, r.expedientes, " ".join(r.titulos), " ".join(r.textos)):
            continue
        if f.solo_con_vt and not r.versiones:
            continue
        elegidas.append(r)
    elegidas = _ordenar(elegidas, f, lambda r: (r.fecha, r.titulos[:1]))
    for r in elegidas:
        titulos = " / ".join(r.titulos)
        fila = Fila(
            [fmt_fecha(r.fecha), "Bicameral" if r.bicameral else "Unicameral", r.tipo,
             "Sí" if r.tipo == "Plenario" else "No", ", ".join(r.comisiones), titulos, str(len(r.notas)),
             _fragmento(" ".join(r.textos), f.palabras) if f.con_texto else "", ", ".join(r.expedientes),
             ("Sí" if r.versiones else "No") if f.con_texto else "—",
             ("Sí" if r.videos else "No") if f.con_texto else "—"],
            r.primera.url, r.fecha,
            {"Nota": [n.url for n in r.notas], "Versión taquigráfica": r.versiones, "Video": r.videos,
             "Otros archivos": r.otros},
            r.detalle)
        res.filas.append(fila)
    uni = [r for r in elegidas if not r.bicameral and r.tipo != "Asesores"]
    bi = [r for r in elegidas if r.bicameral and r.tipo != "Asesores"]
    ases = [r for r in elegidas if r.tipo == "Asesores"]
    notas_total = sum(len(r.notas) for r in elegidas)
    res.texto = (f"{len(elegidas)} reuniones: {len(uni)} de comisiones unicamerales permanentes (de las cuales "
                 f"{sum(1 for r in uni if r.tipo == 'Plenario')} plenarias de 2 o más comisiones) y {len(bi)} de "
                 f"comisiones bicamerales; {len(ases)} reuniones de asesores"
                 + (" (incluidas)." if con_asesores else " (no incluidas).")
                 + (f" Se juntaron {notas_total} notas en {len(elegidas)} reuniones." if f.juntar and
                    notas_total != len(elegidas) else ""))
    if f.con_texto and elegidas:
        res.texto += (f" Con versión taquigráfica: {sum(1 for r in elegidas if r.versiones)}; "
                      f"con video: {sum(1 for r in elegidas if r.videos)}.")
    por_comision: Counter = Counter()
    plenarias: Counter = Counter()
    for r in elegidas:
        for c in r.comisiones:
            por_comision[c] += 1
            plenarias[c] += r.tipo == "Plenario"
    res.conteos = [("Por tipo", _contar(r.tipo for r in elegidas)),
                   ("Por ámbito", _contar("Bicameral" if r.bicameral else "Unicameral" for r in elegidas)),
                   ("Por comisión (reuniones; las conjuntas cuentan en cada comisión)",
                    [(f"{c} — {plenarias[c]} plenarias" if plenarias[c] else c, n)
                     for c, n in sorted(por_comision.items(), key=lambda x: (-x[1], x[0]))]),
                   ("Por mes", _contar(f"{r.fecha:%Y-%m}" for r in elegidas))]
    return res


# ================================================================== sesiones (listado)

def parsear_sesiones(html: str) -> list[dict]:
    s = sopa(html)
    for tabla in s.find_all("table"):
        encabezado = [normalizar(th.get_text(" ")) for th in tabla.find_all("th")]
        if not encabezado or not encabezado[0].startswith("FECHA"):
            continue
        filas = []
        for tr in tabla.find_all("tr"):
            tds = tr.find_all("td", recursive=False)
            if len(tds) < 4:
                continue
            fecha = parsear_fecha(texto(tds[0]).split(" ")[-1])
            if fecha is None:
                continue
            enlaces = [urljoin(config.BASE, a["href"]) for td in tds[4:] for a in td.find_all("a", href=True)]
            filas.append({"fecha": fecha, "tipo": texto(tds[1]), "numero": texto(tds[2]), "reunion": texto(tds[3]),
                          "vt": next((u for u in enlaces if "downloadTac" in u), None),
                          "diario": next((u for u in enlaces if "descargarDiario" in u), None)})
        return filas
    return []


def _sesiones_del_anio(cliente: Cliente, anio: int) -> list[dict]:
    cliente.sesion_nueva()
    cliente.get(URL_SESIONES)
    html = cliente.post(URL_SESIONES, {"busqueda_proyectos[ordenDelDiaPeriodoTac]": str(anio),
                                       "busqueda_proyectos[palabra]": "", "busqueda_proyectos[opcion]": "Y",
                                       "busqueda_proyectos[palabra2]": ""}).texto
    return [x for x in parsear_sesiones(html) if x["fecha"].year == anio]


def buscar_sesiones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    res = ResultadoMasa(SESIONES, f.criterios(hoy),
                        ["Fecha", "Tipo", "N° de sesión", "N° de reunión", "Con versión taquigráfica", "Con diario de sesiones"],
                        [0, 1, 2, 3, 4], enlaces=["Versión taquigráfica", "Diario de sesiones"])
    anios = f.anios(hoy)
    elegidas = []
    avisar("etapa", "Leyendo el listado de sesiones…")
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios))
        try:
            elegidas += _sesiones_del_anio(cliente, anio)
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de sesiones de {anio}: {e}")
    avisar("progreso", actual=len(anios), total=len(anios))
    elegidas = [x for x in elegidas if _en_periodo(f, x["fecha"], hoy)
                and (not f.tipo or normalizar(f.tipo) in normalizar(x["tipo"])) and (not f.solo_con_vt or x["vt"])]
    elegidas = _ordenar(elegidas, f, lambda x: x["fecha"])
    for x in elegidas:
        res.filas.append(Fila([fmt_fecha(x["fecha"]), x["tipo"].capitalize(), x["numero"], x["reunion"],
                               "Sí" if x["vt"] else "No", "Sí" if x["diario"] else "No"],
                              x["vt"] or x["diario"], x["fecha"],
                              {"Versión taquigráfica": [x["vt"]] if x["vt"] else [],
                               "Diario de sesiones": [x["diario"]] if x["diario"] else []}))
    res.texto = f"{len(elegidas)} sesiones; con versión taquigráfica: {sum(1 for x in elegidas if x['vt'])}."
    res.conteos = [("Por tipo", _contar(x["tipo"].capitalize() for x in elegidas)),
                   ("Por mes", _contar(f"{x['fecha']:%Y-%m}" for x in elegidas))]
    return res


# ==================================================================== votaciones

def _tipo_votacion(tipo: str) -> str:
    n = normalizar(tipo)
    return n if n in TIPOS_VOTACION[:3] else "OTRAS"


def buscar_votaciones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    from .votaciones import Indice

    hoy = hoy or date.today()
    indice = Indice.para(cliente)
    res = ResultadoMasa(VOTACIONES, f.criterios(hoy),
                        ["Fecha", "N° de acta", "Tipo", "Resultado", "Título", "Mayoría", "Expedientes",
                         "Con versión taquigráfica"], [0, 1, 2, 3, 4], enlaces=["Acta", "Versión taquigráfica"])
    anios = f.anios(hoy)
    avisar("etapa", "Leyendo el listado de votaciones…")
    elegidas = []
    vt_por_fecha: dict[date, str] = {}
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios) * 2)
        try:
            filas = indice.filas(cliente, anio, hoy)
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de votaciones de {anio}: {e}")
            continue
        try:
            vt_por_fecha.update({x["fecha"]: x["vt"] for x in _sesiones_del_anio(cliente, anio) if x["vt"]})
        except ErrorRed as e:
            res.advertencias.append(f"No se pudieron leer las versiones taquigráficas de {anio}: {e}")
        for v in filas:
            if not _en_periodo(f, v.fecha, hoy):
                continue
            if f.tipo and _tipo_votacion(v.tipo) != f.tipo:
                continue
            if f.resultado and normalizar(v.resultado or "") != normalizar(f.resultado):
                continue
            if not _coincide(f.palabras, v.titulo, " ".join(v.expedientes)):
                continue
            if f.expediente.strip() and not _nombra(f.expediente, v.expedientes, v.titulo):
                continue
            if f.solo_con_vt and v.fecha not in vt_por_fecha:
                continue
            elegidas.append(v)
    indice.guardar()
    avisar("progreso", actual=len(anios) * 2, total=len(anios) * 2)
    elegidas = _ordenar(elegidas, f, lambda v: (v.fecha or date.min, v.id))
    for v in elegidas:
        vt = vt_por_fecha.get(v.fecha)
        acta = v.url_pdf or v.url_detalle
        res.filas.append(Fila([fmt_fecha(v.fecha), v.numero_en_sesion, v.tipo.capitalize(),
                               (v.resultado or "").capitalize(), v.titulo, v.mayoria, ", ".join(v.expedientes),
                               "Sí" if vt else "No"],
                              acta, v.fecha, {"Acta": [acta] if acta else [], "Versión taquigráfica": [vt] if vt else []}))
    fechas = {v.fecha for v in elegidas}
    res.texto = f"{len(elegidas)} votaciones en {len(fechas)} sesiones con votación."
    res.conteos = [("Por tipo", _contar(_tipo_votacion(v.tipo) for v in elegidas)),
                   ("Por resultado", _contar((v.resultado or "").capitalize() for v in elegidas)),
                   ("Por mayoría requerida", _contar(v.mayoria for v in elegidas)),
                   ("Votaciones por sesión", _contar(fmt_fecha(v.fecha) for v in elegidas))]
    return res


# ================================================================ órdenes del día

_RE_TOTAL = re.compile(r"Cantidad total de registros:\s*(\d+)")


def parsear_ordenes(html: str) -> tuple[list[dict], int]:
    """(filas de la página, total de registros del resultado)."""
    m = _RE_TOTAL.search(html)
    total = int(m.group(1)) if m else 0
    s = sopa(html)
    filas = []
    for tabla in s.find_all("table"):
        encabezado = [normalizar(th.get_text(" ")) for th in tabla.find_all("th")]
        if not encabezado or not encabezado[0].startswith("ORDEN DEL DIA"):
            continue
        for tr in tabla.find_all("tr"):
            tds = tr.find_all("td", recursive=False)
            if len(tds) < 4:
                continue
            od = limpiar(texto(tds[0]))
            numero = re.match(r"(\d+)\s*/\s*(\d{4})", od)
            if not numero:
                continue
            descarga = next((urljoin(config.BASE, a["href"]) for a in tds[3].find_all("a", href=True)), None)
            filas.append({"od": od, "numero": int(numero.group(1)), "anio": int(numero.group(2)),
                          "expedientes": [limpiar(a.get_text(" ")) for a in tds[1].find_all("a")],
                          "orden": limpiar(texto(tds[2])), "url": descarga})
        break
    return filas, total


def buscar_ordenes(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    res = ResultadoMasa(ORDENES, f.criterios(hoy),
                        ["Orden del día", "Año", "Expedientes", "Tipos de proyecto", "Tipo/orden"], [0, 3, 4, 2],
                        enlaces=["Orden del día (PDF)"])
    palabras = " ".join(separar_palabras(f.palabras))
    filas_sitio: list[dict] = []
    anios = f.anios(hoy)
    for i, anio in enumerate(anios):
        cliente.sesion_nueva()
        try:
            cliente.get(URL_ORDENES)
            datos = {"busqueda_orden[ordenDelDiaNumero]": f.numero.strip(), "busqueda_orden[ordenDelDiaPeriodo]": str(anio),
                     "busqueda_orden[palabra]": palabras, "tipoExpedientes": f.tipo or ""}
            filas, total = parsear_ordenes(cliente.post(URL_ORDENES_RESULTADO, datos).texto)
            filas_sitio += filas
            por_pagina = max(1, len(filas))
            paginas = min(MAX_PAGINAS_ORDENES, math.ceil(total / por_pagina)) if filas else 0
            avisar("etapa", f"Órdenes del día de {anio}: {total} registros…")
            for n in range(2, paginas + 1):
                avisar("progreso", actual=i * 100 + n * 100 // max(1, paginas), total=len(anios) * 100)
                mas, _ = parsear_ordenes(cliente.get(f"{URL_ORDENES_RESULTADO}?page={n}").texto)
                if not mas:
                    break
                filas_sitio += mas
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de órdenes del día de {anio}: {e}")
    avisar("progreso", actual=len(anios), total=len(anios))
    vistas = set()
    for x in filas_sitio:
        clave = (x["od"], tuple(x["expedientes"]), x["orden"])
        if clave in vistas:
            continue
        vistas.add(clave)
        tipos = list(dict.fromkeys(e.rsplit("-", 1)[-1] for e in x["expedientes"] if "-" in e))
        res.filas.append(Fila([x["od"], str(x["anio"]), ", ".join(x["expedientes"]), ", ".join(tipos), x["orden"]],
                              x["url"], None, {"Orden del día (PDF)": [x["url"]] if x["url"] else []}))
    res.filas.sort(key=lambda r: (int(r.valores[1]), int(re.match(r"\d+", r.valores[0]).group())),
                   reverse=f.mas_nuevas_primero)
    distintas = {r.valores[0].split(" ")[0] for r in res.filas}
    res.texto = f"{len(res.filas)} registros de {len(distintas)} órdenes del día."
    tipos_exp = Counter(t for r in res.filas for t in r.valores[3].split(", ") if t)
    res.conteos = [("Por tipo de proyecto (expedientes)",
                    [(f"{t} — {config.TIPOS.get(t, t)}", n) for t, n in sorted(tipos_exp.items(), key=lambda x: (-x[1], x[0]))]),
                   ("Por tipo de orden", _contar(r.valores[4] for r in res.filas)),
                   ("Por año", _contar(r.valores[1] for r in res.filas))]
    return res


def buscar(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    motor = {REUNIONES: buscar_reuniones, VOTACIONES: buscar_votaciones, SESIONES: buscar_sesiones,
             ORDENES: buscar_ordenes}[f.que]
    return motor(cliente, f, avisar, hoy)


# =================================================================== escritura

def escribir_csv(res: ResultadoMasa, destino: Path) -> Path:
    """Punto y coma, UTF-8 con BOM (Excel y Power BI lo abren con tildes). El texto de cada reunión va entero."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        w = csv.writer(archivo, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(res.columnas + res.enlaces)
        col_texto = res.columnas.index("Texto") if "Texto" in res.columnas else None
        for fila in res.filas:
            valores = list(fila.valores)
            if col_texto is not None and fila.detalle:
                valores[col_texto] = fila.detalle
            w.writerow(valores + [" | ".join(u) for u in _enlaces_de(res, fila)])
    return Path(destino)


def escribir_xlsx(res: ResultadoMasa, destino: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    normal = Font(name="Calibri", size=10)
    titulo = Font(name="Georgia", size=15, bold=True, color="1A1A1A")
    blanco = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    enlace = Font(name="Calibri", size=10, color="1F3A5F", underline="single")
    relleno = PatternFill("solid", fgColor="1F3A5F")
    arriba = Alignment(vertical="top", wrap_text=True)
    columnas = res.columnas + res.enlaces

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resultados"
    for fila, valor, fuente in ((1, "HONORABLE SENADO DE LA NACIÓN", titulo),
                                (2, res.titulo, Font(name="Georgia", size=11, italic=True)),
                                (3, res.texto, normal)):
        hoja.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=len(columnas))
        hoja.cell(row=fila, column=1, value=valor).font = fuente
        hoja.cell(row=fila, column=1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    hoja.row_dimensions[3].height = 32
    for i, nombre in enumerate(columnas, 1):
        c = hoja.cell(row=4, column=i, value=nombre)
        c.font, c.fill = blanco, relleno
        ancho = max([len(nombre)] + [min(60, len(f.valores[i - 1])) for f in res.filas[:200] if i <= len(f.valores)])
        hoja.column_dimensions[get_column_letter(i)].width = max(10, min(70, ancho + 2))
    for n, fila in enumerate(res.filas, 5):
        for i, v in enumerate(fila.valores, 1):
            c = hoja.cell(row=n, column=i, value=fila.fecha if (i == 1 and fila.fecha) else v)
            c.font, c.alignment = normal, arriba
            if i == 1 and fila.fecha:
                c.number_format = "DD/MM/YYYY"
        for j, urls in enumerate(_enlaces_de(res, fila), len(res.columnas) + 1):
            if urls:
                c = hoja.cell(row=n, column=j, value="Abrir" if len(urls) == 1 else f"Abrir (1 de {len(urls)})")
                c.hyperlink, c.font = urls[0], enlace
    hoja.freeze_panes = "A5"
    hoja.auto_filter.ref = f"A4:{get_column_letter(len(columnas))}{max(len(res.filas) + 4, 4)}"

    otra = libro.create_sheet("Conteos")
    fila = 1
    otra.column_dimensions["A"].width = 70
    otra.column_dimensions["B"].width = 12
    for rotulo, pares in res.conteos:
        for i, nombre in enumerate((rotulo, "Cantidad"), 1):
            c = otra.cell(row=fila, column=i, value=nombre)
            c.font, c.fill = blanco, relleno
        fila += 1
        for categoria, n in pares:
            otra.cell(row=fila, column=1, value=categoria).font = normal
            otra.cell(row=fila, column=2, value=n).font = normal
            fila += 1
        fila += 1
    libro.save(str(destino))
    return Path(destino)


def generar_html(res: ResultadoMasa) -> str:
    from .informe_html import membrete_html, pagina

    def e(t) -> str:
        return escape(str(t if t is not None else ""), quote=True)

    partes = [membrete_html(res.titulo, f"Informe del {res.generado:%d/%m/%Y, %H:%M} h"),
              f'<h1 class="numero" style="font-size:40px">{e(res.que)}</h1>',
              f'<p class="extracto">{e(res.texto)}</p>',
              "<p class='secundario'>" + e("; ".join(f"{k}: {v}" for k, v in res.criterios)) + "</p>"]
    for aviso in res.advertencias:
        partes.append(f'<p class="secundario">{e(aviso)}</p>')
    for rotulo, pares in res.conteos:
        filas = "".join(f"<tr><td>{e(c)}</td><td>{n}</td></tr>" for c, n in pares)
        partes.append(f"<h2>{e(rotulo)}</h2><div class='tabla'><table><thead><tr><th>Categoría</th><th>Cantidad</th>"
                      f"</tr></thead><tbody>{filas}</tbody></table></div>")
    if res.filas:
        cabeza = "".join(f"<th>{e(c)}</th>" for c in res.columnas) + "".join(f"<th>{e(n)}</th>" for n in res.enlaces)
        cuerpo = ""
        for f in res.filas:
            celdas = "".join(f"<td>{e(v)}</td>" for v in f.valores)
            for urls in _enlaces_de(res, f):
                celdas += "<td>" + " ".join(f"<a href='{e(u)}' target='_blank' rel='noopener'>"
                                            f"{'Abrir' if len(urls) == 1 else k}</a>"
                                            for k, u in enumerate(urls, 1)) + "</td>"
            cuerpo += f"<tr>{celdas}</tr>"
        partes.append(f"<h2>Resultados ({len(res.filas)})</h2><div class='tabla'><table><thead><tr>{cabeza}</tr>"
                      f"</thead><tbody>{cuerpo}</tbody></table></div>")
    else:
        partes.append('<p class="vacio">No hay resultados para mostrar.</p>')
    partes.append("<footer><p>Búsqueda armada con los listados públicos del sitio del H. Senado de la Nación. "
                  f"Sistema de Información Parlamentaria, versión {e(__version__)}.</p></footer>")
    return pagina(f"{res.titulo} — H. Senado de la Nación", "".join(partes))


def escribir_html(res: ResultadoMasa, destino: Path) -> Path:
    Path(destino).write_text(generar_html(res), encoding="utf-8")
    return Path(destino)


def escribir(res: ResultadoMasa, carpeta: Path, formatos=("xlsx", "csv", "html")) -> dict[str, Path]:
    from .pdf import ErrorPDF, desde_html

    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_archivo_seguro(f"{res.que} ({res.generado:%Y-%m-%d %H%M%S})")
    escritores = {"xlsx": escribir_xlsx, "csv": escribir_csv, "html": escribir_html,
                  "pdf": desde_html(escribir_html)}
    for formato in formatos:
        if formato in escritores:
            destino = carpeta / f"{base}.{formato}"
            try:
                escritores[formato](res, destino)
            except ErrorPDF as error:
                res.advertencias.append(f"No se guardó el PDF: {error}")
                continue
            res.archivos[formato] = destino
    return res.archivos


__all__ = ["Filtros", "Fila", "ResultadoMasa", "buscar", "escribir", "resumen", "juntar_notas", "BUSQUEDAS",
           "REUNIONES", "VOTACIONES", "SESIONES", "ORDENES", "FORMATOS"]
