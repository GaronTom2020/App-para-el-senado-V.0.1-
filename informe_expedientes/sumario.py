"""Sumario de un proyecto: una lectura mecánica de su articulado y de sus fundamentos.

No usa inteligencia artificial ni servicios externos: aplica reglas fijas sobre el texto (el del
proyecto o el del dictamen de la orden del día). Extrae lo que casi todo proyecto dice de la misma
manera: qué tipo de proyecto es, su objeto (el artículo 1), qué hace cada artículo según el verbo con
que empieza («Créase», «Modifícase», «Derógase»…), qué leyes toca, y los plazos y montos que fija.

`sumariar(texto)` recibe el texto ya extraído y devuelve un `Sumario`; no sabe de qué informe viene,
así que lo pueden usar el informe de un expediente, el temático y el de sesión.
El resultado es una lectura automática: quien lo use debe decirlo y enlazar la fuente.
"""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from pathlib import Path

from . import config
from .cliente import ArchivoDemasiadoGrande, Cancelado

AVISO = "Lectura automática del texto del proyecto: antes de usarla en un trámite oficial, verificala en la fuente."
LARGO_OBJETO = 320
LARGO_FUNDAMENTOS = 360

# Verbo con que empieza un artículo → cómo se informa. El orden es el de aparición en el resumen.
_VERBOS = [
    (r"Cr[eé]ase|Cr[eé]anse", "crea"),
    (r"Instit[uú]yese|Instit[uú]yense", "instituye"),
    (r"Establ[eé]cese|Establ[eé]cense", "establece"),
    (r"Modif[ií]case|Modif[ií]canse", "modifica"),
    (r"Sust[ií]t[uú]yese|Sust[ií]t[uú]yense", "sustituye"),
    (r"Incorp[oó]rase|Incorp[oó]ranse", "incorpora"),
    (r"Der[oó]gase|Der[oó]ganse", "deroga"),
    (r"Pr[oó]rrogase|Pr[oó]rroganse", "prorroga"),
    (r"Susp[eé]ndese|Susp[eé]ndense", "suspende"),
    (r"Ex[ií]mese|Ex[ií]mense", "exime"),
    (r"Autor[ií]zase|Autor[ií]zanse", "autoriza"),
    (r"Fac[uú]ltase", "faculta"),
    (r"Adh[ií]erese", "adhiere"),
    (r"Apru[eé]base|Apru[eé]banse", "aprueba"),
    (r"Decl[aá]rase|Decl[aá]ranse|Declarar", "declara"),
    (r"Inv[ií]tase|Inv[ií]tanse", "invita"),
    (r"Solicitar|Solicitase|Sol[ií]citase", "solicita"),
    (r"Expresar", "expresa"),
    (r"Instar", "insta"),
    (r"Rendir", "rinde homenaje"),
    (r"Reconocer", "reconoce"),
    (r"Convocar", "convoca"),
]
_RE_VERBOS = [(re.compile(rf"^(?:{p})\b"), nombre) for p, nombre in _VERBOS]
# Los que cambian una ley existente: las leyes citadas en esos artículos son «las que toca».
_TOCAN = {"modifica", "sustituye", "incorpora", "deroga", "prorroga", "suspende", "exime"}

_RE_ENCABEZADO_ANIO = re.compile(r"[“\"]\s*\d{4}\s*-\s*A[ÑN]O[^”\"]{3,120}[”\"]", re.I)
_RE_TIPO = re.compile(r"\bPROYECTO\s+DE\s+(LEY|RESOLUCI[ÓO]N|DECLARACI[ÓO]N|COMUNICACI[ÓO]N)\b")
_RE_ARTICULO = re.compile(r"(?<![\wá-ú])(?:Art[íi]culo|ART[ÍI]CULO|Art\.)\s+(\d{1,3})\s*(?:bis|ter)?\s*[°º˚o]?\s*[-–—.:]*\s*")
_RE_LEY = re.compile(r"\b(Ley|Decreto(?:-Ley)?|DNU)\s+(?:Nacional\s+)?(?:N[°º˚.]*\s*)?(\d{1,2}\.\d{3}(?:/\d{2,4})?|\d{3,6}(?:/\d{2,4})?)",
                     re.I)
