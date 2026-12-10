"""Compila la «Metodología de cálculo» (cómo funciona el programa y cómo se calcula cada dato) en PDF y HTML.

Reusa el armado del manual de usuario (``construir_manual.py``): mismo estilo, índice, encabezado y pie. Cambia la
portada, que invierte los colores del manual (fondo claro, elementos oscuros), y el contenido (``manual/metodologia.md``).
El Anexo A (glosario e índice de términos) se arma solo: busca cada término en el PDF y anota las páginas donde aparece.

    python manual/construir_metodologia.py                 # deja manual/salida/Metodología de cálculo.pdf
    python manual/construir_metodologia.py --salida otra/carpeta

Necesita lo mismo que el manual: markdown, playwright (con «python -m playwright install chromium») y pymupdf.
"""

from __future__ import annotations

import argparse
import base64
import html
import math
from datetime import date
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright

import construir_manual as m

# Edición del documento: un número entero que sube solo cuando cambia la metodología (un cálculo, una regla o una
# validación), no con cada versión del programa.
EDICION = 2
ROTULO = f"{EDICION}.ª edición"                  # el número es cardinal y se lee en ordinal: 1.ª, 2.ª, 3.ª… (nunca 1.1)
m.SUBSECCIONES = False                          # el índice general cabe en una página: capítulos y secciones, sin subsecciones
m.APARTADOS = ("Resumen ejecutivo", "Referencias")
m.FIGURA_INICIAL = 11                          # figuras dibujadas a mano que preceden a la primera captura (la 8)
DOCUMENTO = "Metodología de cálculo"

# (término, textos que se buscan en el PDF para ubicar sus páginas)
TERMINOS = [
    ("Actividades", ["actividades", "jornadas"]), ("Bloque", ["bloque"]), ("Cuarto intermedio", ["cuarto intermedio"]),
    ("Criterio", ["criterio"]), ("Dictamen", ["dictamen"]), ("Expediente", ["expediente"]), ("Ficha", ["ficha"]),
    ("Giro a comisiones", ["comisiones a las que", "giro"]), ("Orden del día", ["orden del día"]),
    ("Sin confirmar", ["sin confirmar"]), ("Asesores", ["asesores"]), ("Búsqueda en masa", ["búsqueda en masa"]), ("Caché", ["caché"]),
    ("Caducidad", ["caducidad", "caduca"]), ("Cohesión", ["cohesión"]), ("Copias de una VT", ["copias"]),
    ("Información derivada", ["información derivada"]), ("Información oficial", ["información oficial"]),
    ("Huella (SHA-1)", ["huella", "sha-1"]), ("Información contabilizada", ["información contabilizada"]),
    ("Intervalo de confianza", ["intervalo de confianza", "wilson"]), ("Plenaria", ["plenaria"]),
    ("Quórum", ["quórum"]), ("Reintentos", ["reintento"]), ("Reunión", ["reunión", "reuniones"]),
    ("Seguimiento", ["seguimiento"]), ("Situación", ["situación"]), ("Suma por comisión", ["suma por comisión"]),
    ("Vencimientos", ["vencimiento"]), ("Versión taquigráfica (VT)", ["versión taquigráfica", " vt "]),
    ("Votaciones", ["votaci"]), ("Wayback Machine", ["wayback"]),
    ("Contraste con Diputados", ["contraste"]), ("Diario de Asuntos Entrados (DAE)", ["asuntos entrados", " dae "]),
    ("Eje temático", [" eje ", " ejes "]), ("Expedientes relacionados", ["relacionado"]),
    ("Foto (seguimiento)", [" foto "]), ("Oficialismo y oposición", ["oficialismo"]),
    ("Resumen diario", ["resumen diario"]), ("Versión revisada", ["versión revisada"]),
]

