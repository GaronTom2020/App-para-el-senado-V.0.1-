"""Mensajes y notas del Poder Ejecutivo: qué comunican y qué expedientes nombran.

Una nota del PE (convocatoria a sesiones extraordinarias, envío o retiro de un proyecto, etc.)
no dice nada en su ficha: el contenido está en el PDF, casi siempre escaneado. Se lee el PDF
(con OCR si hace falta), se reconoce de qué tipo de mensaje se trata y se extraen los
expedientes que nombra, para mostrarlos como relacionados y completar el análisis.

El texto que sale del OCR pierde espacios y tildes, por eso todo se compara sin espacios y sin acentos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config, convocatoria as convocatoria_mod, ocr
from .cliente import Cliente, ErrorRed
from .identificador import IdExpediente, encontrar
from .util import normalizar

CONVOCATORIA, ENVIO, RETIRO, OTRO = "convocatoria", "envio", "retiro", "otro"
NOMBRES = {
    CONVOCATORIA: "Convocatoria a sesiones extraordinarias",
    ENVIO: "Envío de proyecto",
    RETIRO: "Retiro de proyecto",
    OTRO: "Mensaje del Poder Ejecutivo",
}
ORIGENES_DE_MENSAJES = ("PE", "JGM")

_MENSAJE_N = re.compile(r"MENSAJE\s*(?:N[°ºO]?\s*)?(\d{1,4})\s*/\s*(\d{4}|\d{2})")


@dataclass
class Mensaje:
    tipo: str = OTRO
    numero: str | None = None                      # «318/2026», el del Mensaje que acompaña la nota
    convocatoria: convocatoria_mod.Convocatoria | None = None
    citados: list[tuple[IdExpediente, str]] = field(default_factory=list)   # expediente → cómo lo nombra
    leido_con_ocr: bool = False
    avisos: list[str] = field(default_factory=list)

    @property
    def nombre(self) -> str:
        return NOMBRES[self.tipo]


def _sin_espacios(texto: str) -> str:
    return re.sub(r"\s+", "", normalizar(texto))


def clasificar(texto: str) -> str:
    t = _sin_espacios(texto)
    if "SESIONESEXTRAORDINARIAS" in t and ("CONVOCA" in t or "TEMASPARA" in t):
        return CONVOCATORIA
    if re.search(r"RETIR(A|O|AR|E|AN|ADO)", t) and "PROYECTO" in t:
        return RETIRO
    if re.search(r"PROYECTODELEY", t) and re.search(r"REMIT|ENVI[OA]|SOMET|ACOMPA", t):
        return ENVIO
    return OTRO


def analizar(texto: str) -> Mensaje:
    """Interpreta el texto de una nota o mensaje del PE."""
    m = Mensaje(tipo=clasificar(texto))
    n = _MENSAJE_N.search(re.sub(r"\s+", "", normalizar(texto)))
    if n:
        m.numero = f"{int(n.group(1))}/{n.group(2)}"
    if m.tipo == CONVOCATORIA:
        m.convocatoria = convocatoria_mod.leer_anexo(texto)
        faltan = convocatoria_mod.ordinales_faltantes(m.convocatoria)
        if faltan:
            m.avisos.append("No se pudo leer el asunto " + ", ".join(map(str, faltan)) + " del anexo "
                            "(el escaneo no se reconoció del todo): revisalo en el PDF.")
        for a in m.convocatoria.asuntos:
            if a.expediente_senado:
                m.citados.append((a.expediente_senado, f"asunto {a.orden} de la convocatoria a sesiones extraordinarias"))
    else:
        propios = {i.corto for i, _ in m.citados}
        for _pos, ident in encontrar(texto):
            if ident.corto not in propios:
                m.citados.append((ident, f"nombrado en {'el retiro' if m.tipo == RETIRO else 'el envío' if m.tipo == ENVIO else 'el mensaje'}"))
    return m


def leer_pdf(cliente: Cliente, url: str, avisar=lambda *a, **k: None) -> Mensaje | None:
    """Baja el PDF de la nota, lo lee (con OCR si es un escaneo) y lo analiza."""
    try:
        contenido = cliente.get(url, binario=True, ttl=config.TTL_NOTA_ANTIGUA).contenido or b""
    except ErrorRed as e:
        avisar("advertencia", f"No se pudo bajar el PDF del mensaje del Poder Ejecutivo: {e}")
        return None
    try:
        from pypdf import PdfReader
        import io
        hay_texto = any(len((p.extract_text() or "").strip()) >= ocr.MIN_CARACTERES
                        for p in PdfReader(io.BytesIO(contenido)).pages)
        if not hay_texto:
            avisar("etapa", "Leyendo el mensaje escaneado (OCR); puede tardar un minuto…")
        texto = ocr.texto_de_pdf(contenido)
    except Exception as e:  # noqa: BLE001 - PDF ilegible: el informe sigue sin el mensaje
        avisar("advertencia", f"No se pudo leer el PDF del mensaje del Poder Ejecutivo: {type(e).__name__}: "
               f"{str(e)[:200]}")
        return None
    if not texto.strip():
        avisar("advertencia", "El PDF del mensaje del Poder Ejecutivo es un escaneo y no se pudo reconocer su texto: "
               "esta versión del programa no tiene el reconocimiento de texto (OCR) o no pudo usarlo.")
        return None
    mensaje = analizar(texto)
    mensaje.leido_con_ocr = not hay_texto
    return mensaje


def es_mensaje_del_pe(ficha) -> bool:
    """¿La ficha es de una nota del Poder Ejecutivo con PDF para leer?"""
    return bool(ficha.id.origen in ORIGENES_DE_MENSAJES and ficha.texto_original and ficha.texto_original.url)


__all__ = ["Mensaje", "analizar", "clasificar", "leer_pdf", "es_mensaje_del_pe", "NOMBRES",
           "CONVOCATORIA", "ENVIO", "RETIRO", "OTRO"]
