"""Informe de votaciones de una sesión: una vista de tabla, sobria, por oficialismo y oposición, bloque, provincia…

Dos presentaciones de los mismos datos:
- Excel, para trabajar: una hoja por vista (filas = grupos de senadores, columnas = votaciones) y la hoja
  «Senadores» con el voto de cada uno. La clasificación en oficialismo, simpatizante y oposición se define en la hoja
  «Alineamientos» (por bloque) y en la columna «Ajuste manual» de «Senadores» (por senador): la hoja
  «Oficialismo y oposición» se recalcula sola con fórmulas.
- Página blanca con membrete (HTML y PDF), para imprimir o adjuntar.
Y un CSV con una fila por senador y votación, para armar cualquier cruce en Power BI.

Cada celda de las vistas dice «afirmativos / negativos» del grupo en esa votación.
"""

from __future__ import annotations

import csv
from html import escape
from pathlib import Path

from . import __version__, alineamientos as alin_mod
from .informe_html import ESTILO_MEMBRETE, membrete_html
from .numeros import cantidad
from .nota_metodo import nota
from .util import nombre_archivo_seguro
from .votos_sesion import (
    DIMENSIONES, SIN_IDENTIFICAR, FilaGrupo, ResultadoVotos, VotacionNominal, mas_ajustadas, por_grupo,
)

COLUMNAS_CSV = ["Fecha de sesión", "Acta", "Votación", "Tipo", "Resultado", "ID senador", "Senador", "Bloque",
                "Provincia", "Partido o alianza", "Fin de mandato", "Alineamiento", "Voto"]