CSS = """
/* Sin notas al margen: el texto ocupa todo el ancho. Sin cortes de palabra, para que el índice de términos encuentre cada una. */
.capitulo { padding-left: 0; }
.apertura { margin-left: 0; }
figure.ancha { margin-left: 0; }
figure img { max-height: 50mm; }
figure.ancha img { max-height: 90mm; }
p, li { hyphens: manual; }
.junto { break-inside: avoid; }
figure { break-inside: avoid; break-before: avoid; }
.indice .cap { margin-bottom: 6.5mm; }
.ejecutivo table { font-size: 8.8pt; margin: 2mm 0 4mm; } .ejecutivo th, .ejecutivo td { padding: 1.6mm 2.4mm; }
.ejecutivo tr { break-inside: avoid; }
.capitulo > p:first-of-type { margin-top: 0; }
table { break-inside: auto; } thead { display: table-header-group; }
.apertura .banda:empty, .indice .num:empty { display: none; } tr { break-inside: avoid; }
/* Cada figura, ecuación o tabla va con el texto que la presenta */
p:has(+ figure), p:has(+ .ecuacion), p:has(+ .grupo), p:has(+ table), p:has(+ pre), li:has(+ figure) { break-after: avoid; }
h2 + p, h3 + p { break-after: avoid; }
.ecuacion { break-after: avoid; } .grupo { break-inside: avoid; } .grupo + p { break-before: avoid; }
.ecuacion + .donde, .grupo + .donde { break-before: avoid; }
h3.pagina-nueva { margin-top: 8mm; }
ul.refs { list-style: none; padding-left: 0; font-size: 10pt; } ul.refs li { padding-left: 10mm; text-indent: -10mm; margin-bottom: 2mm; }
ul.refs a { word-break: break-all; }
ol { margin-bottom: 3mm; }
blockquote { font-family: var(--serif); font-style: italic; border-left: 1mm solid var(--celeste); border-radius: 0; }
pre { font-size: 8.6pt; }
.capitulo { break-before: page; }
.indice li.sub { margin-left: 5mm; font-size: 9pt; }
.capitulo.terminos { break-after: page; }
.terminos .lista { column-count: 2; column-gap: 12mm; margin-top: 4mm; }
.terminos .t { display: flex; align-items: baseline; gap: 2mm; font-family: var(--sans); font-size: 10pt; line-height: 1.9; break-inside: avoid; }
.terminos .t i { flex: 1; border-bottom: .3mm dotted #9AA6B8; transform: translateY(-1mm); }
.terminos .t b { font-weight: 400; color: var(--cupula); }
/* Ecuaciones numeradas */
.ecuacion { margin: 1.5mm 0 1mm; break-inside: avoid; }
.ecuacion .fila, .ecuacion { display: flex; align-items: center; }
.ecuacion .f { flex: 1; text-align: center; }
.ecuacion math { font-size: 17pt; font-family: "Cambria Math", "Latin Modern Math", "STIX Two Math", serif; }
.ecuacion .n { font-family: var(--serif); font-size: 12pt; color: var(--tinta); }
.fr { display: inline-flex; flex-direction: column; vertical-align: middle; text-align: center; margin: 0 1mm; }
.fr > span:first-child { border-bottom: .35mm solid var(--tinta); padding: 0 1.4mm 0.6mm; }
.fr > span:last-child { padding: 0.6mm 1.4mm 0; }
.raiz { border-top: .35mm solid var(--tinta); padding: 0 1mm; }
.donde { display: block; font-family: var(--sans); font-size: 9.6pt; line-height: 1.45; margin: 0 0 3mm 8mm; break-inside: avoid; }
.donde .w { display: block; margin-bottom: 1.2mm; font-family: var(--serif); font-style: italic; font-size: 10.5pt; }
.donde dl { display: grid; grid-template-columns: max-content 1fr max-content 1fr; gap: .8mm 4mm; margin: 0; align-items: baseline; }
.donde dt { font-family: var(--serif); font-style: italic; font-size: 11pt; }
.donde dd { margin: 0; }
.ecuacion svg { height: auto; max-width: 140mm; }
.terminos .eq { display: flex; gap: 2mm; font-family: var(--sans); font-size: 10pt; line-height: 1.9; }
.terminos .eq span { flex: 0 0 auto; } .terminos .eq i { flex: 1; border-bottom: .3mm dotted #9AA6B8; transform: translateY(-1mm); } .terminos .eq b { font-weight: 400; color: var(--cupula); }
.terminos .banda.sep { margin-top: 8mm; } .terminos .ecs { margin: 3mm 0; }

/* Portada: los colores del manual invertidos (fondo claro, elementos oscuros). */
.portada.met { background: #F4F8FC; }
.met .malla { position: absolute; inset: 0;
  background-image: linear-gradient(rgba(26,100,171,.10) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(26,100,171,.10) 1px, transparent 1px),
                    linear-gradient(rgba(26,100,171,.045) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(26,100,171,.045) 1px, transparent 1px);
  background-size: 20mm 20mm, 20mm 20mm, 4mm 4mm, 4mm 4mm; }
.met .decor, .met .plano { position: absolute; left: 0; width: 210mm; }
.met .decor { top: 0; height: 297mm; }
.met .plano { top: 140mm; height: 157mm; }
.met .hemiciclo { color: var(--cupula-oscura); }
.met .columna { position: absolute; right: 0; top: 76mm; width: 74mm; }
.met .b1 { background: rgba(11,61,124,.86); }
.met .b2 { background: rgba(143,211,244,.72); color: var(--noche); }
.met .b3 { background: rgba(255,255,255,.72); }
.met .b3 .raya { background: var(--celeste); }
.met .titulo-reg { width: 140mm; top: 36mm; bottom: auto; color: var(--cupula-oscura); border-color: rgba(17,78,154,.45); }
.met .b3 .f { margin-top: 2mm; }
.met .titulo-reg span { opacity: 1; }
"""


