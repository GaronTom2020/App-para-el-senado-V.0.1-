"""Todas las reuniones de comisión de un año, con las plenarias señaladas.

A diferencia de `comisiones.buscar_reuniones` (que busca las reuniones de UN expediente), acá se recorre el
listado de reuniones de TODAS las comisiones del Senado (comisiones/info/{id}) y se arma una sola tabla:

- Las reuniones conjuntas aparecen en el listado de cada comisión que participa: se unen por el número de
  nota y quedan con todas sus comisiones.
- Es «Plenario» la reunión con más de una comisión o cuyo título dice «plenario» o «conjunta»
  (el mismo criterio que usa la búsqueda por expediente). Las de asesores se marcan «Asesores» y se pueden
  incluir o no: el informe siempre aclara cuál fue la elección.
- Solo se lee el listado de cada comisión (título, fecha y enlace de la nota): no se abre cada nota.
"""

from __future__ import annotations

import csv
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape
from pathlib import Path

from . import __version__, config
from .cliente import Cancelado, Cliente, ErrorRed
from .comisiones import (
    SECCIONES_REUNION, actualizar_mapa_comisiones, listar_reuniones, nombres_de_comisiones, _tipo_reunion,
)
from .nota_metodo import nota
from .util import fmt_fecha, nombre_archivo_seguro, nombre_comision, normalizar

TIPOS = ("Comisión", "Plenario", "Asesores")


def _nada(*_a, **_k) -> None:
    return None


@dataclass
class ReunionAnual:
    nota_id: str
    url: str
    titulo: str
    fecha: date
    comisiones: list[str]
    tipo: str                         # Comisión · Plenario · Asesores
    bicameral: bool = False           # todas sus comisiones son bicamerales

    @property
    def plenaria(self) -> bool:
        return self.tipo == "Plenario"

    @property
    def ambito(self) -> str:
        return "Bicameral" if self.bicameral else "Unicameral"


@dataclass
class ResultadoReuniones:
    anio: int
    desde: date
    hasta: date
    incluye_asesores: bool
    reuniones: list[ReunionAnual] = field(default_factory=list)
    comisiones_revisadas: int = 0
    sin_pagina: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)
    generado: datetime = field(default_factory=datetime.now)
    archivos: dict[str, Path] = field(default_factory=dict)

    @property
    def titulo(self) -> str:
        return f"Reuniones de comisión {self.anio}"

    def cantidad(self, tipo: str) -> int:
        return sum(1 for r in self.reuniones if r.tipo == tipo)

    @property
    def unicamerales(self) -> list[ReunionAnual]:
        """Como en el informe de gestión: sin asesores, comisiones unicamerales permanentes."""
        return [r for r in self.reuniones if not r.bicameral and r.tipo != "Asesores"]

    @property
    def bicamerales(self) -> list[ReunionAnual]:
        return [r for r in self.reuniones if r.bicameral and r.tipo != "Asesores"]


def resumen(res: ResultadoReuniones) -> str:
    uni, bi = res.unicamerales, res.bicamerales
    plen = sum(1 for r in uni if r.plenaria)
    texto = (f"{len(res.reuniones)} reuniones del {fmt_fecha(res.desde)} al {fmt_fecha(res.hasta)}: "
             f"{len(uni)} de comisiones unicamerales permanentes (de las cuales {plen} plenarias de 2 o más "
             f"comisiones) y {len(bi)} de comisiones bicamerales")
    if res.incluye_asesores:
        texto += f"; además, {res.cantidad('Asesores')} reuniones de asesores (incluidas en la lista)"
    else:
        texto += "; sin las reuniones de asesores"
    return texto + f". Se revisaron {res.comisiones_revisadas} comisiones."


def _es_bicameral(nombre: str) -> bool:
    return normalizar(nombre).startswith("BICAMERAL")