ROTULO_VOTO = {"AFIRMATIVO": "Afirmativo", "NEGATIVO": "Negativo", "ABSTENCION": "Abstención", "AUSENTE": "Ausente"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
VISTAS_PAGINA = ("alineamiento", "bloque", "provincia")          # las que lleva la página impresa
HOJAS_VISTA = {"bloque": "Por bloque", "provincia": "Por provincia", "alianza": "Por partido o alianza",
               "mandato": "Por fin de mandato"}
HOJA_ALINEAMIENTO = "Oficialismo y oposición"
FILA_DATOS = 6                      # primera fila de datos de «Senadores» y «Alineamientos» (las fórmulas lo suponen)
COL_VOTOS = 8                       # en «Senadores», la primera columna de votos (H)
SOMBREADO = {"A favor": "E3F0E6", "En contra": "F5E1DE", "Dividido": "ECECEC", "Se abstiene": "FFF4D6"}

METODO = ("Votos tomados del acta nominal de cada votación (PDF del sitio del H. Senado de la Nación) y cruzados por "
          "nombre con el listado oficial de senadores. Bloque, provincia y partido o alianza son los actuales. La "
          "clasificación en oficialismo, simpatizante, oposición dialoguista y oposición la define quien usa el programa; no es una "
          "calificación del Senado.")


def _e(t) -> str:
    return escape(str(t if t is not None else ""), quote=True)


def fecha_larga(f) -> str:
    return f"{f.day} de {MESES[f.month - 1]} de {f.year}"


def resumen(res: ResultadoVotos) -> str:
    texto = (f"Se leyeron los votos nominales de {cantidad(res.leidas, 'votación', 'votaciones')} de la sesión del "
             f"{fecha_larga(res.fecha)}")
    if res.leidas != len(res.mostradas):
        texto += f"; este informe muestra {len(res.mostradas)}, sin las que votaron artículo por artículo"
    texto += "."
    ajustadas = mas_ajustadas(res, 1)
    if ajustadas:
        v = ajustadas[0]
        texto += f" La más ajustada fue «{v.titulo}»: {v.afirmativos} a {v.negativos}."
    return texto


def _resultado_corto(vn: VotacionNominal) -> str:
    r = {"AFIRMATIVO": "Aprobada", "NEGATIVO": "Rechazada"}.get(vn.acta.resultado, "Sin resultado")
    return f"{r} {vn.afirmativos}–{vn.negativos}"


def celda(f: FilaGrupo | None) -> str:
    """«21 / 0»: afirmativos y negativos del grupo (y las abstenciones, si las hubo)."""
    if f is None:
        return "—"
    if f.afirmativos == f.negativos == f.abstenciones == 0:
        return "ausente"
    return f"{f.afirmativos} / {f.negativos}" + (f" · {f.abstenciones} abst." if f.abstenciones else "")


def matriz(res: ResultadoVotos, dimension: str):
    """([grupos en orden], {grupo: integrantes}, {(grupo, acta.id): FilaGrupo}, {grupo: ausencias en total})."""
    orden, integrantes, filas, ausencias = [], {}, {}, {}
    for vn in res.mostradas:
        for f in por_grupo(vn, dimension, res.alineamientos):
            if f.grupo not in integrantes:
                orden.append(f.grupo)
            integrantes[f.grupo] = max(integrantes.get(f.grupo, 0), f.integrantes)
            filas[(f.grupo, vn.acta.id)] = f
            ausencias[f.grupo] = ausencias.get(f.grupo, 0) + f.ausentes
    return orden, integrantes, filas, ausencias


def _clasificacion(res: ResultadoVotos) -> list[tuple[str, str]]:
    """[(categoría, «Bloque (N) · Bloque (N)»)]: quién es quién según lo definido."""
    por_bloque: dict[str, int] = {}
    for x in res.padron.legisladores:
        por_bloque[x.bloque] = por_bloque.get(x.bloque, 0) + 1
    salida = []
    for cat in alin_mod.OPCIONES:
        bloques = [f"{b} ({n})" for b, n in sorted(por_bloque.items(), key=lambda kv: (-kv[1], kv[0]))
                   if res.alineamientos.del_bloque(b) == cat]
        ajustes = [f"{x.legible} ({x.bloque})" for x in res.padron.legisladores
                   if res.alineamientos.ajuste(x) == cat and res.alineamientos.del_bloque(x.bloque) != cat]
        texto = " · ".join(bloques) or "—"
        if ajustes:
            texto += ". Por ajuste individual: " + ", ".join(ajustes)
        salida.append((cat, texto))
    return salida


# ============================================================ página blanca (HTML / PDF)

ESTILOS = """
:root{--tinta-suave:#555555}
@page{size:A4 landscape;margin:14mm 14mm 16mm}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:#1a1a1a;font:11.5px/1.4 Georgia,"Times New Roman",serif}
.pagina{max-width:1040px;margin:0 auto;padding:28px 24px 36px}
h1{margin:0 0 6px;font-size:22px;font-weight:400;text-align:center}
h2{margin:26px 0 6px;font-size:13px;letter-spacing:.12em;text-transform:uppercase;font-weight:700;
   border-bottom:1px solid #1a1a1a;padding-bottom:3px;break-after:avoid}
p.nota{margin:4px 0 8px;font-size:10.5px;color:#444}
table{border-collapse:collapse;width:100%;font-size:10.5px}
th,td{border:1px solid #b5b5b5;padding:3px 6px;vertical-align:top}
th{font-weight:700;text-align:center;background:#f4f4f4;font-size:10px}
th.grupo,td.grupo{text-align:left;white-space:nowrap}
td.c{text-align:center;white-space:nowrap;font-variant-numeric:tabular-nums}
td.n{text-align:right;font-variant-numeric:tabular-nums}
tr{break-inside:avoid}
.res{display:block;font-weight:400;color:#555;font-size:9.5px}
.clasif{font-size:11px;margin:0 0 6px}
.clasif strong{font-variant:small-caps;letter-spacing:.04em}
a{color:#1f3a5f}
footer{margin-top:28px;padding-top:8px;border-top:1px solid #1a1a1a;font-size:10px;color:#555}
footer p{margin:3px 0}
"""


def _tabla_html(res: ResultadoVotos, dimension: str) -> str:
    grupos, integrantes, filas, ausencias = matriz(res, dimension)
    cab = ("<tr><th class='grupo' rowspan='2'>" + _e(DIMENSIONES[dimension][0]) + "</th><th rowspan='2'>Integrantes</th>"
           + "".join(f"<th>{_e(vn.acta.numero_en_sesion)}<span class='res'>{vn.afirmativos}–{vn.negativos}</span></th>"
                     for vn in res.mostradas) + "<th rowspan='2'>Ausencias</th></tr>")
    cuerpo = []
    for g in grupos:
        celdas = []
        for vn in res.mostradas:
            f = filas.get((g, vn.acta.id))
            tono = SOMBREADO.get(f.postura) if f else None
            estilo = f" style='background:#{tono}'" if tono else ""
            celdas.append(f"<td class='c'{estilo}>{_e(celda(f))}</td>")
        cuerpo.append(f"<tr><td class='grupo'>{_e(g)}</td><td class='n'>{integrantes[g]}</td>{''.join(celdas)}"
                      f"<td class='n'>{ausencias[g]}</td></tr>")
    return f"<table><thead>{cab}</thead><tbody>{''.join(cuerpo)}</tbody></table>"


def _enlace_acta(vn: VotacionNominal, texto: str | None = None) -> str:
    """El número de acta como enlace al PDF oficial (solo http/https); sin PDF, solo el número."""
    texto = _e(texto if texto is not None else vn.acta.numero_en_sesion)
    url = vn.acta.url_pdf or ""
    return f"<a href='{_e(url)}'>{texto}</a>" if url.startswith(("http://", "https://")) else texto


ABREVIATURA_VOTO = {"AFIRMATIVO": "Afirm.", "NEGATIVO": "Neg.", "ABSTENCION": "Abst.", "AUSENTE": "Aus."}
TONO_VOTO = {"AFIRMATIVO": "E3F0E6", "NEGATIVO": "F5E1DE", "ABSTENCION": "FFF4D6", "AUSENTE": "ECECEC"}


def _tabla_senadores_html(res: ResultadoVotos) -> str:
    """Una fila por senador, agrupados por provincia (cada una tiene tres), con su voto en cada acta."""
    votos_de: dict = {}
    for vn in res.mostradas:
        for v in vn.votos:
            votos_de.setdefault(v.senador.id if v.senador else v.nombre, {})[vn.acta.id] = v.voto
    filas_sen = sorted(filas_senadores(res), key=lambda kv: (kv[1] is None, kv[1].provincia if kv[1] else "",
                                                             kv[1].legible if kv[1] else str(kv[0])))
    cab = ("<tr><th class='grupo'>Provincia</th><th class='grupo'>Senador</th><th class='grupo'>Bloque</th>"
           "<th class='grupo'>Alineamiento</th>"
           + "".join(f"<th>{_enlace_acta(vn, 'Acta ' + str(vn.acta.numero_en_sesion))}</th>" for vn in res.mostradas)
           + "</tr>")
    cuerpo, anterior = [], None
    for clave, s in filas_sen:
        provincia = s.provincia if s else SIN_IDENTIFICAR
        celdas = []
        for vn in res.mostradas:
            voto = votos_de.get(clave, {}).get(vn.acta.id)
            estilo = f" style='background:#{TONO_VOTO[voto]}'" if voto in TONO_VOTO else ""
            celdas.append(f"<td class='c'{estilo}>{_e(ABREVIATURA_VOTO.get(voto, '—'))}</td>")
        cuerpo.append(f"<tr><td class='grupo'>{_e(provincia) if provincia != anterior else ''}</td>"
                      f"<td class='grupo'>{_e(s.legible if s else clave)}</td>"
                      f"<td class='grupo'>{_e(s.bloque if s else SIN_IDENTIFICAR)}</td>"
                      f"<td class='grupo'>{_e(res.alineamientos.de(s) if s else alin_mod.SIN_CLASIFICAR)}</td>"
                      f"{''.join(celdas)}</tr>")
        anterior = provincia
    return f"<table><thead>{cab}</thead><tbody>{''.join(cuerpo)}</tbody></table>"


def generar_html(res: ResultadoVotos) -> str:
    p = [membrete_html("Votaciones nominales", f"Informe del {res.generado:%d/%m/%Y, %H:%M} h"),
         f"<h1>Sesión del {_e(fecha_larga(res.fecha))}</h1>",
         f'<p class="nota">{_e(resumen(res))}</p>',
         "<h2>Votaciones consideradas</h2><table><thead><tr><th>N° de acta</th><th class='grupo'>Votación</th>"
         "<th>Resultado</th><th>Afirmativos</th><th>Negativos</th><th>Abstenciones</th><th>Ausentes</th></tr></thead>"
         "<tbody>" + "".join(
             f"<tr><td class='c'>{_enlace_acta(v)}</td><td class='grupo' style='white-space:normal'>"
             f"{_e(v.titulo)}</td><td class='c'>{_e(_resultado_corto(v).split(' ')[0])}</td>"
             f"<td class='n'>{v.afirmativos}</td><td class='n'>{v.negativos}</td><td class='n'>{v.abstenciones}</td>"
             f"<td class='n'>{v.ausentes}</td></tr>" for v in res.mostradas) + "</tbody></table>"]
    for clave in VISTAS_PAGINA:
        p.append(f"<h2>{_e(DIMENSIONES[clave][0])}</h2>")
        if clave == "alineamiento":
            clasif = _clasificacion(res)
            p.append("".join(f"<p class='clasif'><strong>{_e(c)}:</strong> {_e(t)}</p>" for c, t in clasif
                             if t != "—" or c != alin_mod.SIN_CLASIFICAR))
            if all(t == "—" for c, t in clasif if c != "Oficialismo" and c != alin_mod.SIN_CLASIFICAR):
                p.append("<p class='nota'>Todavía no se clasificó a los demás bloques como simpatizantes, oposición "
                         "dialoguista u oposición.</p>")
        p.append(_tabla_html(res, clave))
    p.append("<h2>Voto de cada senador</h2><p class='nota'>Agrupados por provincia (cada una tiene tres senadores). "
             "El número de acta lleva al PDF oficial de la votación.</p>")
    p.append(_tabla_senadores_html(res))
    p.append("<footer><p><strong>Cómo leer las tablas.</strong> Cada celda indica los votos afirmativos / negativos "
             "del grupo en esa votación (el número de acta está arriba, con el resultado total). Verde: el grupo votó "
             "a favor; rojo: en contra; gris: dividido. «Ausencias» suma las del grupo en todas las votaciones. Los demás "
             "agrupamientos (partido o alianza, fin de mandato) están en el Excel.</p>"
             f"<p>{_e(METODO)} Programa Informe de Expedientes, versión {_e(__version__)}.</p><p class='nota'>{_e(nota('votos'))}</p>"
             + ("<p>Avisos: " + " ".join(_e(x) for x in res.advertencias) + "</p>" if res.advertencias else "")
             + "</footer>")
    return ('<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Votaciones del {_e(fecha_larga(res.fecha))} — H. Senado de la Nación</title>"
            f"<style>{ESTILOS}{ESTILO_MEMBRETE}</style></head><body><main class='pagina'>" + "".join(p) + "</main></body></html>\n")


def escribir_html(res: ResultadoVotos, destino: Path) -> Path:
    Path(destino).write_text(generar_html(res), encoding="utf-8")
    return Path(destino)


# ===================================================================== Excel

def filas_senadores(res: ResultadoVotos):
    """[(clave, Legislador | None)]: los senadores en funciones por nombre y, al final, los que no se identificaron."""
    sin_id = sorted({v.nombre for vn in res.votaciones for v in vn.votos if v.senador is None})
    return [(x.id, x) for x in sorted(res.padron.legisladores, key=lambda x: x.legible)] + [(n, None) for n in sin_id]


def escribir_xlsx(res: ResultadoVotos, destino: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook.properties import CalcProperties
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.properties import PageSetupProperties

    serif, sans = "Georgia", "Calibri"
    f_normal = Font(name=sans, size=10, color="1A1A1A")
    f_negrita = Font(name=sans, size=10, bold=True, color="1A1A1A")
    f_cab = Font(name=sans, size=10, bold=True, color="FFFFFF")
    f_enlace = Font(name=sans, size=10, color="1F3A5F", underline="single")
    f_suave = Font(name=sans, size=9, italic=True, color="666666")
    relleno_cab = PatternFill("solid", fgColor="1F3A5F")
    fino = Side(style="thin", color="B5B5B5")
    caja = Border(left=fino, right=fino, top=fino, bottom=fino)
    centro = Alignment(horizontal="center", vertical="center", wrap_text=True)
    izq = Alignment(horizontal="left", vertical="center", wrap_text=True)
    mostradas = res.mostradas
    padron = res.padron.legisladores
    bloques = sorted({x.bloque for x in padron}, key=lambda b: (-sum(1 for x in padron if x.bloque == b), b))
    filas_sen = filas_senadores(res)
    ultima_fila = FILA_DATOS - 1 + max(len(filas_sen), 1)             # última fila de «Senadores»
    ultimo_bloque = FILA_DATOS - 1 + max(len(bloques), 1)             # última fila de la tabla de «Alineamientos»
    rango_alin = f"Senadores!$G${FILA_DATOS}:$G${ultima_fila}"

    libro = Workbook()
    libro.calculation = CalcProperties(fullCalcOnLoad=True)

    def hoja_nueva(nombre: str, subtitulo: str, columnas: int, primera: bool = False):
        ws = libro.active if primera else libro.create_sheet()
        ws.title = nombre
        ws.sheet_view.showGridLines = False
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.oddFooter.center.text = "H. Senado de la Nación · Página &P de &N"
        ancho = max(columnas, 4)
        for fila, texto, fuente in ((1, "HONORABLE SENADO DE LA NACIÓN", Font(name=serif, size=15, bold=True)),
                                    (2, f"Votaciones nominales · Sesión del {fecha_larga(res.fecha)}",
                                     Font(name=serif, size=11, italic=True)),
                                    (3, subtitulo, Font(name=sans, size=10, color="666666"))):
            ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=ancho)
            c = ws.cell(row=fila, column=1, value=texto)
            c.font, c.alignment = fuente, Alignment(horizontal="center", vertical="center")
        for col in range(1, ancho + 1):
            ws.cell(row=3, column=col).border = Border(bottom=Side(style="double", color="3A3A3A"))
        ws.row_dimensions[1].height = 24
        return ws

    def encabezado(ws, fila: int, col: int, texto: str, ancho: float | None = None):
        c = ws.cell(row=fila, column=col, value=texto)
        c.font, c.fill, c.alignment, c.border = f_cab, relleno_cab, centro, caja
        if ancho:
            ws.column_dimensions[get_column_letter(col)].width = ancho
        return c

    def dato(ws, fila: int, col: int, valor, alineacion=None, fuente=None, relleno=None):
        c = ws.cell(row=fila, column=col, value=valor)
        c.font, c.border, c.alignment = fuente or f_normal, caja, alineacion or izq
        if relleno:
            c.fill = PatternFill("solid", fgColor=relleno)
        return c

    # ---- Resumen
    ws = hoja_nueva("Resumen", "Votaciones consideradas", 10, primera=True)
    ws.merge_cells("A5:J5")
    ws["A5"].value, ws["A5"].font = resumen(res), Font(name=serif, size=11)
    ws["A5"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[5].height = 34
    for i, (t, ancho) in enumerate((("N° de acta", 9), ("Votación", 58), ("Tipo", 22), ("Resultado", 12),
                                    ("Afirmativos", 12), ("Negativos", 11), ("Abstenciones", 13), ("Ausentes", 10),
                                    ("Diferencia", 11), ("Acta (PDF)", 12)), 1):
        encabezado(ws, 7, i, t, ancho)
    for r, vn in enumerate(mostradas, 8):
        for i, v in enumerate((vn.acta.numero_en_sesion, vn.titulo, vn.acta.tipo.capitalize(),
                               {"AFIRMATIVO": "Aprobada", "NEGATIVO": "Rechazada"}.get(vn.acta.resultado, "—"),
                               vn.afirmativos, vn.negativos, vn.abstenciones, vn.ausentes, vn.margen), 1):
            dato(ws, r, i, v, izq if i in (2, 3) else centro)
        c = dato(ws, r, 10, "Acta" if vn.acta.url_pdf else "", centro)
        if vn.acta.url_pdf:
            c.hyperlink, c.font = vn.acta.url_pdf, f_enlace
    fila = 9 + len(mostradas)
    for texto in [METODO] + ["Aviso: " + a for a in res.advertencias]:
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=10)
        ws.cell(row=fila, column=1, value=texto).font = f_suave
        ws.cell(row=fila, column=1).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[fila].height = 30
        fila += 1
    ws.freeze_panes = "A8"

    # ---- Oficialismo y oposición: fórmulas vivas sobre «Senadores»
    cats = list(alin_mod.OPCIONES)
    medidas = [("A favor", "Afirmativo"), ("En contra", "Negativo"), ("Abst.", "Abstención"), ("Ausentes", "Ausente")]
    ws = hoja_nueva(HOJA_ALINEAMIENTO, "Oficialismo, simpatizantes y oposición · se recalcula según la hoja "
                    "Alineamientos", 3 + 4 * len(cats))
    for col, (t, ancho) in enumerate((("N° de acta", 9), ("Votación", 48), ("Resultado", 15)), 1):
        encabezado(ws, 5, col, t, ancho)
        encabezado(ws, 6, col, "")
        ws.merge_cells(start_row=5, start_column=col, end_row=6, end_column=col)
    for k, cat in enumerate(cats):
        c0 = 4 + 4 * k
        for j, (t, _voto) in enumerate(medidas):
            encabezado(ws, 5, c0 + j, cat if j == 0 else "")
            encabezado(ws, 6, c0 + j, t, 10)
        ws.merge_cells(start_row=5, start_column=c0, end_row=5, end_column=c0 + 3)
        for j in range(4):
            dato(ws, 7, c0 + j, f'=COUNTIF({rango_alin},"{cat}")' if j == 0 else None, centro, f_negrita, "F4F4F4")
        ws.merge_cells(start_row=7, start_column=c0, end_row=7, end_column=c0 + 3)
    dato(ws, 7, 1, "", centro, relleno="F4F4F4")
    dato(ws, 7, 2, "Senadores en cada categoría", izq, f_negrita, "F4F4F4")
    dato(ws, 7, 3, "", centro, relleno="F4F4F4")
    for j, vn in enumerate(mostradas):
        r = 8 + j
        col_voto = get_column_letter(COL_VOTOS + j)
        dato(ws, r, 1, vn.acta.numero_en_sesion, centro)
        dato(ws, r, 2, vn.titulo, izq)
        dato(ws, r, 3, _resultado_corto(vn), centro)
        for k, cat in enumerate(cats):
            for i, (_t, voto) in enumerate(medidas):
                formula = (f'=COUNTIFS({rango_alin},"{cat}",Senadores!{col_voto}${FILA_DATOS}:{col_voto}${ultima_fila},'
                           f'"{voto}")')
                dato(ws, r, 4 + 4 * k + i, formula, centro)
    ws.freeze_panes = "D8"

    # ---- Una hoja por agrupamiento (valores)
    for clave, nombre_hoja in HOJAS_VISTA.items():
        grupos, integrantes, filas, ausencias = matriz(res, clave)
        ws = hoja_nueva(nombre_hoja, f"{DIMENSIONES[clave][0]} · afirmativos / negativos de cada grupo",
                        3 + len(mostradas))
        for col, (t, ancho) in enumerate(((DIMENSIONES[clave][0], 30), ("Integrantes", 12)), 1):
            encabezado(ws, 5, col, t, ancho)
            encabezado(ws, 6, col, "")
            ws.merge_cells(start_row=5, start_column=col, end_row=6, end_column=col)
        for j, vn in enumerate(mostradas):
            encabezado(ws, 5, 3 + j, f"Acta {vn.acta.numero_en_sesion}", 13)
            encabezado(ws, 6, 3 + j, f"{vn.afirmativos}–{vn.negativos}")
        col_aus = 3 + len(mostradas)
        encabezado(ws, 5, col_aus, "Ausencias", 11)
        encabezado(ws, 6, col_aus, "")
        ws.merge_cells(start_row=5, start_column=col_aus, end_row=6, end_column=col_aus)
        for r, g in enumerate(grupos, 7):
            dato(ws, r, 1, g, izq, f_negrita)
            dato(ws, r, 2, integrantes[g], centro)
            for j, vn in enumerate(mostradas):
                f = filas.get((g, vn.acta.id))
                dato(ws, r, 3 + j, celda(f), centro, relleno=SOMBREADO.get(f.postura) if f else None)
            dato(ws, r, col_aus, ausencias[g], centro)
        pie = 8 + len(grupos)
        ws.merge_cells(start_row=pie, start_column=1, end_row=pie, end_column=max(col_aus, 6))
        ws.cell(row=pie, column=1, value="Verde: el grupo votó a favor · rojo: en contra · gris: dividido. "
                "Cada celda: afirmativos / negativos.").font = f_suave
        ws.freeze_panes = "C7"

    # ---- Senadores: la base de las fórmulas
    ws = hoja_nueva("Senadores", "Voto de cada senador · «Ajuste manual» pisa la clasificación de su bloque",
                    COL_VOTOS + len(mostradas))
    for col, (t, ancho) in enumerate((("Senador", 30), ("Bloque", 28), ("Provincia", 22), ("Partido o alianza", 26),
                                      ("Fin de mandato", 14), ("Ajuste manual", 15), ("Alineamiento", 15)), 1):
        encabezado(ws, 5, col, t, ancho)
    for j, vn in enumerate(mostradas):
        encabezado(ws, 5, COL_VOTOS + j, f"Acta {vn.acta.numero_en_sesion}", 12)
    col_aus = COL_VOTOS + len(mostradas)
    encabezado(ws, 5, col_aus, "Ausencias", 11)
    votos_de: dict = {}
    for vn in mostradas:
        for v in vn.votos:
            votos_de.setdefault(v.senador.id if v.senador else v.nombre, {})[vn.acta.id] = v.voto
    for r, (clave, s) in enumerate(filas_sen, FILA_DATOS):
        dato(ws, r, 1, s.legible if s else clave, izq, f_negrita)
        dato(ws, r, 2, s.bloque if s else SIN_IDENTIFICAR)
        dato(ws, r, 3, s.provincia if s else "")
        dato(ws, r, 4, s.alianza if s else "")
        dato(ws, r, 5, s.mandato if s else "", centro)
        dato(ws, r, 6, (res.alineamientos.ajuste(s) if s else "") or None, centro)
        dato(ws, r, 7, f'=IF(F{r}<>"",F{r},IFERROR(VLOOKUP(B{r},Alineamientos!$A${FILA_DATOS}:$B${ultimo_bloque},2,'
                       f'FALSE),"{alin_mod.SIN_CLASIFICAR}"))', centro, f_negrita, "F4F4F4")
        for j, vn in enumerate(mostradas):
            dato(ws, r, COL_VOTOS + j, ROTULO_VOTO.get(votos_de.get(clave, {}).get(vn.acta.id), ""), centro)
        if mostradas:
            primera, ultima = get_column_letter(COL_VOTOS), get_column_letter(col_aus - 1)
            dato(ws, r, col_aus, f'=COUNTIF({primera}{r}:{ultima}{r},"Ausente")', centro)
        else:
            dato(ws, r, col_aus, 0, centro)
    validacion = DataValidation(type="list", formula1='"' + ",".join(alin_mod.OPCIONES) + '"', allow_blank=True)
    ws.add_data_validation(validacion)
    validacion.add(f"F{FILA_DATOS}:F{ultima_fila}")
    ws.auto_filter.ref = f"A5:{get_column_letter(col_aus)}{ultima_fila}"
    ws.freeze_panes = f"B{FILA_DATOS}"

    # ---- Alineamientos: dónde se define quién es quién
    ws = hoja_nueva("Alineamientos", "Quién es oficialismo, simpatizante u oposición", 3)
    ws.merge_cells("A4:C4")
    ws["A4"].value = ("Elegí la categoría de cada bloque en la columna B (lista desplegable). Para un senador en "
                      "particular, usá «Ajuste manual» en la hoja Senadores. Las demás hojas se recalculan solas.")
    ws["A4"].font, ws["A4"].alignment = f_suave, Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[4].height = 42
    for col, (t, ancho) in enumerate((("Bloque", 36), ("Categoría", 18), ("Senadores", 12)), 1):
        encabezado(ws, 5, col, t, ancho)
    for r, b in enumerate(bloques, FILA_DATOS):
        dato(ws, r, 1, b, izq, f_negrita)
        dato(ws, r, 2, res.alineamientos.del_bloque(b), centro)
        dato(ws, r, 3, f"=COUNTIF(Senadores!$B${FILA_DATOS}:$B${ultima_fila},A{r})", centro)
    validacion = DataValidation(type="list", formula1='"' + ",".join(alin_mod.OPCIONES) + '"', allow_blank=False)
    ws.add_data_validation(validacion)
    validacion.add(f"B{FILA_DATOS}:B{ultimo_bloque}")
    libro.save(str(destino))
    return Path(destino)


# ======================================================================= CSV

def filas_csv(res: ResultadoVotos) -> list[list[str]]:
    """Una fila por senador y votación (todas las leídas, también las artículo por artículo)."""
    filas = []
    for vn in res.votaciones:
        for v in vn.votos:
            s = v.senador
            filas.append([f"{res.fecha:%d/%m/%Y}", vn.acta.numero_en_sesion, vn.titulo, vn.acta.tipo.capitalize(),
                          vn.acta.resultado.capitalize(), str(s.id) if s else "", s.legible if s else v.nombre,
                          s.bloque if s else SIN_IDENTIFICAR, s.provincia if s else "", s.alianza if s else "",
                          s.mandato if s else "", res.alineamientos.de(s) if s else alin_mod.SIN_CLASIFICAR,
                          ROTULO_VOTO[v.voto]])
    return filas


def escribir_csv(res: ResultadoVotos, destino: Path) -> Path:
    """Punto y coma y UTF-8 con BOM, como el CSV de la sesión (Excel y Power BI lo abren con tildes)."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        escritor.writerow(COLUMNAS_CSV)
        escritor.writerows(filas_csv(res))
    return Path(destino)


# ==================================================================== archivos

def escribir_informes(res: ResultadoVotos, opciones, avisar=None) -> dict[str, Path]:
    from .pdf import ErrorPDF, desde_html
    avisar = avisar or (lambda *a, **k: None)
    carpeta = Path(opciones.carpeta_salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_archivo_seguro(opciones.nombre_archivo or f"Votaciones de la sesión ({res.fecha:%Y-%m-%d})")
    escritores = {"xlsx": escribir_xlsx, "html": escribir_html, "csv": escribir_csv, "pdf": desde_html(escribir_html)}
    if "docx" in opciones.formatos:
        avisar("log", "El informe de votaciones no tiene versión en Word: usá el Excel o la página (HTML o PDF).")
    for formato in opciones.formatos:
        if formato not in escritores:
            continue
        avisar("etapa", f"Escribiendo el informe de votaciones ({formato.upper()})…")
        destino = carpeta / f"{base}.{formato}"
        try:
            escritores[formato](res, destino)
        except ErrorPDF as e:
            avisar("advertencia", str(e))
            continue
        except PermissionError:
            destino = carpeta / f"{base} {res.generado:%H%M%S}.{formato}"
            escritores[formato](res, destino)
        res.archivos[formato] = destino
        avisar("log", f"Guardado: {destino}")
    return res.archivos