def decoracion() -> str:
    """Reglas en los bordes, cruces de puntería y esquinas de encuadre: todo en trazo fino y tenue."""
    t = []
    for i in range(0, 211, 2):                                       # regla superior (marca cada 2 mm; larga cada 10)
        t.append(f'<line x1="{i}" y1="0" x2="{i}" y2="{4 if i % 10 == 0 else 1.6}"/>')
    for j in range(0, 298, 2):                                       # regla izquierda
        t.append(f'<line x1="0" y1="{j}" x2="{4 if j % 10 == 0 else 1.6}" y2="{j}"/>')
    cruces = "".join(f'<path d="M{x - 2.2} {y}H{x + 2.2}M{x} {y - 2.2}V{y + 2.2}"/>' for x, y in
                     ((20, 20), (200, 20), (200, 100), (200, 230), (20, 270)))
    v = "M{0} {1}h{2}M{0} {1}v{3}"                                   # esquinas de encuadre de la página
    esquinas = "".join(f'<path d="{v.format(x, y, dx, dy)}"/>' for x, y, dx, dy in
                       ((8, 8, 6, 6), (202, 8, -6, 6), (8, 289, 6, -6), (202, 289, -6, -6)))
    return ('<svg class="decor" viewBox="0 0 210 297" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#1A64AB">'
            f'<g stroke-width=".18" opacity=".55">{"".join(t)}</g><g stroke-width=".22" opacity=".5">{cruces}</g>'
            f'<g stroke-width=".4" stroke="#27AAE1">{esquinas}</g></svg>')


def plano_hemiciclo() -> str:
    """El hemiciclo en planta: arcos de bancas, divisiones radiales y cotas. Es el elemento gráfico central de la portada."""
    cx, cy = 96.0, 140.0
    radios = (24, 35, 46, 57, 68, 79, 90)
    partes = []
    for i, r in enumerate(radios):                                    # arcos y bancas
        partes.append(f'<path d="M{cx - r:.1f} {cy}A{r} {r} 0 0 1 {cx + r:.1f} {cy}" stroke="#1A64AB" stroke-width=".2" opacity=".5"/>')
        n = max(6, round(math.pi * r / 5.6))
        color, op = ("#27AAE1", .8) if i % 2 == 0 else ("#1A64AB", .55)
        for k in range(n):
            ang = math.pi * (k / (n - 1))
            partes.append(f'<circle cx="{cx - r * math.cos(ang):.2f}" cy="{cy - r * math.sin(ang):.2f}" r="1.25" '
                          f'fill="{color}" opacity="{op}" stroke="none"/>')
    for g in range(0, 181, 15):                                       # divisiones radiales
        a = math.radians(g)
        partes.append(f'<path d="M{cx - 17 * math.cos(a):.1f} {cy - 17 * math.sin(a):.1f}L{cx - 98 * math.cos(a):.1f} '
                      f'{cy - 98 * math.sin(a):.1f}" stroke="#1A64AB" stroke-width=".15" opacity=".3"/>')
    partes.append(f'<path d="M{cx - 101} {cy}H{cx + 101}" stroke="#1A64AB" stroke-width=".25" opacity=".5"/>')   # eje base
    partes.append(f'<path d="M{cx - 90} {cy + 5}H{cx + 90}M{cx - 90} {cy + 3}v4M{cx + 90} {cy + 3}v4" stroke="#1A64AB" '
                  f'stroke-width=".2" opacity=".55"/>')                                                       # cota
    return ('<svg class="plano" viewBox="0 0 210 157" xmlns="http://www.w3.org/2000/svg" fill="none">'
            + "".join(partes) + "</svg>")