_RE_MONTO = re.compile(r"(?:\$|U\$S|USD)\s?\d[\d.,]*(?:\s*(?:mil\s+)?(?:millones|billones))?", re.I)
_RE_PLAZO = re.compile(r"(?:\b\w+(?:\s+y\s+\w+)?\s*)?\((\d{1,4})\)\s*(d[ií]as(?:\s+h[aá]biles|\s+corridos)?|meses|a[ñn]os)"
                       r"|(?<![\d.(])\b(\d{1,4})\s+(d[ií]as(?:\s+h[aá]biles|\s+corridos)?|meses|a[ñn]os)\b", re.I)
_RE_ORGANISMO = re.compile(
    r"\b((?:Ministerio|Secretar[ií]a|Banco|Instituto|Agencia|Administraci[oó]n|Comisi[oó]n|Consejo|Direcci[oó]n|"
    r"Superintendencia|Autoridad|Ente|Defensor[ií]a|Sindicatura|Fondo)\s+(?:Nacional\s+)?(?:de\s+(?:la\s+|los\s+|las\s+)?|del\s+)"
    r"[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+(?:de\s+(?:la\s+|los\s+|las\s+)?|del\s+|y\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+){0,3})")
_RE_FUNDAMENTOS = re.compile(r"\bFUNDAMENTOS\b|\bFundamentos\b(?=\s*\.?\s*(?:Se[ñn]or|$))")


@dataclass
class Sumario:
    tipo: str = ""                                  # «proyecto de ley», «proyecto de resolución»…
    articulos: int = 0
    objeto: str = ""                                # lo que dice el artículo 1
    acciones: list[tuple[str, list[str]]] = field(default_factory=list)   # [(«crea», ['3', '4']), …]
    leyes_que_toca: list[str] = field(default_factory=list)               # «Ley 24.156»
    leyes_citadas: list[str] = field(default_factory=list)                # las demás
    plazos: list[str] = field(default_factory=list)
    montos: list[str] = field(default_factory=list)
    organismos: list[str] = field(default_factory=list)
    fundamentos: str = ""
    # Solo si el texto es un dictamen de comisión (orden del día):
    dictamen_sobre: str = ""                        # «proyecto de ley venido en revisión, por el que se establece…»
    comisiones: str = ""
    consejo: str = ""                               # «la aprobación del proyecto…»
    disidencias: list[str] = field(default_factory=list)
    fuentes: list[tuple[str, str]] = field(default_factory=list)    # [(«Texto original (PDF)», url), …]

    @property
    def vacio(self) -> bool:
        return not (self.objeto or self.acciones or self.fundamentos or self.consejo)

    def texto_dictamen(self) -> str:
        if not self.consejo:
            return ""
        if self.comisiones:
            plural = " y de " in self.comisiones or "," in self.comisiones
            nombres = re.sub(r"^Comisi[oó]n(?:es)?\s+(?:de\s+)?", "", self.comisiones)
            frase = (f"Las comisiones de {nombres} aconsejan " if plural else f"La comisión de {nombres} aconseja ")
        else:
            frase = "El dictamen aconseja "
        frase += self.consejo + "."
        if self.dictamen_sobre:
            frase += f" Dictamen sobre el {self.dictamen_sobre.rstrip('.')}."
        if self.disidencias:
            frase += " En disidencia " + "; ".join(self.disidencias) + "."
        return frase

    def acciones_texto(self) -> str:
        from .votaciones import rango
        partes = []
        for verbo, arts in self.acciones:
            partes.append(f"{verbo} (art. {rango(arts)})" if len(arts) == 1 else f"{verbo} (arts. {rango(arts)})")
        return "; ".join(partes)

    def texto(self, con_fundamentos: bool = True) -> str:
        """El sumario en prosa corta, listo para pegar en un informe."""
        if self.vacio:
            return ""
        tipo = self.tipo.capitalize() if self.tipo else "Proyecto"
        cabeza = f"{tipo} de {self.articulos} artículos." if self.articulos > 1 else \
            (f"{tipo} de un solo artículo." if self.articulos == 1 else f"{tipo}.")
        partes = [cabeza] if self.articulos or self.tipo else []
        if self.consejo:
            partes.append(self.texto_dictamen())
        if self.objeto:
            partes.append(f"Objeto: {self.objeto}")
        if self.acciones:
            partes.append(f"Dispone: {self.acciones_texto()}.")
        if self.leyes_que_toca:
            partes.append(f"Toca {', '.join(self.leyes_que_toca)}.")
        fija = []
        if self.plazos:
            fija.append("plazos de " + ", ".join(self.plazos))
        if self.montos:
            fija.append("montos de " + ", ".join(self.montos))
        if fija:
            partes.append("Fija " + " y ".join(fija) + ".")
        if self.organismos:
            partes.append("Intervienen: " + ", ".join(self.organismos) + ".")
        if con_fundamentos and self.fundamentos:
            partes.append(f"Fundamentos: {self.fundamentos}")
        return " ".join(partes)


