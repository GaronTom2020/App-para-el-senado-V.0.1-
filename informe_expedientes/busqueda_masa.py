"""Búsqueda en masa: listados completos del Senado, con filtros, conteos y exportación.

Cuatro búsquedas, todas con el mismo resultado (una tabla, conteos por categoría y archivos Excel, CSV y HTML):

- Reuniones de comisión: todas las comisiones (o una) en un período; las plenarias van señaladas y las de
  asesores se incluyen o no, y se aclara (ver `reuniones_anio`).
- Votaciones: las actas de votación del recinto (listado de www.senado.gob.ar/votaciones/actas).
- Sesiones: el listado de sesiones con su tipo (www.senado.gob.ar/parlamentario/sesiones/busquedaTac).
- Órdenes del día: el listado oficial (www.senado.gob.ar/parlamentario/parlamentaria/ordenDelDia).

Los conteos (por tipo, por resultado, por comisión…) salen de la misma tabla que se ve: lo que se cuenta es lo que se
lista, con los filtros puestos.
"""

from __future__ import annotations

import csv
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import urljoin

from . import __version__, config, reuniones_anio
from .busqueda import separar_palabras
from .cliente import Cliente, ErrorRed
from .paginas import sopa, texto
from .util import fmt_fecha, limpiar, nombre_archivo_seguro, nombre_comision, normalizar, parsear_fecha

REUNIONES, VOTACIONES, SESIONES, ORDENES = ("Reuniones de comisión", "Votaciones", "Sesiones", "Órdenes del día")
BUSQUEDAS = (REUNIONES, VOTACIONES, SESIONES, ORDENES)

URL_SESIONES = config.BASE + "/parlamentario/sesiones/busquedaTac"
URL_ORDENES = config.BASE + "/parlamentario/parlamentaria/ordenDelDia"
URL_ORDENES_RESULTADO = config.BASE + "/parlamentario/parlamentaria/ordenDelDiaResultado"
MAX_PAGINAS_ORDENES = 120

TIPOS_REUNION = ("Comisión", "Plenario", "Asesores")
AMBITOS = ("Unicameral", "Bicameral")
TIPOS_VOTACION = ("EN GENERAL", "EN PARTICULAR", "EN GENERAL Y EN PARTICULAR", "OTRAS")
TIPOS_SESION = ("ORDINARIA", "ESPECIAL", "EXTRAORDINARIA", "INFORMATIVA", "EN MINORÍA", "ASAMBLEA", "PREPARATORIA",
                "FALTA DE QUORUM")


def _nada(*_a, **_k) -> None:
    return None


@dataclass
class Filtros:
    que: str = REUNIONES
    desde: date | None = None
    hasta: date | None = None
    palabras: str = ""
    tipo: str | None = None               # según la búsqueda (ver TIPOS_*; órdenes del día: código «PL»…)
    ambito: str | None = None             # reuniones: Unicameral · Bicameral
    comision_id: int | None = None        # reuniones
    incluir_asesores: bool = True         # reuniones
    numero: str = ""                      # órdenes del día

    def anios(self, hoy: date) -> list[int]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        return list(range(desde.year, max(desde.year, hasta.year) + 1))

    def criterios(self, hoy: date) -> list[tuple[str, str]]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        filas = [("Búsqueda", self.que), ("Período", f"{fmt_fecha(desde)} a {fmt_fecha(hasta)}")]
        if self.palabras.strip():
            filas.append(("Palabras", self.palabras.strip()))
        if self.numero.strip():
            filas.append(("Número", self.numero.strip()))
        if self.tipo:
            filas.append(("Tipo", self.tipo))
        if self.ambito:
            filas.append(("Ámbito", self.ambito))
        if self.comision_id:
            filas.append(("Comisión", nombre_comision(config.COMISIONES.get(self.comision_id, ""))))
        if self.que == REUNIONES:
            filas.append(("Reuniones de asesores", "incluidas" if self.incluir_asesores or self.tipo == "Asesores"
                          else "no incluidas"))
        return filas


@dataclass
class Fila:
    valores: list[str]
    url: str | None = None
    fecha: date | None = None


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

    @property
    def titulo(self) -> str:
        return f"Búsqueda: {self.que}"


def resumen(res: ResultadoMasa) -> str:
    return res.texto