def portada(ver: str, titulo: str = "METODOLOGÍA<br>DE CÁLCULO", lema: str = "Cómo el programa reúne, interpreta<br>y cuenta la información parlamentaria") -> str:
    hoy = date.today()
    fecha = f"{m.MESES[hoy.month - 1]} de {hoy.year}".capitalize()
    logo = "data:image/png;base64," + base64.b64encode(m.LOGO.read_bytes()).decode()
    return f"""<div class="portada met">
  <div class="malla"></div>
  {plano_hemiciclo()}
  {decoracion()}
  <div class="hemiciclo">Honorable Senado de la Nación<br><b>Prosecretaría Parlamentaria</b></div>
  <div class="columna">
    <div class="bloque b1"><img src="{logo}" alt="Senado Argentina"></div>
    <div class="bloque b2"><div class="t">{titulo}</div><div class="v">{ROTULO}</div></div>
    <div class="bloque b3"><div class="raya"></div><div class="n">Sistema de<b>Información Parlamentaria</b></div>
      <div class="f">{fecha}</div></div>
  </div>
  <div class="titulo-reg"><div>{lema}</div></div>
</div>"""


# ============================================================== glosario
def _rangos(pags: list[int]) -> str:
    """[3, 4, 5, 8] -> '3-5, 8'."""
    out, i = [], 0
    while i < len(pags):
        k = i
        while k + 1 < len(pags) and pags[k + 1] == pags[k] + 1:
            k += 1
        out.append(str(pags[i]) if k == i else f"{pags[i]}-{pags[k]}")
        i = k + 1
    return ", ".join(out)


def _paginas_de_terminos(pdf: Path) -> dict[str, list[int]]:
    """Páginas (desde 1) donde aparece cada término, sin contar la portada, el índice general ni el índice de términos."""
    doc = pymupdf.open(pdf)
    textos = [" " + " ".join(doc[n].get_text().split()).lower() + " " for n in range(doc.page_count)]
    margen = [{w[4] for w in doc[n].get_text("words") if w[0] > 480 and w[1] > 80} for n in range(doc.page_count)]  # números de ecuación, al margen derecho
    doc.close()
    inicio = max([n for n, t in enumerate(textos) if "índice de ecuaciones" in t[:80]] + [2]) + 1   # tras el índice de términos
    r = {t: [n + 1 for n in range(inicio, len(textos)) if any(p.lower() in textos[n] for p in pat)] for t, pat in TERMINOS}
    for i in range(1, len(ECUACIONES) + 1):                     # cada ecuación lleva su rótulo «ECUACIÓN n.»
        r[f"@{i}"] = [n + 1 for n in range(inicio, len(textos)) if f"({i})" in margen[n]][:1]
    return r


ECUACIONES = ["Cohesión de un grupo", "Suma por comisión", "Proporción de casos", "Centro del intervalo de Wilson",
              "Semiancho del intervalo de Wilson", "Intervalo de confianza", "Horas en minutos"]


def _html_terminos(paginas: dict[str, list[int]] | None) -> str:
    filas = "".join(f'<div class="t"><span>{html.escape(t)}</span><i></i><b>{_rangos((paginas or {}).get(t, [])) or "—"}</b></div>'
                    for t, _ in sorted(TERMINOS, key=lambda g: g[0].lower()))
    eqs = "".join(f'<div class="t"><span>Ecuación ({i}). {html.escape(e)}</span><i></i><b>{_rangos((paginas or {}).get(f"@{i}", [])) or "—"}</b></div>'
                  for i, e in enumerate(ECUACIONES, 1))
    return ('<section class="capitulo terminos" id="terminos"><div class="banda">Índice de ecuaciones</div>'
            f'<div class="ecs">{eqs}</div><div class="banda sep">Índice de términos</div>'
            f'<div class="lista">{filas}</div></section>')


def _enlazar_terminos(pdf: Path) -> None:
    """Hace que cada número del índice de términos lleve a su página (los rangos, a la primera)."""
    import re
    doc = pymupdf.open(pdf)
    pag = next((n for n in range(doc.page_count) if "ÍNDICE DE ECUACIONES" in doc[n].get_text().upper()[:80]), None)
    if pag is None:
        return
    for w in doc[pag].get_text("words"):
        x0, y0, x1, y1, txt = w[:5]
        if y0 < 120 or not re.fullmatch(r"\d+(-\d+)?,?", txt):
            continue
        destino = int(re.match(r"\d+", txt).group()) - 1
        if 0 <= destino < doc.page_count:
            doc[pag].insert_link({"kind": pymupdf.LINK_GOTO, "from": pymupdf.Rect(x0, y0, x1, y1), "page": destino,
                                  "to": pymupdf.Point(0, 0)})
    doc.saveIncr() if False else doc.save(pdf.with_suffix(".tmp"), garbage=3, deflate=True)
    doc.close()
    pdf.with_suffix(".tmp").replace(pdf)


