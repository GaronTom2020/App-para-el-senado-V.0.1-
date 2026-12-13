"""Convocatoria a sesiones extraordinarias: los asuntos que declara el decreto del Poder Ejecutivo.

El Ejecutivo comunica la convocatoria con una nota (PE-366/26: «remite el Mensaje N° 318/2026»), el
mensaje, el decreto y un anexo con los «temas para las sesiones extraordinarias». El anexo numera
cada asunto y lo identifica de maneras distintas:

    1. Proyecto de Ley de Defensa de la Soberanía Nacional (Msje. PEN 275/26, Expediente Diputados 10-PE-2026).
    3. … («Súper RIGI») (Msje. PEN 181/26, Exp. Senado CD 6-2026).
    4. (CD-0108) Proyecto de Ley de Reforma Electoral Integral (Msje. PEN 110/26, Exp. 0083-S-2026).
    7. Proyecto de Ley de Combate Contra el Juego Ilegal (Exp. Senado 2044-S-26).
    9. Proyecto de Ley de Fortalecimiento … a ser enviado por el PODER EJECUTIVO NACIONAL.

Los escaneos de la nota no tienen texto: este módulo lee el texto del anexo ya transcripto. Cada
asunto trae su ordinal, su título, el mensaje del Ejecutivo, el expediente del Senado (si ya ingresó),
el de Diputados (que usa otra numeración, por eso va aparte) y si todavía no fue enviado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .identificador import ErrorIdentificador, IdExpediente, parsear

# «0083-S-2026» · «2044-S-26» · «1-CD-26»
_NUMERO_ORIGEN_ANIO = re.compile(r"(?<![\d/])(\d{1,5})\s*-\s*(S|CD|PE|JGM|OVD?|P)\s*-\s*(\d{4}|\d{2})(?!\d)", re.I)
# «CD 6-2026» (origen primero, con guion entre número y año)
_ORIGEN_NUMERO_ANIO = re.compile(r"(?<![A-Z\d])(CD|PE|JGM|S)\s+(\d{1,5})\s*-\s*(\d{4}|\d{2})(?!\d)", re.I)
_MENSAJE = re.compile(r"\bMsje\.?\s*(?P<origen>PEN|PE|JGM)?\s*(?P<num>\d{1,4})\s*/\s*(?P<anio>\d{2,4})", re.I)
_ORDINAL_FINAL = re.compile(r"(?<![\d/])(\d{1,2})\s*\.\s*$")
_DIPUTADOS = re.compile(r"Diputados\s*(\d{1,5}\s*-\s*[A-Z]{1,4}\s*-\s*\d{2,4})", re.I)
_ENCABEZADO = re.compile(r"^\s*(?P<ord>\d{1,2})\s*[.)]\s*(?P<texto>\S.*)$")
_A_ENVIAR = re.compile(r"\ba\s*ser\s*enviad[oa]s?|\ba\s*enviarse|\ba\s*remitirse|(?<!lo )\brequieran", re.I)
_PARENTESIS = re.compile(r"\(([^()]*)\)")
_ETIQUETA_CD = re.compile(r"^\(\s*CD\s*-?\s*(?P<num>\d{1,5})(?:\s*/\s*(?P<anio>\d{2,4}))?\s*\)\s*", re.I)
_VIGENCIA = re.compile(r"desde\s*el\s*(?P<desde>[^\s]{1,3})\s*y\s*hasta\s*el\s*(?P<dia>\d{1,2})\s*de\s*"
                       r"(?P<mes>[a-záéíóú]+)\s*de\s*(?P<anio>\d{4})", re.I)
_INICIO_ANEXO = re.compile(r"TEMAS\s*PARA\s*LAS", re.I)
_COLA_HUERFANA = re.compile(r"NACIONAL\.?\s+(?P<cola>(?:PODER\s*)?EJECUTIVO\s*NACIONAL\.?)\s*$", re.I)


@dataclass
class AsuntoConvocatoria:
    orden: int
    titulo: str
    mensaje: str | None = None                 # «PEN 275/26» / «JGM 43/26»
    expediente_senado: IdExpediente | None = None
    expediente_diputados: str | None = None    # «10-PE-2026», numeración de la Cámara de Diputados
    etiqueta_diputados: str | None = None      # «CD-0108», el código que antepone el anexo
    a_enviar: bool = False                     # todavía no ingresó: «a ser enviado por el PEN»
    texto: str = ""                            # el renglón completo, tal como figura en el anexo
    solo_verificar: bool = False               # (compatibilidad con resolucion: un asunto del anexo sí se corrige)
    resto_huerfano: str = ""                   # cola de un renglón siguiente que el OCR perdió («EJECUTIVO NACIONAL.»)

    @property
    def clave(self) -> str:
        return self.expediente_senado.corto if self.expediente_senado else f"asunto {self.orden}"

    @property
    def estado(self) -> str:
        """Qué se sabe del asunto en el Senado, dicho en una frase (para el informe y el registro)."""
        if self.expediente_senado:
            return f"expediente del Senado {self.expediente_senado.corto}"
        if self.a_enviar:
            return "a ser enviado por el Poder Ejecutivo: todavía no está disponible"
        if self.expediente_diputados:
            return f"tramita en Diputados ({self.expediente_diputados}); todavía sin expediente del Senado"
        return "sin expediente identificado en el anexo"


@dataclass
class Convocatoria:
    asuntos: list[AsuntoConvocatoria] = field(default_factory=list)
    desde: str | None = None                   # «1° de diciembre de 2026»
    hasta: str | None = None

    @property
    def expedientes_senado(self) -> list[IdExpediente]:
        return [a.expediente_senado for a in self.asuntos if a.expediente_senado]

    @property
    def a_enviar(self) -> list[AsuntoConvocatoria]:
        return [a for a in self.asuntos if a.a_enviar]


def _id_senado(trozo: str) -> IdExpediente | None:
    """El expediente del Senado nombrado en el trozo, o None."""
    candidatos = [(m.start(), m.group(2), m.group(1), m.group(3)) for m in _NUMERO_ORIGEN_ANIO.finditer(trozo)]
    candidatos += [(m.start(), m.group(1), m.group(2), m.group(3)) for m in _ORIGEN_NUMERO_ANIO.finditer(trozo)]
    for _, origen, numero, anio in sorted(candidatos):
        try:
            return parsear(f"{origen.upper()}-{int(numero)}/{anio}")
        except ErrorIdentificador:
            continue
    return None


def _items_con_ordinal_al_final(texto: str) -> list[tuple[int, str]]:
    """Variante de los PDF con texto propio (GDE): el número va al final del renglón, «…del Estado.1.», y el
    texto de cada asunto lo precede. Se admite un salto corto en la numeración, como en la otra variante."""
    items: list[tuple[int, str]] = []
    buffer: list[str] = []
    lineas = (texto or "").splitlines()
    for k, linea in enumerate(lineas):
        linea = linea.strip()
        if k == 0 and _INICIO_ANEXO.search(linea):
            continue                                          # el rótulo «TEMAS PARA LAS SESIONES…»
        if not linea or normalizar_corto(linea).startswith("DIGITALLYSIGNED"):
            continue
        m = _ORDINAL_FINAL.search(linea)
        esperado = items[-1][0] + 1 if items else 1
        if m and 0 <= int(m.group(1)) - esperado <= 2:
            buffer.append(linea[:m.start()].strip())
            texto_item = re.sub(r"\s+", " ", " ".join(x for x in buffer if x)).strip()
            if texto_item:
                items.append((int(m.group(1)), texto_item))
            buffer = []
        else:
            buffer.append(linea)
    return items


def normalizar_corto(texto: str) -> str:
    return re.sub(r"\s+", "", texto).upper()


def _items(texto: str) -> list[tuple[int, str]]:
    """Los renglones numerados del anexo, con las líneas de continuación unidas."""
    delante = _items_con_ordinal_al_principio(texto)
    if len(delante) >= 2:
        return delante
    detras = _items_con_ordinal_al_final(texto)
    return detras if len(detras) > len(delante) else delante


def _items_con_ordinal_al_principio(texto: str) -> list[tuple[int, str]]:
    items: list[tuple[int, list[str]]] = []
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        m = _ENCABEZADO.match(linea)
        # El OCR puede saltearse un renglón entero: se admite un salto corto en la numeración.
        if m and (not items or 0 < int(m.group("ord")) - items[-1][0] <= 3):
            items.append((int(m.group("ord")), [m.group("texto").strip()]))
        elif items:
            items[-1][1].append(linea)
    return [(n, re.sub(r"\s+", " ", " ".join(partes)).strip()) for n, partes in items]


def _asunto(orden: int, texto: str) -> AsuntoConvocatoria:
    asunto = AsuntoConvocatoria(orden=orden, titulo=texto, texto=texto)
    # Si el OCR perdió el renglón siguiente, a veces queda su cola pegada: «… PODER EJECUTIVO NACIONAL. EJECUTIVO NACIONAL.»
    cola = _COLA_HUERFANA.search(texto)
    if cola:
        asunto.resto_huerfano = cola.group("cola").strip()
        texto = texto[:cola.start("cola")].rstrip()
        asunto.texto = texto
    cuerpo = texto
    etiqueta = _ETIQUETA_CD.match(cuerpo)
    if etiqueta:
        asunto.etiqueta_diputados = f"CD-{etiqueta.group('num')}" + (f"/{etiqueta.group('anio')}" if etiqueta.group("anio") else "")
        cuerpo = cuerpo[etiqueta.end():]
    # Los datos de identificación van entre paréntesis; el título es lo que queda sin ellos.
    titulo = cuerpo
    for p in _PARENTESIS.finditer(cuerpo):
        dentro = p.group(1)
        mensaje = _MENSAJE.search(dentro)
        diputados = _DIPUTADOS.search(dentro)
        senado = None if diputados else _id_senado(dentro)
        if mensaje:
            origen = "JGM" if (mensaje.group("origen") or "").upper() == "JGM" else "PEN"
            asunto.mensaje = f"{origen} {int(mensaje.group('num'))}/{mensaje.group('anio')[-2:]}"
        if diputados:
            asunto.expediente_diputados = re.sub(r"\s+", "", diputados.group(1)).upper()
        if senado:
            asunto.expediente_senado = senado
        if mensaje or diputados or senado:
            titulo = titulo.replace(p.group(0), "")
    asunto.titulo = re.sub(r"\s+", " ", titulo).strip(" .;,")
    asunto.a_enviar = bool(_A_ENVIAR.search(cuerpo)) and not (asunto.expediente_senado or asunto.mensaje)
    return asunto


def leer_anexo(texto: str) -> Convocatoria:
    """Interpreta el anexo del decreto. Si el texto incluye el decreto, toma también la vigencia."""
    texto = texto or ""
    anexo = list(_INICIO_ANEXO.finditer(texto))
    conv = Convocatoria(asuntos=[_asunto(n, t) for n, t in _items(texto[anexo[-1].start():] if anexo else texto)])
    m = _VIGENCIA.search(texto)
    if m:
        fin = f"{m.group('mes').lower()} de {m.group('anio')}"
        conv.hasta = f"{m.group('dia')} de {fin}"
        conv.desde = f"{m.group('desde')} de {fin}"
    return conv


def ordinales_faltantes(conv: Convocatoria) -> list[int]:
    """Números del anexo que no se leyeron (el OCR puede perder un renglón)."""
    if not conv.asuntos:
        return []
    leidos = {a.orden for a in conv.asuntos}
    return [n for n in range(1, max(leidos) + 1) if n not in leidos]


def resto_de_faltante(conv: Convocatoria, orden: int) -> str:
    """Lo poco que quedó legible de un renglón perdido: la cola pegada al asunto anterior, si la hay."""
    previo = next((a for a in conv.asuntos if a.orden == orden - 1), None)
    return previo.resto_huerfano if previo else ""


def es_convocatoria(texto: str) -> bool:
    """¿El texto declara una convocatoria a sesiones extraordinarias?"""
    return bool(re.search(r"sesiones\s*extraordinarias", texto or "", re.I))


__all__ = ["AsuntoConvocatoria", "Convocatoria", "leer_anexo", "es_convocatoria", "ordinales_faltantes",
           "resto_de_faltante"]


