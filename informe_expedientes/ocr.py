"""Lectura de PDF del Senado, con OCR cuando el PDF es un escaneo.

Las notas del Poder Ejecutivo (convocatorias, envío o retiro de proyectos) llegan escaneadas: el
PDF son imágenes sin texto. Primero se intenta leer el texto del PDF; si casi no hay, se reconoce
el de las imágenes con RapidOCR (`rapidocr-onnxruntime`), que va dentro del programa y no pide
instalar nada. Si la biblioteca no está, se devuelve lo poco que tenía el PDF.
"""

from __future__ import annotations

import io

MIN_CARACTERES = 80          # menos que esto por página y se considera un escaneo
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


def texto_de_imagen(datos: bytes) -> str:
    import numpy as np
    from PIL import Image
    imagen = Image.open(io.BytesIO(datos)).convert("RGB")
    resultado, _ = _ocr()(np.array(imagen)[:, :, ::-1])
    return _renglones(resultado)


def texto_de_pdf(contenido: bytes, *, usar_ocr: bool = True) -> str:
    """Texto del PDF; páginas sin texto se reconocen con OCR (si está disponible)."""
    from pypdf import PdfReader
    lector = PdfReader(io.BytesIO(contenido))
    paginas = []
    for pagina in lector.pages:
        texto = (pagina.extract_text() or "").strip()
        if len(texto) < MIN_CARACTERES and usar_ocr:
            try:
                partes = [texto_de_imagen(i.data) for i in pagina.images]
                texto = "\n".join(p for p in [texto, *partes] if p)
            except OCRNoDisponible:
                usar_ocr = False
        paginas.append(texto)
    return "\n\f".join(paginas)


__all__ = ["texto_de_pdf", "texto_de_imagen", "disponible", "OCRNoDisponible"]