def tex_a_svg(tex: str) -> str:
    """Una ecuación en TeX (el subconjunto de matplotlib) como SVG con la tipografía Computer Modern, la de LaTeX."""
    import io
    import re
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    plt.rcParams.update({"mathtext.fontset": "cm", "svg.fonttype": "path", "svg.hashsalt": tex})
    fig = plt.figure(figsize=(0.1, 0.1))
    fig.text(0, 0, f"${tex}$", fontsize=14, color="#292F3D")
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.03, transparent=True)
    plt.close(fig)
    svg = buf.getvalue().decode("utf-8")
    svg = re.sub(r"<!--.*?-->", "", svg[svg.index("<svg"):], flags=re.S)
    return " ".join(svg.split())


def construir(navegador, md: Path, salida: Path, nombre: str, doc: str, ver: str, readme: str, cubierta: str, con_terminos: bool) -> Path:
    import re
    fuente = re.sub(r"\{\{tex:(.+?)\s\}\}", lambda g: tex_a_svg(g.group(1).strip()), md.read_text(encoding="utf-8"))
    caps = m.capitulos(m.preparar(fuente, readme, ver))
    pdf = salida / f"{nombre}.pdf"

    def armar(paginas=None, terminos=None) -> str:
        return m.armar_html(caps, ver, paginas, cubierta, doc, CSS, _html_terminos(terminos) if con_terminos else "")
    m.imprimir(navegador, armar(), pdf)                              # 1.ª pasada: averiguar las páginas
    paginas, terminos = m.paginas_del_indice(pdf, caps), (_paginas_de_terminos(pdf) if con_terminos else None)
    for _ in range(3):                                               # se repite hasta que la numeración se estabilice
        m.imprimir(navegador, armar(paginas, terminos), pdf)
        nuevas = m.paginas_del_indice(pdf, caps)
        nuevos = _paginas_de_terminos(pdf) if con_terminos else None
        if (nuevas, nuevos) == (paginas, terminos):
            break
        paginas, terminos = nuevas, nuevos
    final = armar(paginas, terminos)
    m.decorar(pdf, caps, paginas, ver, doc, ROTULO)
    if con_terminos:
        _enlazar_terminos(pdf)
    (salida / f"{nombre}.html").write_text(final, encoding="utf-8")
    if terminos:
        sin = [t for t, p in terminos.items() if not p]
        if sin:
            print("Términos sin página:", ", ".join(sin))
    print(f"{doc}, {ROTULO}: {pdf} ({pymupdf.open(pdf).page_count} páginas)")
    return pdf