# ===================================================================== lectura

def limpiar_texto(texto: str) -> str:
    """Una sola línea, sin espacios dobles ni el encabezado «2026 – Año de…» que se repite en cada página."""
    t = _RE_ENCABEZADO_ANIO.sub(" ", texto or "")
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)          # palabras cortadas al final del renglón
    return re.sub(r"\s+", " ", t).strip()


def _recortar(texto: str, largo: int) -> str:
    texto = texto.strip()
    if len(texto) <= largo:
        return texto
    corte = texto[:largo]
    ultimo = max(corte.rfind(". "), corte.rfind("; "))
    return (corte[:ultimo + 1] if ultimo > largo * 0.5 else corte.rsplit(" ", 1)[0] + "…").strip()


def _oraciones(texto: str) -> list[str]:
    # No corta en «Art. 5», «N°», «Nº» ni en números con punto (24.156). Cada oración conserva su punto.
    return [o.strip() for o in re.split(r"(?<=[a-zá-ú\)]\.)\s+(?=[A-ZÁÉÍÓÚ])", texto) if o.strip()]


def separar_articulos(texto: str) -> list[tuple[int, str]]:
    """[(1, «Objeto. La presente…»), (2, …)]. Solo toma los encabezados que siguen la numeración 1, 2, 3…"""
    esperado, marcas = 1, []
    for m in _RE_ARTICULO.finditer(texto):
        n = int(m.group(1))
        if n == esperado:
            marcas.append((n, m.start(), m.end()))
            esperado += 1
    salida = []
    for i, (n, _inicio, fin) in enumerate(marcas):
        hasta = marcas[i + 1][1] if i + 1 < len(marcas) else len(texto)
        salida.append((n, texto[fin:hasta].strip()))
    return salida


def _sin_titulo(cuerpo: str) -> str:
    """«Objeto. La presente ley…» → «La presente ley…» (el título corto del artículo)."""
    m = re.match(r"^([A-ZÁÉÍÓÚ][\wáéíóúñ ,/]{2,40}?)\.\s+(?=[A-ZÁÉÍÓÚ])", cuerpo)
    if m and not re.match(r"^(La|El|Los|Las|Se|Un|Una|Toda|Todo|Cr[eé]ase|Decl[aá]rase)\b", m.group(1)):
        return cuerpo[m.end():]
    return cuerpo


def _verbo(cuerpo: str) -> str | None:
    c = _sin_titulo(cuerpo)
    for patron, nombre in _RE_VERBOS:
        if patron.match(c):
            return nombre
    return None


def _formato_ley(m: re.Match) -> str:
    clase = {"ley": "Ley", "dnu": "DNU"}.get(m.group(1).lower(), "Decreto")
    numero = m.group(2)
    if re.fullmatch(r"\d{4,6}", numero):                    # 24156 → 24.156
        numero = f"{int(numero):,}".replace(",", ".")
    return f"{clase} {numero}"


def _sin_repetidos(items) -> list[str]:
    return list(dict.fromkeys(items))


def _plazo(m: re.Match) -> str:
    n, unidad = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    return f"{n} {unidad.lower().replace('dias', 'días')}"


def _fundamentos(texto: str) -> str:
    m = _RE_FUNDAMENTOS.search(texto)
    if not m:
        return ""
    resto = re.sub(r"^\W*(?:Se[ñn]or(?:a)?\s+Presidente(?:/a)?\s*:?)\s*", "", texto[m.end():].lstrip(" .:"))
    oraciones = _oraciones(resto)
    elegidas, largo = [], 0
    for o in oraciones[:6]:
        if len(o) < 25:
            continue
        elegidas.append(o)
        largo += len(o)
        if largo >= 160:
            break
    return _recortar(" ".join(elegidas), LARGO_FUNDAMENTOS)


_RE_CABECERA_OD = re.compile(
    r"SUMARIO\s+(?P<comisiones>COMISI[ÓO]N(?:ES)?\s+.+?)\s+(?P<que>Dictamen\s+.+?)\.?\s*\((?P<exps>[^)]+)\)\s+DICTAMEN\s+DE\s+COMISI[ÓO]N")