def recopilar(cliente: Cliente, anio: int, incluir_asesores: bool = True, avisar=None, hoy: date | None = None,
              max_hilos: int = config.HILOS_POR_DEFECTO, desde: date | None = None, hasta: date | None = None,
              comision_id: int | None = None) -> ResultadoReuniones:
    """Reuniones de todas las comisiones (o de una) entre `desde` y `hasta` (por defecto, el año entero)."""
    avisar = avisar or _nada
    hoy = hoy or date.today()
    desde = desde or date(anio, 1, 1)
    hasta = hasta or (min(date(anio, 12, 31), hoy) if anio == hoy.year else date(anio, 12, 31))
    res = ResultadoReuniones(anio, desde, hasta, incluir_asesores)

    avisar("etapa", "Leyendo la lista de comisiones del Senado…")
    try:
        actualizar_mapa_comisiones(cliente.get(config.URL_BUSCADOR, ttl=config.TTL_FICHA).texto)
    except ErrorRed as e:
        avisar("advertencia", f"No se pudo actualizar la lista de comisiones; se usa la guardada en el programa: {e}")

    comisiones = nombres_de_comisiones()
    if comision_id:
        comisiones = {i: n for i, n in comisiones.items() if i == comision_id}
    entradas: dict[str, tuple] = {}            # nota_id → (entrada, {comisiones})
    bloqueo = threading.Lock()
    avisar("etapa", f"Revisando el listado de reuniones de {len(comisiones)} comisiones…")
    avisar("progreso", actual=0, total=max(1, len(comisiones)))

    def leer(cid: int, nombre: str):
        return cid, nombre, listar_reuniones(cliente, cid, desde, avisar)

    with ThreadPoolExecutor(max_workers=max(1, max_hilos)) as ejecutor:
        futuros = {ejecutor.submit(leer, cid, nombre): nombre for cid, nombre in comisiones.items()}
        try:
            for hechos, futuro in enumerate(as_completed(futuros), 1):
                nombre = futuros[futuro]
                try:
                    _cid, _n, lista = futuro.result()
                except ErrorRed as e:
                    res.sin_pagina.append(nombre_comision(nombre))
                    avisar("advertencia", f"No se pudo leer la comisión {nombre_comision(nombre)}: {e}")
                else:
                    res.comisiones_revisadas += 1
                    with bloqueo:
                        for e in lista:
                            previa = entradas.get(e.nota_id)
                            if previa:
                                previa[1].add(nombre)
                            else:
                                entradas[e.nota_id] = (e, {nombre})
                avisar("progreso", actual=hechos, total=len(comisiones))
        except Cancelado:
            for f in futuros:
                f.cancel()
            raise

    sin_fecha = 0
    for e, noms in entradas.values():
        if e.seccion and e.seccion not in SECCIONES_REUNION:
            continue
        if e.fecha is None:
            sin_fecha += 1
            continue
        if not desde <= e.fecha <= hasta:
            continue
        tipo = _tipo_reunion(e.titulo, e.seccion, noms)
        if tipo != "Asesores" and e.seccion == "REUNIONES VARIAS" and "ASESOR" in normalizar(e.titulo):
            tipo = "Asesores"
        if tipo == "Asesores" and not incluir_asesores:
            continue
        res.reuniones.append(ReunionAnual(e.nota_id, e.url, e.titulo, e.fecha,
                                          sorted(nombre_comision(n) for n in noms), tipo,
                                          all(_es_bicameral(n) for n in noms)))
    if sin_fecha:
        res.advertencias.append(f"{sin_fecha} notas del listado no traen fecha y no se incluyeron.")
    if res.sin_pagina:
        res.advertencias.append("No se pudo leer: " + ", ".join(sorted(res.sin_pagina)) + ".")
    res.reuniones.sort(key=lambda r: (r.fecha, r.titulo))
    avisar("log", resumen(res))
    return res


def por_comision(res: ResultadoReuniones) -> list[tuple[str, int, int]]:
    """[(comisión, reuniones, de ellas plenarias)] — una reunión conjunta cuenta en cada comisión que participa."""
    cuenta: dict[str, list[int]] = {}
    for r in res.reuniones:
        for c in r.comisiones:
            k = cuenta.setdefault(c, [0, 0])
            k[0] += 1
            k[1] += r.plenaria
    return sorted(((c, a, b) for c, (a, b) in cuenta.items()), key=lambda x: (-x[1], x[0]))


# ================================================================= escritura

COLUMNAS = ["Fecha", "Ámbito", "Tipo", "Plenaria", "Comisiones", "Reunión", "Nota"]


def _aclaracion(res: ResultadoReuniones) -> str:
    return ("Incluye las reuniones de asesores (marcadas «Asesores»)." if res.incluye_asesores
            else "No incluye las reuniones de asesores.")