def _contar(valores) -> list[tuple[str, int]]:
    return sorted(Counter(v for v in valores if v).items(), key=lambda x: (-x[1], x[0]))


def _coincide(palabras: str, *textos: str) -> bool:
    """Todas las palabras (sin importar tildes ni mayúsculas) están en alguno de los textos."""
    pals = [normalizar(p) for p in separar_palabras(palabras)]
    if not pals:
        return True
    todo = normalizar(" ".join(textos))
    return all(p in todo for p in pals)


def _en_periodo(f: Filtros, d: date | None, hoy: date) -> bool:
    if d is None:
        return False
    return (f.desde or date(hoy.year, 1, 1)) <= d <= (f.hasta or hoy)


# ===================================================================== reuniones

def buscar_reuniones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    desde, hasta = f.desde or date(hoy.year, 1, 1), f.hasta or hoy
    con_asesores = f.incluir_asesores or f.tipo == "Asesores"
    bruto = reuniones_anio.recopilar(cliente, desde.year, con_asesores, avisar, hoy, desde=desde, hasta=hasta,
                                     comision_id=f.comision_id)
    res = ResultadoMasa(REUNIONES, f.criterios(hoy),
                        ["Fecha", "Ámbito", "Tipo", "Plenaria", "Comisiones", "Reunión"], [0, 1, 2, 4, 5])
    res.advertencias = list(bruto.advertencias)
    elegidas = [r for r in bruto.reuniones
                if (not f.tipo or r.tipo == f.tipo) and (not f.ambito or r.ambito == f.ambito)
                and _coincide(f.palabras, r.titulo, " ".join(r.comisiones))]
    for r in elegidas:
        res.filas.append(Fila([fmt_fecha(r.fecha), r.ambito, r.tipo, "Sí" if r.plenaria else "No",
                               ", ".join(r.comisiones), r.titulo], r.url, r.fecha))
    uni = [r for r in elegidas if not r.bicameral and r.tipo != "Asesores"]
    bi = [r for r in elegidas if r.bicameral and r.tipo != "Asesores"]
    ases = [r for r in elegidas if r.tipo == "Asesores"]
    res.texto = (f"{len(elegidas)} reuniones: {len(uni)} de comisiones unicamerales permanentes (de las cuales "
                 f"{sum(1 for r in uni if r.plenaria)} plenarias de 2 o más comisiones) y {len(bi)} de comisiones "
                 f"bicamerales; {len(ases)} reuniones de asesores"
                 + (" (incluidas)." if con_asesores else " (no incluidas)."))
    por_comision: Counter = Counter()
    plenarias: Counter = Counter()
    for r in elegidas:
        for c in r.comisiones:
            por_comision[c] += 1
            plenarias[c] += r.plenaria
    res.conteos = [("Por tipo", _contar(r.tipo for r in elegidas)),
                   ("Por ámbito", _contar(r.ambito for r in elegidas)),
                   ("Por comisión (reuniones; las conjuntas cuentan en cada comisión)",
                    [(f"{c} — {plenarias[c]} plenarias" if plenarias[c] else c, n)
                     for c, n in sorted(por_comision.items(), key=lambda x: (-x[1], x[0]))]),
                   ("Por mes", _contar(f"{r.fecha:%Y-%m}" for r in elegidas))]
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
                        ["Fecha", "N° de acta", "Tipo", "Resultado", "Título", "Mayoría", "Expedientes"],
                        [0, 1, 2, 3, 4])
    anios = f.anios(hoy)
    avisar("etapa", "Leyendo el listado de votaciones…")
    elegidas = []
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios))
        try:
            filas = indice.filas(cliente, anio, hoy)
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de votaciones de {anio}: {e}")
            continue
        for v in filas:
            if not _en_periodo(f, v.fecha, hoy):
                continue
            if f.tipo and _tipo_votacion(v.tipo) != f.tipo:
                continue
            if not _coincide(f.palabras, v.titulo, " ".join(v.expedientes)):
                continue
            elegidas.append(v)
    indice.guardar()
    avisar("progreso", actual=len(anios), total=len(anios))
    elegidas.sort(key=lambda v: (v.fecha or date.min, v.id))
    for v in elegidas:
        res.filas.append(Fila([fmt_fecha(v.fecha), v.numero_en_sesion, v.tipo.capitalize(),
                               (v.resultado or "").capitalize(), v.titulo, v.mayoria, ", ".join(v.expedientes)],
                              v.url_pdf or v.url_detalle, v.fecha))
    fechas = {v.fecha for v in elegidas}
    res.texto = f"{len(elegidas)} votaciones en {len(fechas)} sesiones con votación."
    res.conteos = [("Por tipo", _contar(_tipo_votacion(v.tipo) for v in elegidas)),
                   ("Por resultado", _contar((v.resultado or "").capitalize() for v in elegidas)),
                   ("Por mayoría requerida", _contar(v.mayoria for v in elegidas)),
                   ("Votaciones por sesión", _contar(fmt_fecha(v.fecha) for v in elegidas))]
    return res