_RE_CONSEJO = re.compile(r"\baconsejan?\s+(?P<c>[^:.]{5,160})")
_RE_DISIDENCIA = re.compile(r"En\s+disidencia\s+(?P<como>parcial|total):\s*(?P<quienes>[^.]{3,200})\.", re.I)


def _dictamen(t: str, s: Sumario) -> None:
    """Datos de un dictamen de comisión (orden del día): qué aconseja, quién disiente, qué comisiones."""
    m = _RE_CABECERA_OD.search(t)
    if m:
        s.dictamen_sobre = re.sub(r"^Dictamen\s+(?:en|sobre)\s+(?:el\s+)?", "", m.group("que")).strip()
        s.comisiones = m.group("comisiones").title().replace(" Y ", " y ").replace(" De ", " de ") \
            .replace(" Del ", " del ").replace(" Y De ", " y de ")
    c = _RE_CONSEJO.search(t)
    if c:
        consejo = c.group("c").strip()
        if re.search(r"del siguiente$|el siguiente$", consejo):
            consejo = "la aprobación de un texto propio de las comisiones"
        elif consejo.startswith("la aprobaci"):
            consejo = re.sub(r"^la aprobaci[oó]n del (proyecto)", r"la aprobación del \1", consejo)
        s.consejo = consejo
    d = _RE_DISIDENCIA.findall(t)
    s.disidencias = [f"{como.lower()}: {quienes.strip()}" for como, quienes in d]


def sumariar(texto: str) -> Sumario:
    """Lee el texto de un proyecto o de un dictamen y arma su sumario. Sin texto útil, devuelve uno vacío."""
    t = limpiar_texto(texto)
    s = Sumario()
    if not t:
        return s
    m = _RE_TIPO.search(t)
    if m:
        s.tipo = f"proyecto de {m.group(1).lower()}"
    cuerpo_proyecto = t[m.end():] if m else t
    fundamentos_pos = _RE_FUNDAMENTOS.search(cuerpo_proyecto)
    articulado = cuerpo_proyecto[:fundamentos_pos.start()] if fundamentos_pos else cuerpo_proyecto
    arts = separar_articulos(articulado)
    # El último artículo es siempre «De forma» / «Comuníquese al Poder Ejecutivo»: no cuenta como medida.
    s.articulos = len(arts)
    if arts:
        primero = _sin_titulo(arts[0][1])
        oraciones = _oraciones(primero)
        objeto = oraciones[0] if oraciones else primero
        if len(objeto) < 90 and len(oraciones) > 1:
            objeto += " " + oraciones[1]
        objeto = _recortar(objeto, LARGO_OBJETO)
        s.objeto = objeto if objeto.endswith(("…", ".")) else objeto + "."
    por_verbo: dict[str, list[str]] = {}
    tocan, citadas = [], []
    for n, cuerpo in arts:
        verbo = _verbo(cuerpo)
        if verbo:
            por_verbo.setdefault(verbo, []).append(str(n))
        leyes = [_formato_ley(x) for x in _RE_LEY.finditer(cuerpo)]
        (tocan if verbo in _TOCAN else citadas).extend(leyes)
    orden = [nombre for _p, nombre in _VERBOS]
    s.acciones = [(v, por_verbo[v]) for v in sorted(por_verbo, key=orden.index)]
    s.leyes_que_toca = _sin_repetidos(tocan)[:6]
    s.leyes_citadas = [x for x in _sin_repetidos(citadas) if x not in s.leyes_que_toca][:6]
    s.plazos = _sin_repetidos(_plazo(x) for x in _RE_PLAZO.finditer(articulado))[:4]
    s.montos = _sin_repetidos(x.group(0).strip().rstrip(".,") for x in _RE_MONTO.finditer(articulado))[:3]
    s.organismos = [x for x in _sin_repetidos(m.group(1) for m in _RE_ORGANISMO.finditer(articulado))
                    if not x.startswith("Autoridad de Aplicaci")][:4]
    _dictamen(t, s)
    s.fundamentos = _fundamentos(cuerpo_proyecto)
    return s


# ============================================================ desde la ficha

VERSION_CACHE = 1
_cerrojo = threading.Lock()


def _a_dict(s: Sumario) -> dict:
    return asdict(s)


