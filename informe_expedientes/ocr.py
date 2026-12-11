"""Lectura de PDF del Senado, con OCR cuando el PDF es un escaneo.

Las notas del Poder Ejecutivo (convocatorias, envío o retiro de proyectos) llegan escaneadas: el
PDF son imágenes sin texto. Primero se intenta leer el texto del PDF; si casi no hay, se reconoce
el de las imágenes con RapidOCR (`rapidocr-onnxruntime`), que va dentro del programa y no pide
instalar nada. Si la biblioteca no está, se devuelve lo poco que tenía el PDF.
"""

from __future__ import annotations

import io
import re

MIN_CARACTERES = 80          # menos que esto por página y se considera un escaneo
VERSION = 2                  # cambia cuando cambia el algoritmo: invalida el texto guardado de lecturas anteriores
HUECO_RENGLONES = 1.5       # un blanco mayor que esto, en alturas de renglón, se vuelve a mirar
MAX_HUECOS = 6               # franjas a repasar por página
MAX_ALTO_FRANJA = 450        # px: una franja más alta es un margen, no un renglón perdido
_motor = None


class OCRNoDisponible(RuntimeError):
    """Falta la biblioteca de OCR (rapidocr-onnxruntime)."""


def _ocr():
    global _motor
    if _motor is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:
            raise OCRNoDisponible("Falta rapidocr-onnxruntime para leer PDF escaneados.") from e
        _motor = RapidOCR()
    return _motor


def disponible() -> bool:
    try:
        _ocr()
        return True
    except OCRNoDisponible:
        return False


def _renglones(resultado) -> str:
    """Une los fragmentos reconocidos en renglones, de arriba abajo y de izquierda a derecha."""
    if not resultado:
        return ""
    cajas = []
    for caja, texto, _conf in resultado:
        ys = [p[1] for p in caja]
        xs = [p[0] for p in caja]
        cajas.append((sum(ys) / 4, min(xs), max(ys) - min(ys), texto))
    cajas.sort()
    renglones: list[list[tuple[float, str]]] = []
    ultimo_y = None
    for y, x, alto, texto in cajas:
        if ultimo_y is not None and abs(y - ultimo_y) <= max(alto, 8) * 0.6:
            renglones[-1].append((x, texto))
        else:
            renglones.append([(x, texto)])
        ultimo_y = y
    return "\n".join(" ".join(t for _, t in sorted(r)) for r in renglones)


def _marco(caja) -> tuple[float, float, float, float]:
    """(izquierda, arriba, derecha, abajo) de una caja de cuatro puntos."""
    xs, ys = [p[0] for p in caja], [p[1] for p in caja]
    return min(xs), min(ys), max(xs), max(ys)


def _huecos(resultado, alto_pagina: float) -> list[tuple[float, float, float]]:
    """Franjas verticales con demasiado espacio en blanco entre renglones: (desde, hasta, alto de renglón).

    El detector de RapidOCR es sensible a la resolución y a veces se saltea renglones enteros, y con eso un
    asunto de la convocatoria (en el PE-366/26, el «10.»). Un salto mucho mayor que el interlineado es la
    marca de un renglón perdido: esa franja se vuelve a reconocer por separado."""
    marcos = sorted((_marco(c) for c, _t, _s in resultado or []), key=lambda m: m[1])
    if len(marcos) < 3:
        return []
    altos = sorted(b - a for _l, a, _r, b in marcos)
    alto = altos[len(altos) // 2]
    if alto <= 0:
        return []
    huecos, abajo = [], marcos[0][3]
    for _l, arriba, _r, fondo in marcos[1:]:
        if arriba - abajo > HUECO_RENGLONES * alto:
            huecos.append((abajo, arriba, alto))
        abajo = max(abajo, fondo)
    return huecos[:MAX_HUECOS]


def _ya_leida(caja, cajas) -> bool:
    """¿El centro de la caja cae dentro de un renglón ya reconocido?"""
    izq, arr, der, aba = _marco(caja)
    cx, cy = (izq + der) / 2, (arr + aba) / 2
    return any(i <= cx <= d and a <= cy <= b for i, a, d, b in map(_marco, (c for c, _t, _s in cajas)))


def _reconocer(imagen, repasar: bool = True) -> list:
    """Reconoce la imagen y, si se pide, vuelve a mirar recortadas las franjas donde el detector dejó un hueco."""
    import numpy as np
    motor = _ocr()
    resultado = list(motor(np.array(imagen)[:, :, ::-1])[0] or [])
    for desde, hasta, alto in (_huecos(resultado, imagen.height) if repasar else []):
        y0, y1 = max(0, int(desde - 1.2 * alto)), min(imagen.height, int(hasta + 1.2 * alto))
        if y1 - y0 > MAX_ALTO_FRANJA:
            continue
        franja = motor(np.array(imagen.crop((0, y0, imagen.width, y1)))[:, :, ::-1])[0] or []
        for caja, texto, confianza in franja:
            caja = [[p[0], p[1] + y0] for p in caja]
            if not _ya_leida(caja, resultado):
                resultado.append((caja, texto, confianza))
    return resultado


def texto_de_imagen(datos: bytes, repasar: bool = True) -> str:
    from PIL import Image
    return _renglones(_reconocer(Image.open(io.BytesIO(datos)).convert("RGB"), repasar))


def texto_de_pdf(contenido: bytes, *, usar_ocr: bool = True, repasar: bool = True,
                 solo: set[int] | None = None, previo: list[str] | None = None) -> str:
    """Texto del PDF; páginas sin texto se reconocen con OCR (si está disponible).

    `repasar` vuelve a mirar los huecos entre renglones: casi duplica el tiempo, por eso se lee primero sin
    repasar. Con `solo` y `previo` se vuelven a leer únicamente esas páginas y el resto se toma del texto anterior."""
    from pypdf import PdfReader
    lector = PdfReader(io.BytesIO(contenido))
    paginas = []
    for n, pagina in enumerate(lector.pages):
        if solo is not None and previo is not None and n not in solo and n < len(previo):
            paginas.append(previo[n])
            continue
        texto = (pagina.extract_text() or "").strip()
        if len(texto) < MIN_CARACTERES and usar_ocr:
            try:
                partes = [texto_de_imagen(i.data, repasar) if not repasar else texto_de_imagen(i.data)
                          for i in pagina.images]
                texto = "\n".join(p for p in [texto, *partes] if p)
            except OCRNoDisponible:
                usar_ocr = False
        paginas.append(texto)
    return "\n\f".join(paginas)


def repasar_anexo(contenido: bytes, texto: str) -> str:
    """Segunda lectura, con repaso de huecos, de las páginas del anexo (desde «TEMAS PARA LAS…» hasta el final)."""
    paginas = texto.split("\n\f")
    desde = next((n for n, p in enumerate(paginas) if "TEMASPARALAS" in re.sub(r"\s+", "", p.upper())), None)
    if desde is None:
        return texto
    return texto_de_pdf(contenido, repasar=True, solo=set(range(desde, len(paginas))), previo=paginas)


__all__ = ["texto_de_pdf", "repasar_anexo", "texto_de_imagen", "disponible", "OCRNoDisponible"]