def escribir_csv(res: ResultadoReuniones, destino: Path) -> Path:
    """Punto y coma, UTF-8 con BOM (Excel y Power BI lo abren con tildes) y fechas dd/mm/aaaa."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        w = csv.writer(archivo, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(COLUMNAS)
        for r in res.reuniones:
            w.writerow([fmt_fecha(r.fecha, ""), r.ambito, r.tipo, "Sí" if r.plenaria else "No", " / ".join(r.comisiones),
                        r.titulo, r.url])
    return Path(destino)


def escribir_xlsx(res: ResultadoReuniones, destino: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    normal = Font(name="Calibri", size=10)
    titulo = Font(name="Georgia", size=15, bold=True, color="1A1A1A")
    blanco = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    enlace = Font(name="Calibri", size=10, color="1F3A5F", underline="single")
    relleno = PatternFill("solid", fgColor="1F3A5F")
    plenaria = PatternFill("solid", fgColor="E6EEF9")
    arriba = Alignment(vertical="top", wrap_text=True)

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Reuniones"
    for fila, texto, fuente in ((1, "HONORABLE SENADO DE LA NACIÓN", titulo),
                                (2, f"{res.titulo} (del {fmt_fecha(res.desde)} al {fmt_fecha(res.hasta)})",
                                 Font(name="Georgia", size=11, italic=True)),
                                (3, resumen(res) + " " + _aclaracion(res), normal)):
        hoja.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=len(COLUMNAS))
        hoja.cell(row=fila, column=1, value=texto).font = fuente
        hoja.cell(row=fila, column=1).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    hoja.row_dimensions[3].height = 32
    for i, (nombre, ancho) in enumerate(zip(COLUMNAS, [12, 12, 12, 10, 44, 70, 12]), 1):
        c = hoja.cell(row=4, column=i, value=nombre)
        c.font, c.fill = blanco, relleno
        hoja.column_dimensions[get_column_letter(i)].width = ancho
    for fila, r in enumerate(res.reuniones, 5):
        for i, v in enumerate([r.fecha, r.ambito, r.tipo, "Sí" if r.plenaria else "No", " / ".join(r.comisiones), r.titulo,
                               "Ver nota"], 1):
            c = hoja.cell(row=fila, column=i, value=v)
            c.font, c.alignment = normal, arriba
            if r.plenaria:
                c.fill = plenaria
        hoja.cell(row=fila, column=1).number_format = "DD/MM/YYYY"
        c = hoja.cell(row=fila, column=7)
        c.hyperlink, c.font = r.url, enlace
    hoja.freeze_panes = "A5"
    hoja.auto_filter.ref = f"A4:{get_column_letter(len(COLUMNAS))}{max(len(res.reuniones) + 4, 4)}"

    otra = libro.create_sheet("Por comisión")
    for i, (nombre, ancho) in enumerate(zip(["Comisión", "Reuniones", "De ellas, plenarias"], [60, 12, 20]), 1):
        c = otra.cell(row=1, column=i, value=nombre)
        c.font, c.fill = blanco, relleno
        otra.column_dimensions[get_column_letter(i)].width = ancho
    for fila, datos in enumerate(por_comision(res), 2):
        for i, v in enumerate(datos, 1):
            otra.cell(row=fila, column=i, value=v).font = normal
    otra.freeze_panes = "A2"
    libro.save(str(destino))
    return Path(destino)


def generar_html(res: ResultadoReuniones) -> str:
    from .informe_html import membrete_html, pagina

    def e(t) -> str:
        return escape(str(t or ""), quote=True)

    filas = "".join(
        f"<tr><td class='fecha'>{e(fmt_fecha(r.fecha))}</td><td>{e(r.ambito)}</td><td>{e(r.tipo)}</td>"
        f"<td>{e(', '.join(r.comisiones))}</td>"
        f"<td><a href='{e(r.url)}' target='_blank' rel='noopener'>{e(r.titulo)}</a></td></tr>" for r in res.reuniones)
    partes = [membrete_html(res.titulo, f"Informe del {res.generado:%d/%m/%Y, %H:%M} h"),
              f'<h1 class="numero" style="font-size:40px">{e(res.titulo)}</h1>',
              f'<p class="extracto">{e(resumen(res))} {e(_aclaracion(res))}</p>']
    for aviso in res.advertencias:
        partes.append(f'<p class="secundario">{e(aviso)}</p>')
    if res.reuniones:
        partes.append(f"<h2>Reuniones ({len(res.reuniones)})</h2><div class='tabla'><table><thead><tr><th>Fecha</th>"
                      f"<th>Ámbito</th><th>Tipo</th><th>Comisiones</th><th>Reunión</th></tr></thead><tbody>{filas}</tbody></table></div>")
        total = "".join(f"<tr><td>{e(c)}</td><td>{a}</td><td>{b}</td></tr>" for c, a, b in por_comision(res))
        partes.append("<h2>Por comisión</h2><div class='tabla'><table><thead><tr><th>Comisión</th><th>Reuniones</th>"
                      f"<th>Plenarias</th></tr></thead><tbody>{total}</tbody></table></div>")
    else:
        partes.append('<p class="vacio">No hay reuniones para mostrar.</p>')
    partes.append("<footer><p>Informe armado con el listado de reuniones de cada comisión del sitio del H. Senado de "
                  "la Nación. Una reunión es «Plenario» si participa más de una comisión o su título lo dice. "
                  f"Sistema de Información Parlamentaria, versión {e(__version__)}.</p><p class='nota'>{e(nota('reuniones'))}</p></footer>")
    return pagina(f"{res.titulo} — H. Senado de la Nación", "".join(partes))


def escribir_html(res: ResultadoReuniones, destino: Path) -> Path:
    Path(destino).write_text(generar_html(res), encoding="utf-8")
    return Path(destino)


def escribir(res: ResultadoReuniones, carpeta: Path, formatos=("xlsx", "csv", "html")) -> dict[str, Path]:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_archivo_seguro(f"Reuniones de comisión {res.anio} ({res.generado:%Y-%m-%d %H%M})")
    escritores = {"xlsx": escribir_xlsx, "csv": escribir_csv, "html": escribir_html}
    for formato in formatos:
        if formato in escritores:
            destino = carpeta / f"{base}.{formato}"
            escritores[formato](res, destino)
            res.archivos[formato] = destino
    return res.archivos


__all__ = ["ReunionAnual", "ResultadoReuniones", "recopilar", "resumen", "por_comision", "escribir", "TIPOS"]