# ====================================================================== sesiones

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


def buscar_sesiones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    res = ResultadoMasa(SESIONES, f.criterios(hoy),
                        ["Fecha", "Tipo", "N° de sesión", "N° de reunión", "Versión taquigráfica", "Diario de sesiones"],
                        [0, 1, 2, 3, 4])
    anios = f.anios(hoy)
    elegidas = []
    avisar("etapa", "Leyendo el listado de sesiones…")
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios))
        cliente.sesion_nueva()
        try:
            cliente.get(URL_SESIONES)
            html = cliente.post(URL_SESIONES, {"busqueda_proyectos[ordenDelDiaPeriodoTac]": str(anio),
                                               "busqueda_proyectos[palabra]": "", "busqueda_proyectos[opcion]": "Y",
                                               "busqueda_proyectos[palabra2]": ""}).texto
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de sesiones de {anio}: {e}")
            continue
        elegidas += [x for x in parsear_sesiones(html) if x["fecha"].year == anio]
    avisar("progreso", actual=len(anios), total=len(anios))
    elegidas = [x for x in elegidas if _en_periodo(f, x["fecha"], hoy)
                and (not f.tipo or normalizar(f.tipo) in normalizar(x["tipo"]))]
    elegidas.sort(key=lambda x: x["fecha"])
    for x in elegidas:
        res.filas.append(Fila([fmt_fecha(x["fecha"]), x["tipo"].capitalize(), x["numero"], x["reunion"],
                               "Sí" if x["vt"] else "No", "Sí" if x["diario"] else "No"],
                              x["vt"] or x["diario"], x["fecha"]))
    res.texto = f"{len(elegidas)} sesiones."
    res.conteos = [("Por tipo", _contar(x["tipo"].capitalize() for x in elegidas)),
                   ("Por mes", _contar(f"{x['fecha']:%Y-%m}" for x in elegidas))]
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
                        ["Orden del día", "Año", "Expedientes", "Tipos de proyecto", "Tipo/orden"], [0, 3, 4, 2])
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
                              x["url"]))
    res.filas.sort(key=lambda r: (-int(r.valores[1]), -int(re.match(r"\d+", r.valores[0]).group())))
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
    """Punto y coma, UTF-8 con BOM (Excel y Power BI lo abren con tildes)."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        w = csv.writer(archivo, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(res.columnas + ["Enlace"])
        for fila in res.filas:
            w.writerow(fila.valores + [fila.url or ""])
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
    columnas = res.columnas + ["Enlace"]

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
        if fila.url:
            c = hoja.cell(row=n, column=len(columnas), value="Abrir")
            c.hyperlink, c.font = fila.url, enlace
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
        cabeza = "".join(f"<th>{e(c)}</th>" for c in res.columnas) + "<th>Enlace</th>"
        cuerpo = "".join("<tr>" + "".join(f"<td>{e(v)}</td>" for v in f.valores)
                         + (f"<td><a href='{e(f.url)}' target='_blank' rel='noopener'>Abrir</a></td>" if f.url
                            else "<td></td>") + "</tr>" for f in res.filas)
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
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_archivo_seguro(f"{res.que} ({res.generado:%Y-%m-%d %H%M%S})")
    escritores = {"xlsx": escribir_xlsx, "csv": escribir_csv, "html": escribir_html}
    for formato in formatos:
        if formato in escritores:
            destino = carpeta / f"{base}.{formato}"
            escritores[formato](res, destino)
            res.archivos[formato] = destino
    return res.archivos


__all__ = ["Filtros", "Fila", "ResultadoMasa", "buscar", "escribir", "resumen", "BUSQUEDAS", "REUNIONES", "VOTACIONES",
           "SESIONES", "ORDENES"]