def informe_breve(navegador, md: Path, salida: Path, nombre: str, ver: str, readme: str) -> Path:
    """Informe sin portada ni índice: un membrete oficial simple y el contenido; al pie, el número de página."""
    caps = m.capitulos(m.preparar(md.read_text(encoding="utf-8"), readme, ver))
    logo = "data:image/png;base64," + base64.b64encode(m.LOGO.read_bytes()).decode()
    hoy = date.today()
    membrete = f"""<header class="franja"><div class="lg" style="background-image:url({logo})"></div><span>Honorable Senado de la Nación · Prosecretaría Parlamentaria</span></header>
      <div class="encabezado"><h1>{html.escape(caps[0]["titulo"])}</h1>
      <div class="sub">Cifras para el informe de gestión · Sistema de Información Parlamentaria {html.escape(ver)} · datos al 9 de diciembre de 2026</div></div>"""
    css = (m.AQUI / "estilo.css").read_text(encoding="utf-8") + CSS + """
@page { margin: 16mm 18mm 22mm 18mm; }
.franja { background: var(--cupula-oscura); color: #fff; display: flex; align-items: center; gap: 5mm; padding: 2.5mm 5mm; margin: 0 0 7mm; font-family: var(--sans); font-size: 8.5pt; letter-spacing: .3pt; text-transform: uppercase; }
.franja .lg { height: 10mm; width: 15mm; background-size: contain; background-repeat: no-repeat; background-position: left center; }
.capitulo h2:nth-of-type(3) { break-before: page; }
table.com th { background: none; }
.encabezado h1 { font-family: var(--sans); font-size: 20pt; color: var(--noche); margin: 0; border: 0; padding: 0; }
.encabezado .sub { font-family: var(--sans); font-size: 9pt; color: var(--suave); margin: 1mm 0 5mm; padding-bottom: 3mm; border-bottom: .3mm solid #9AA6B8; }
.capitulo { padding-left: 0; } .capitulo > h1 { display: none; }
.capitulo h2 { font-size: 12pt; margin: 6mm 0 2mm; } p { font-size: 10pt; }
table.resumen { width: 100%; font-family: var(--sans); font-size: 9.6pt; border-collapse: collapse; margin: 2mm 0 3mm; }
table.resumen td { padding: 1.1mm 2mm; border-bottom: .2mm solid #D5DCE8; } table.resumen td.n { text-align: right; font-weight: 700; width: 22mm; }
table.resumen td.sub { padding-left: 8mm; color: #4a5468; } table.resumen td.sub2 { padding-left: 14mm; color: #4a5468; }
.meses { display: flex; align-items: flex-end; gap: 2.5mm; height: 46mm; border-bottom: .3mm solid #9AA6B8; margin: 3mm 0 1mm; padding: 0 2mm; }
.mes { flex: 1; text-align: center; font-family: var(--sans); font-size: 8.5pt; position: relative; }
.mes .barra { background: #5E8FC4; } .mes .v { color: var(--noche); font-weight: 700; margin-bottom: 1mm; } .mes .m { position: absolute; left: 0; right: 0; bottom: -5mm; color: var(--suave); }
.meses + p { margin-top: 7mm; }
.dos { display: flex; gap: 6mm; align-items: flex-start; }
table.com { width: 100%; border-collapse: collapse; font-family: var(--sans); font-size: 8pt; }
table.com th { text-align: left; font-weight: 600; color: var(--suave); border-bottom: .3mm solid #9AA6B8; padding: 0 1mm 1mm; font-size: 7.5pt; text-transform: uppercase; }
table.com td { padding: .75mm 1mm; border-bottom: .15mm solid #E1E6EF; line-height: 1.2; } table.com td.n { text-align: right; width: 8mm; } table.com td.b { width: 14mm; }
table.com td.b span { display: block; height: 2.6mm; background: #5E8FC4; }
    """
    doc = f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(caps[0]["titulo"])}</title><style>{css}</style></head><body>{membrete}<section class="capitulo">{caps[0]["html"]}</section></body></html>'
    pdf = salida / f"{nombre}.pdf"
    m.imprimir(navegador, doc, pdf)
    d = pymupdf.open(pdf)
    for n, pg in enumerate(d):
        y = pg.rect.height - 40
        pg.draw_rect(pymupdf.Rect(51, y, pg.rect.width - 51, y + 14), color=None, fill=m.GRIS)
        pg.insert_textbox(pymupdf.Rect(56, y + 2, pg.rect.width / 2, y + 30), f"Versión {ver}", fontname="helv", fontsize=7.5, color=(.4, .42, .47))
        pg.insert_textbox(pymupdf.Rect(pg.rect.width / 2, y + 2, pg.rect.width - 56, y + 30), f"{n + 1} / {d.page_count}", fontname="helv", fontsize=8.5,
                          color=(.2, .2, .2), align=pymupdf.TEXT_ALIGN_RIGHT)
    d.set_metadata({"title": caps[0]["titulo"], "author": "H. Senado de la Nación — Prosecretaría Parlamentaria"})
    d.save(pdf.with_suffix(".tmp.pdf"), garbage=3, deflate=True); d.close(); pdf.with_suffix(".tmp.pdf").replace(pdf)
    print(f"{nombre}: {pdf} ({pymupdf.open(pdf).page_count} páginas)")
    return pdf


def principal() -> None:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--salida", type=Path, default=m.AQUI / "salida")
    args.add_argument("--nombre", default=DOCUMENTO, help="nombre del PDF de la metodología (sin extensión)")
    args.add_argument("--nombre-cifras", default="Cifras de referencia", help="nombre del PDF de las cifras (sin extensión)")
    a = args.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    readme = m.leer_readme()
    ver = m.version(readme)
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()
        construir(navegador, m.AQUI / "metodologia.md", a.salida, a.nombre, DOCUMENTO, ver, readme, portada(ver), True)
        informe_breve(navegador, m.AQUI / "cifras_referencia.md", a.salida, a.nombre_cifras, ver, readme)
        navegador.close()


if __name__ == "__main__":
    principal()