def _de_dict(d: dict) -> Sumario:
    nombres = {f.name for f in fields(Sumario)}
    s = Sumario(**{k: v for k, v in d.items() if k in nombres})
    s.acciones = [(v, list(a)) for v, a in s.acciones]
    s.fuentes = [(e, u) for e, u in s.fuentes]
    return s


def _archivo_cache(cliente) -> Path | None:
    carpeta = getattr(cliente, "carpeta_cache", None)
    if carpeta and getattr(cliente, "usar_cache", False):
        return Path(carpeta) / "sumarios.json"
    return None


def _leer_cache(archivo: Path | None) -> dict:
    if archivo and archivo.exists():
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            if datos.get("version") == VERSION_CACHE:
                return datos.get("sumarios", {})
        except (OSError, ValueError):
            pass
    return {}


def _guardar_cache(archivo: Path | None, clave: str, s: Sumario) -> None:
    if not archivo:
        return
    with _cerrojo:
        guardados = _leer_cache(archivo)
        guardados[clave] = _a_dict(s)
        try:
            archivo.parent.mkdir(parents=True, exist_ok=True)
            temporal = archivo.with_suffix(".tmp")
            temporal.write_text(json.dumps({"version": VERSION_CACHE, "sumarios": guardados}, ensure_ascii=False),
                                encoding="utf-8")
            os.replace(temporal, archivo)
        except OSError:
            pass


def _texto_de(cliente, url: str) -> str:
    from .votaciones import texto_pdf
    return texto_pdf(cliente.get(url, binario=True, max_bytes=config.MAX_BYTES_PDF_SUMARIO).contenido or b"")


def _fusionar(proyecto: Sumario | None, dictamen: Sumario | None) -> Sumario:
    """El articulado del dictamen si trae uno propio; si no, el del proyecto. El consejo, siempre del dictamen."""
    if dictamen is not None and dictamen.articulos:
        base = dictamen
        if proyecto is not None:
            base.fundamentos = base.fundamentos or proyecto.fundamentos
            base.tipo = base.tipo or proyecto.tipo
        return base
    base = proyecto if proyecto is not None else Sumario()
    if dictamen is not None:
        base.consejo, base.comisiones = dictamen.consejo, dictamen.comisiones
        base.dictamen_sobre, base.disidencias = dictamen.dictamen_sobre, dictamen.disidencias
    return base


def para_ficha(cliente, ficha, avisar=None) -> Sumario | None:
    """Sumario de un expediente: lee el texto original y el último dictamen (PDF del sitio del Senado).

    None si el sitio no publica ninguno de los dos o no se pudo leer. Lo leído queda en la caché,
    para no volver a descargar los PDF en cada informe.
    """
    avisar = avisar or (lambda *a, **k: None)
    original = ficha.texto_original.url if ficha.texto_original else None
    dictamenes = [o for o in ficha.ordenes_del_dia if o.url_pdf]
    dictamen = max(dictamenes, key=lambda o: (o.fecha or date.min)) if dictamenes else None
    url_dictamen = dictamen.url_pdf if dictamen else None
    if not (original or url_dictamen):
        return None
    clave = f"{original or ''}|{url_dictamen or ''}"
    archivo = _archivo_cache(cliente)
    guardado = _leer_cache(archivo).get(clave)
    if guardado:
        return _de_dict(guardado)

    leidos: dict[str, Sumario | None] = {}
    for rotulo, url in (("proyecto", original), ("dictamen", url_dictamen)):
        if not url:
            leidos[rotulo] = None
            continue
        try:
            leidos[rotulo] = sumariar(_texto_de(cliente, url))
        except Cancelado:
            raise
        except ArchivoDemasiadoGrande as e:
            avisar("advertencia", f"El sumario de {ficha.id.corto} no usa el texto del {rotulo}: {e}")
            leidos[rotulo] = None
        except Exception as e:  # noqa: BLE001 - un PDF ilegible no corta el informe
            avisar("log", f"No se pudo leer el texto del {rotulo} de {ficha.id.corto}: {e}")
            leidos[rotulo] = None
    s = _fusionar(leidos["proyecto"], leidos["dictamen"])
    if s.vacio:
        return None
    if original:
        s.fuentes.append(("Texto original (PDF)", original))
    if dictamen:
        s.fuentes.append((f"Dictamen, OD {dictamen.numero} (PDF)", url_dictamen))
    _guardar_cache(archivo, clave, s)
    return s


__all__ = ["Sumario", "sumariar", "para_ficha", "limpiar_texto", "separar_articulos"]
