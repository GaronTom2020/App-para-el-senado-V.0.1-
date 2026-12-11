"""Tablero de la búsqueda en masa de votaciones: gráficos simples (SVG, sin librerías) sobre las filas que se listan.

Todo sale de la misma tabla del resultado: lo que se grafica es lo que se lista, con los filtros puestos. No incluye
cómo votó cada bloque o senador (eso necesita el voto nominal de cada acta: está en el informe de votaciones de la
sesión).
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from html import escape

AFIRMATIVO, NEGATIVO, OTRO = "#1A64AB", "#8C2F2F", "#9BB3D4"
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _e(t) -> str:
    return escape(str(t), quote=True)


def _meses(desde: date, hasta: date) -> list[tuple[int, int]]:
    y, m = desde.year, desde.month
    salida = []
    while (y, m) <= (hasta.year, hasta.month):
        salida.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return salida


def por_mes(filas) -> list[tuple[str, int, int, int]]:
    """[(rótulo, afirmativas, negativas, otras)] mes por mes, incluidos los meses sin votaciones."""
    con_fecha = [f for f in filas if f.fecha]
    if not con_fecha:
        return []
    cuentas: dict[tuple[int, int], Counter] = {}
    for f in con_fecha:
        r = (f.valores[3] or "").strip().lower()
        clave = "a" if r.startswith("afirm") else "n" if r.startswith("neg") else "o"
        cuentas.setdefault((f.fecha.year, f.fecha.month), Counter())[clave] += 1
    meses = _meses(min(f.fecha for f in con_fecha), max(f.fecha for f in con_fecha))
    return [(f"{MESES[m - 1]} {str(y)[-2:]}", cuentas.get((y, m), Counter())["a"], cuentas.get((y, m), Counter())["n"],
             cuentas.get((y, m), Counter())["o"]) for y, m in meses]


def columnas_apiladas(datos: list[tuple[str, int, int, int]], titulo: str) -> str:
    if not datos:
        return ""
    ancho, alto, margen = 680, 220, 28
    maximo = max(a + n + o for _r, a, n, o in datos) or 1
    paso = (ancho - 2 * margen) / len(datos)
    barra = max(4.0, min(36.0, paso * 0.7))
    partes = [f'<svg viewBox="0 0 {ancho} {alto + 34}" role="img" aria-label="{_e(titulo)}" '
              f'style="width:100%;max-width:{ancho}px">', f"<title>{_e(titulo)}</title>"]
    base = alto
    for i, (rotulo, a, n, o) in enumerate(datos):
        x = margen + i * paso + (paso - barra) / 2
        y = base
        for valor, color, nombre in ((a, AFIRMATIVO, "afirmativas"), (n, NEGATIVO, "negativas"), (o, OTRO, "otras")):
            if not valor:
                continue
            h = (alto - 22) * valor / maximo
            y -= h
            partes.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{barra:.1f}" height="{h:.1f}" fill="{color}">'
                          f"<title>{_e(rotulo)}: {valor} {nombre}</title></rect>")
        total = a + n + o
        if total:
            partes.append(f'<text x="{x + barra / 2:.1f}" y="{y - 4:.1f}" font-size="10" text-anchor="middle" '
                          f'fill="#292F3D">{total}</text>')
        if len(datos) <= 24 or i % 2 == 0:
            partes.append(f'<text x="{x + barra / 2:.1f}" y="{base + 14}" font-size="10" text-anchor="middle" '
                          f'fill="#5A6478">{_e(rotulo)}</text>')
    partes.append(f'<line x1="{margen}" y1="{base}" x2="{ancho - margen}" y2="{base}" stroke="#B9C8DE"/>')
    partes.append("</svg>")
    return "".join(partes)


def barras_horizontales(pares: list[tuple[str, int]], titulo: str, color: str = AFIRMATIVO, maximo: int = 10) -> str:
    pares = [(c, n) for c, n in pares if c][:maximo]
    if not pares:
        return ""
    ancho, fila, izq = 680, 24, 250
    tope = max(n for _c, n in pares) or 1
    alto = fila * len(pares) + 6
    partes = [f'<svg viewBox="0 0 {ancho} {alto}" role="img" aria-label="{_e(titulo)}" '
              f'style="width:100%;max-width:{ancho}px">', f"<title>{_e(titulo)}</title>"]
    for i, (categoria, n) in enumerate(pares):
        y = 3 + i * fila
        largo = (ancho - izq - 50) * n / tope
        texto = categoria if len(categoria) <= 38 else categoria[:37] + "…"
        partes.append(f'<text x="{izq - 8}" y="{y + 15}" font-size="12" text-anchor="end" fill="#292F3D">{_e(texto)}</text>')
        partes.append(f'<rect x="{izq}" y="{y + 3}" width="{max(largo, 2):.1f}" height="{fila - 8}" fill="{color}">'
                      f"<title>{_e(categoria)}: {n}</title></rect>")
        partes.append(f'<text x="{izq + max(largo, 2) + 6:.1f}" y="{y + 15}" font-size="12" fill="#5A6478">{n}</text>')
    partes.append("</svg>")
    return "".join(partes)


def expedientes_mas_votados(filas, maximo: int = 10) -> list[tuple[str, int]]:
    cuenta: Counter = Counter()
    for f in filas:
        for exp in (f.valores[6] if len(f.valores) > 6 else "").split(","):
            exp = exp.strip()
            if exp:
                cuenta[exp] += 1
    return cuenta.most_common(maximo)


def _contar(valores) -> list[tuple[str, int]]:
    return Counter(v for v in valores if v).most_common()


def seccion_html(res) -> str:
    """El tablero, para insertar en el HTML de la búsqueda en masa de votaciones (vacío si no hay filas)."""
    filas = res.filas
    if not filas:
        return ""
    resultados = Counter((f.valores[3] or "").strip().lower() for f in filas)
    afirm = sum(n for r, n in resultados.items() if r.startswith("afirm"))
    neg = sum(n for r, n in resultados.items() if r.startswith("neg"))
    sesiones = len({f.fecha for f in filas if f.fecha})
    tarjetas = "".join(f"<div class='tarjeta'><div class='cifra'>{n}</div><div class='etq'>{t}</div></div>"
                       for n, t in ((len(filas), "votaciones"), (sesiones, "sesiones"), (afirm, "afirmativas"),
                                    (neg, "negativas")))
    mes = columnas_apiladas(por_mes(filas), "Votaciones por mes")
    leyenda = (f"<p class='secundario'><span style='color:{AFIRMATIVO}'>■</span> afirmativas "
               f"<span style='color:{NEGATIVO}'>■</span> negativas <span style='color:{OTRO}'>■</span> otras</p>")
    por_sesion = barras_horizontales(_contar(f.valores[0] for f in filas), "Votaciones por sesión (las que más tuvieron)")
    partes = ["<h2>Tablero</h2>",
              "<style>.tarjetas{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0 16px}.tarjeta{border:1px solid #B9C8DE;"
              "border-radius:6px;padding:10px 16px;min-width:110px}.cifra{font-size:28px;font-family:Georgia,serif;"
              "color:#114E9A}.etq{font-size:12px;color:#5A6478}</style>",
              f"<div class='tarjetas'>{tarjetas}</div>"]
    if mes:
        partes.append(f"<h3>Votaciones por mes</h3>{mes}{leyenda}")
    for titulo, pares, color in (("Por tipo de votación", _contar(f.valores[2] for f in filas), AFIRMATIVO),
                                 ("Por mayoría requerida", _contar(f.valores[5] for f in filas), "#27AAE1"),
                                 ("Expedientes más votados", expedientes_mas_votados(filas), AFIRMATIVO),
                                 ("Sesiones con más votaciones", None, AFIRMATIVO)):
        svg = por_sesion if pares is None else barras_horizontales(pares, titulo, color)
        if svg:
            partes.append(f"<h3>{_e(titulo)}</h3>{svg}")
    return "".join(partes)


__all__ = ["seccion_html", "por_mes", "columnas_apiladas", "barras_horizontales", "expedientes_mas_votados"]
