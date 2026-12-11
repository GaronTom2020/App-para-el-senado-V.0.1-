"""Búsqueda en masa: listados completos del Senado, con filtros, conteos y exportación.

Cuatro búsquedas, todas con el mismo resultado (una tabla, conteos por categoría y archivos Excel, CSV, HTML y PDF):

- Reuniones de comisión: todas las comisiones (o una) en un período. Las plenarias van señaladas, las de asesores se
  incluyen o no (y se aclara), las notas repetidas de una misma reunión se juntan en una sola fila y, de cada nota, se
  trae el texto que cuenta la reunión, los expedientes que nombra y los enlaces a la versión taquigráfica y al video.
- Votaciones: las actas de votación del recinto, con el enlace a la versión taquigráfica de la sesión.
- Sesiones: el listado de sesiones con su tipo, la versión taquigráfica y el diario de sesiones.
- Órdenes del día: el listado oficial (www.senado.gob.ar/parlamentario/parlamentaria/ordenDelDia).

Los conteos (por tipo, por resultado, por comisión…) salen de la misma tabla que se ve: lo que se cuenta es lo que se
lista, con los filtros puestos.
"""

from __future__ import annotations

import csv
import math
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import urljoin

from . import __version__, comisiones, config, reuniones_anio
from .nota_metodo import nota
from .busqueda import separar_palabras
from .cliente import Cancelado, Cliente, ErrorRed
from .paginas import sopa, texto
from .util import (
    fmt_fecha, limpiar, nombre_archivo_seguro, nombre_comision, normalizar, parsear_fecha, sin_acentos,
)

REUNIONES, VOTACIONES, SESIONES, ORDENES = ("Reuniones de comisión", "Votaciones", "Sesiones", "Órdenes del día")
BUSQUEDAS = (REUNIONES, VOTACIONES, SESIONES, ORDENES)

URL_SESIONES = config.BASE + "/parlamentario/sesiones/busquedaTac"
URL_ORDENES = config.BASE + "/parlamentario/parlamentaria/ordenDelDia"
URL_ORDENES_RESULTADO = config.BASE + "/parlamentario/parlamentaria/ordenDelDiaResultado"
MAX_PAGINAS_ORDENES = 120
RE_PLENARIA = re.compile(r"\bPLENARI[AO]S?\b|\bREUNION(?:ES)? CONJUNTAS?\b|\bSE REUNIERON CONJUNTAMENTE\b")
# Sin versión taquigráfica, lo que dice la propia noticia de la comisión decide qué es:
RE_ASESORES = re.compile(r"\bREUNION(?:ES)? (?:CONJUNTAS? )?DE ASESORES\b|\bREUNIO A SUS ASESORES\b|"
                         r"\bREUNIERON A SUS ASESORES\b|\bASESORES DE LAS? COMISIONES? .{0,160}\bREUNION")
RE_ACTIVIDAD = re.compile(r"\b(?:JORNADAS?|CICLOS?|DISTINCION(?:ES)?|ENTREGA DE|VISITA(?:RON)?|CAPACITACION|CURSOS?|"
                          r"SEMINARIOS?|CONFERENCIAS?|HOMENAJES?|CEREMONIA|EVENTO)\b")
RE_SE_REUNIO = re.compile(r"\bSE REUNI(?:O|ERON)\b|\bSE REALIZO (?:UNA |LA )?REUNION\b|\bCONVOCARON A UNA REUNION\b|"
                          r"\bSE TRATARON?\b|\bSE DICTAMINO\b|\bSE ANALIZARON?\b|"
                          r"\bEXPUSIERON\b|\bEXPUSO\b")
RE_QUORUM_TEXTO = re.compile(r"\bFALTA DE QUORUM\b|\bSIN QUORUM\b|\bNO HUBO QUORUM\b|\bNO SE ALCANZO EL QUORUM\b|"
                             r"\bNO SE PUDO (?:LLEVAR A CABO|REALIZAR)\b")
LARGO_TEXTO_CELDA = 600          # lo que entra del texto de la nota en una celda de la tabla (el resto, en «ver texto»)

TIPOS_REUNION = ("Comisión", "Plenario", "Asesores", "Actividad")
AMBITOS = ("Unicameral", "Bicameral")
TIPOS_VOTACION = ("EN GENERAL", "EN PARTICULAR", "EN GENERAL Y EN PARTICULAR", "OTRAS")
RESULTADOS_VOTACION = ("Afirmativo", "Negativo")
TIPOS_SESION = ("ORDINARIA", "ESPECIAL", "EXTRAORDINARIA", "INFORMATIVA", "EN MINORÍA", "ASAMBLEA", "PREPARATORIA",
                "FALTA DE QUORUM")
FORMATOS = ("xlsx", "csv", "html", "pdf")


def _nada(*_a, **_k) -> None:
    return None


@dataclass
class Filtros:
    que: str = REUNIONES
    desde: date | None = None
    hasta: date | None = None
    palabras: str = ""                    # reuniones: en el título, las comisiones y el texto de la nota
    tipo: str | None = None               # según la búsqueda (ver TIPOS_*; órdenes del día: código «PL»…)
    ambito: str | None = None             # reuniones: Unicameral · Bicameral
    comision_id: int | None = None        # reuniones
    incluir_asesores: bool = True         # reuniones
    numero: str = ""                      # órdenes del día
    juntar: bool = True                   # reuniones: una fila por reunión (junta las notas del mismo día y comisión)
    con_texto: bool = True                # reuniones: abre cada nota (texto, expedientes, taquigráfica, video)
    solo_con_vt: bool = False             # reuniones, votaciones y sesiones: solo las que tienen versión taquigráfica
    expediente: str = ""                  # reuniones y votaciones: que nombren ese expediente (S-1234/24)
    resultado: str = ""                   # votaciones: Afirmativo · Negativo
    mas_nuevas_primero: bool = False

    def anios(self, hoy: date) -> list[int]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        return list(range(desde.year, max(desde.year, hasta.year) + 1))

    def criterios(self, hoy: date) -> list[tuple[str, str]]:
        desde = self.desde or date(hoy.year, 1, 1)
        hasta = self.hasta or hoy
        filas = [("Búsqueda", self.que), ("Período", f"{fmt_fecha(desde)} a {fmt_fecha(hasta)}")]
        if self.palabras.strip():
            filas.append(("Palabras", self.palabras.strip()
                          + (" (en el título, las comisiones y el texto de la nota)"
                             if self.que == REUNIONES and self.con_texto else "")))
        if self.numero.strip():
            filas.append(("Número", self.numero.strip()))
        if self.expediente.strip():
            filas.append(("Expediente nombrado", self.expediente.strip()))
        if self.tipo:
            filas.append(("Tipo", self.tipo))
        if self.resultado:
            filas.append(("Resultado", self.resultado))
        if self.ambito:
            filas.append(("Ámbito", self.ambito))
        if self.comision_id:
            filas.append(("Comisión", nombre_comision(config.COMISIONES.get(self.comision_id, ""))))
        if self.solo_con_vt:
            filas.append(("Versión taquigráfica", "solo las que la tienen"))
        if self.que == REUNIONES:
            filas.append(("Reuniones de asesores", "incluidas" if self.incluir_asesores or self.tipo == "Asesores"
                          else "no incluidas"))
            filas.append(("Qué es una reunión",
                          ("una versión taquigráfica distinta (las notas son un dato de la reunión); sin versión, "
                           "las notas del mismo día y comisión" if self.con_texto else
                           "las notas del mismo día y comisión (sin leerlas no se ven las versiones taquigráficas)")
                          if self.juntar else "una fila por nota"))
            filas.append(("Texto de cada nota", "leído" if self.con_texto else "no leído (solo el listado)"))
        return filas


@dataclass
class Fila:
    valores: list[str]
    url: str | None = None                # el enlace principal (doble clic)
    fecha: date | None = None
    enlaces: dict[str, list[str]] = field(default_factory=dict)    # «Versión taquigráfica» → [urls]
    detalle: str = ""                     # el texto completo (para «ver el texto»)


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
    enlaces: list[str] = field(default_factory=lambda: ["Enlace"])    # columnas de enlaces de los archivos

    @property
    def titulo(self) -> str:
        return f"Búsqueda: {self.que}"


def resumen(res: ResultadoMasa) -> str:
    return res.texto


def _enlaces_de(res: ResultadoMasa, fila: Fila) -> list[list[str]]:
    return [fila.enlaces.get(n) or ([fila.url] if n == "Enlace" and fila.url else []) for n in res.enlaces]


def _contar(valores) -> list[tuple[str, int]]:
    return sorted(Counter(v for v in valores if v).items(), key=lambda x: (-x[1], x[0]))


def _coincide(palabras: str, *textos: str) -> bool:
    """Todas las palabras (sin importar tildes ni mayúsculas) están en alguno de los textos."""
    pals = [normalizar(p) for p in separar_palabras(palabras)]
    if not pals:
        return True
    todo = normalizar(" ".join(textos))
    return all(p in todo for p in pals)


def _nombra(expediente: str, lista: list[str], *textos: str) -> bool:
    """El expediente pedido («s 2239/24», «S-2239/24») está entre los nombrados o en alguno de los textos."""
    m = re.match(r"^\s*([A-Za-z]+)\s*[-. ]?\s*0*(\d+)\s*/\s*(\d{2,4})\s*$", expediente or "")
    if not m:
        return not (expediente or "").strip() or _coincide(expediente, " ".join(lista), *textos)
    clave = f"{m.group(1).upper()}-{int(m.group(2))}/{int(m.group(3)) % 100:02d}"
    return clave in lista or bool(re.search(rf"(?<![A-Za-z]){m.group(1)}\s*-?\s*0*{int(m.group(2))}\s*/\s*"
                                            rf"(?:20)?{int(m.group(3)) % 100:02d}(?!\d)", " ".join(textos), re.I))


def _fragmento(cuerpo: str, palabras: str, ancho: int = LARGO_TEXTO_CELDA) -> str:
    """El comienzo del texto o, si se buscaron palabras, el pasaje donde aparecen."""
    cuerpo = limpiar(cuerpo)
    if len(cuerpo) <= ancho:
        return cuerpo
    pals = [sin_acentos(p).lower() for p in separar_palabras(palabras)]
    plano = sin_acentos(cuerpo).lower()
    if pals and len(plano) == len(cuerpo):
        posiciones = [plano.find(p) for p in pals if plano.find(p) >= 0]
        if posiciones:
            i = max(0, min(posiciones) - ancho // 4)
            if i:
                i = cuerpo.rfind(" ", 0, i) + 1
            corte = cuerpo[i:i + ancho]
            if i + ancho < len(cuerpo):
                corte = corte.rsplit(" ", 1)[0] + "…"
            return ("…" if i else "") + corte
    return cuerpo[:ancho - 1].rsplit(" ", 1)[0] + "…"


def _en_periodo(f: Filtros, d: date | None, hoy: date) -> bool:
    if d is None:
        return False
    return (f.desde or date(hoy.year, 1, 1)) <= d <= (f.hasta or hoy)


def _ordenar(filas: list, f: Filtros, clave) -> list:
    return sorted(filas, key=clave, reverse=f.mas_nuevas_primero)


# ===================================================================== reuniones

@dataclass
class Reunion:
    """Una reunión: una o varias notas del mismo día y comisión."""
    notas: list[reuniones_anio.ReunionAnual]
    leidas: list[comisiones.NotaReunion | None] = field(default_factory=list)
    vt: list[str] | None = None           # si se sabe: los enlaces de SU versión taquigráfica (una nota puede traer varias)
    por_texto: bool = False               # se le sumó una nota sin versión taquigráfica por lo que dicen los textos
    sin_quorum: bool = False              # la versión taquigráfica o la noticia dicen que no hubo quórum (igual cuenta)
    extra: list[str] = field(default_factory=list)   # comisiones que la noticia de una plenaria dice que convocó

    @property
    def criterio(self) -> str:
        """Con qué se sostiene que esta fila es una reunión (para que se vea qué parte del conteo es firme)."""
        if self.versiones:
            return "Versión taquigráfica" + (" (una nota sumada por texto)" if self.por_texto else "")
        if self.por_texto:
            return "Unida por texto, sin versión taquigráfica"
        if self.tipo == "Actividad":
            return "Actividad de la comisión (no es una reunión)"
        if self.confirmada_por_noticia:
            return "Noticia de la comisión (sin versión taquigráfica)"
        return "Sin versión taquigráfica (sin confirmar)"

    @property
    def _texto_noticia(self) -> str:
        return normalizar(" ".join(self.titulos + self.textos))

    @property
    def confirmada_por_noticia(self) -> bool:
        """Sin versión taquigráfica, la noticia de la propia comisión cuenta que la reunión se hizo (o que se convocó
        y no hubo quórum). Una simple convocatoria o un texto vacío no alcanza."""
        t = self._texto_noticia
        return bool(RE_SE_REUNIO.search(t)) or (self.sin_quorum and bool(self.textos))

    @property
    def observaciones(self) -> str:
        return "Sin quórum (cuenta como reunión)" if self.sin_quorum else ""

    @property
    def primera(self) -> reuniones_anio.ReunionAnual:
        return self.notas[0]

    @property
    def fecha(self) -> date:
        return self.primera.fecha

    @property
    def tipo(self) -> str:
        if any(n.tipo == "Asesores" for n in self.notas):
            return "Asesores"
        if not self.versiones:
            texto = self._texto_noticia
            if RE_ASESORES.search(texto):
                return "Asesores"
            if RE_ACTIVIDAD.search(texto) and not RE_SE_REUNIO.search(texto):
                return "Actividad"
        # Además de las comisiones del listado y del título, la nota suele decirlo: «se reunieron en una plenaria…».
        plenaria = (any(n.plenaria for n in self.notas) or len(self.comisiones) > 1
                    or any(RE_PLENARIA.search(normalizar(t)) for t in self.textos))
        return "Plenario" if plenaria else "Comisión"

    @property
    def comisiones(self) -> list[str]:
        return sorted({c for n in self.notas for c in n.comisiones} | set(self.extra))

    @property
    def bicameral(self) -> bool:
        return all(n.bicameral for n in self.notas)

    @property
    def titulos(self) -> list[str]:
        return list(dict.fromkeys(limpiar(n.titulo) for n in self.notas if n.titulo))

    @property
    def textos(self) -> list[str]:
        return [n.texto for n in self.leidas if n and n.texto]

    @property
    def expedientes(self) -> list[str]:
        return list(dict.fromkeys(e for n in self.leidas if n for e in n.expedientes))

    @property
    def versiones(self) -> list[str]:
        if self.vt is not None:
            return self.vt
        return list(dict.fromkeys(d.url for n in self.leidas if n for d in n.versiones))

    @property
    def videos(self) -> list[str]:
        return list(dict.fromkeys(v for n in self.leidas if n for v in n.videos))

    @property
    def otros(self) -> list[str]:
        return list(dict.fromkeys(d.url for n in self.leidas if n for d in n.otros))

    @property
    def detalle(self) -> str:
        partes = []
        for nota, leida in zip(self.notas, self.leidas):
            if leida and leida.texto:
                partes.append((f"{limpiar(nota.titulo)}: " if len(self.notas) > 1 else "") + leida.texto)
        return "\n\n".join(partes)


def juntar_notas(notas: list[reuniones_anio.ReunionAnual]) -> list[list[reuniones_anio.ReunionAnual]]:
    """Agrupa las notas de una misma reunión: el mismo día y las mismas comisiones o un subconjunto de las de una
    plenaria (la nota de un dictamen suele figurar solo en una de las comisiones que se reunieron). Las de asesores
    se juntan solo entre sí."""
    grupos: list[list[reuniones_anio.ReunionAnual]] = []
    for nota in sorted(notas, key=lambda n: (n.fecha, -len(n.comisiones), n.nota_id)):
        propias = set(nota.comisiones)
        for g in grupos:
            if g[0].fecha == nota.fecha and (g[0].tipo == "Asesores") == (nota.tipo == "Asesores") \
                    and propias <= set(g[0].comisiones):
                g.append(nota)
                break
        else:
            grupos.append([nota])
    return grupos


INICIO_HUELLA = 65536            # bytes del comienzo de una versión taquigráfica con que se la reconoce a primera vista


HILOS_VT = 2                     # lecturas simultáneas de versiones taquigráficas: el sitio corta si se le piden muchas


def _reintentar(accion, intentos: int = 3, espera: float = 2.0):
    """Repite una lectura del sitio con espera creciente; un 404 no se reintenta (el archivo no existe)."""
    for intento in range(intentos):
        try:
            return accion()
        except ErrorRed as e:
            if intento == intentos - 1 or "código 404" in str(e):
                raise
            time.sleep(espera * (intento + 1))


def _claves_de_archivo(cliente: Cliente, urls: list[str], avisar=_nada, fallos: list[str] | None = None,
                       sin_horario: list[int] | None = None) -> dict[str, str]:
    """url → clave del contenido. El sitio sube a veces la misma versión taquigráfica con dos enlaces (por ejemplo
    las notas 23296 y 23297 de Minería, 15/10/2025: archivos 56188 y 56189, idénticos), y no informa el tamaño.
    Se compara el comienzo de cada archivo y solo si coinciden se baja entero para confirmarlo. Los archivos que no
    se pudieron leer (error del sitio, ya reintentado) se anotan en `fallos` y se cuentan aparte."""
    urls = list(dict.fromkeys(urls))
    claves = {u: u for u in urls}
    if len(urls) < 2:
        return claves
    avisar("etapa", f"Comparando {len(urls)} versiones taquigráficas de un mismo día…")
    iniciales: dict[str, list[str]] = {}
    for u in urls:
        try:
            iniciales.setdefault(_reintentar(lambda: cliente.huella(u, INICIO_HUELLA)), []).append(u)
        except ErrorRed:
            if fallos is not None:
                fallos.append(u)
    for iguales in iniciales.values():
        if len(iguales) < 2:
            continue
        completas: dict[str, str] = {}
        for u in iguales:
            try:
                claves[u] = completas.setdefault(_reintentar(lambda: cliente.huella(u)), u)
            except ErrorRed:
                if fallos is not None:
                    fallos.append(u)
    _unir_por_horario(cliente, claves, sin_horario, fallos)
    return claves


AVISO_INCOMPLETO = "Resultado incompleto"
_FALLO = object()             # marca de «el sitio no dejó leer este archivo» (distinta de «no trae hora legible»)
RE_INICIO_VT = re.compile(r"a las? ?(\d{1,2})[:.](\d{2}) del? [^\W\d]+ ?\d{1,2}|a la hora (\d{1,2}) y (\d{1,2})(?!\d)")
RE_CIERRE_VT = re.compile(r"Son las (\d{1,2})[:.](\d{2})|Es la hora (\d{1,2}) y (\d{1,2})")
# «sin quórum»: la versión taquigráfica lo dice al abrir o al cerrar (la reunión se levanta, se pasa a otro día o se
# hace «en minoría»). «No tenemos quórum, esperemos» sin más no alcanza: hace falta que la reunión no siga.
RE_SIN_QUORUM = re.compile(
    r"(?:falta de|sin(?: alcanzar)?|no (?:hay|hubo|se alcanz\w+|alcanz\w+)|al no (?:alcanzar|haber)) (?:el )?qu[oó]rum"
    r"[^.]{0,120}(?:levant|suspend|sin efecto|no (?:se )?(?:puede|pudo|podemos)|pasa\w* a|pr[oó]xima)"
    r"|reuni[oó]n en minor[ií]a|se re[uú]ne en minor[ií]a", re.I)


def _minutos(m: re.Match) -> int:
    g = [x for x in m.groups() if x is not None]
    return int(g[0]) * 60 + int(g[1])


def _leer_vt(cliente: Cliente, url: str) -> dict:
    """De la versión taquigráfica: «h» = (minuto de inicio, minuto de cierre) y «q» = si dice que no hubo quórum.
    Un error del sitio se propaga (ErrorRed) y no se guarda; solo se guarda lo ya leído.
    Si falta el cierre (archivos que terminan sin «Son las…»), el segundo número es –páginas: la copia de otra
    comisión tiene las mismas páginas, así que sigue sirviendo para reconocerla sin confundirla con otra reunión."""
    import hashlib
    import io
    import json

    from pypdf import PdfReader

    carpeta = getattr(cliente, "carpeta_cache", None) if getattr(cliente, "usar_cache", False) else None
    archivo = Path(carpeta) / ("vt2_" + hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json") if carpeta else None
    if archivo is not None:
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            if isinstance(datos, dict):
                return datos
        except (OSError, ValueError):
            pass
    contenido = _reintentar(lambda: cliente.get(url, binario=True, max_bytes=80 * 1048576).contenido or b"")
    horario, sin_quorum = None, False
    try:
        paginas = PdfReader(io.BytesIO(contenido)).pages

        def leer(indices) -> str:
            return re.sub(r"\s+", " ", " ".join(paginas[i].extract_text() or "" for i in indices))

        principio = leer(range(min(2, len(paginas))))
        final = leer(range(max(0, len(paginas) - 2), len(paginas)))
        inicio = RE_INICIO_VT.search(principio)
        cierres = list(RE_CIERRE_VT.finditer(final))
        if inicio:
            a = _minutos(inicio)
            b = _minutos(cierres[-1]) if cierres else -len(paginas)
            horario = [a, b] if b < 0 or a <= b else None
        sin_quorum = bool(RE_SIN_QUORUM.search(principio) or RE_SIN_QUORUM.search(final))
    except Exception:                      # un PDF dañado o con otro formato no frena la búsqueda
        pass
    datos = {"h": horario, "q": sin_quorum}
    if archivo is not None:
        try:
            archivo.write_text(json.dumps(datos), encoding="utf-8")
        except OSError:
            pass
    return datos


def _horario_vt(cliente: Cliente, url: str) -> tuple[int, int] | None:
    """(minuto de inicio, minuto de cierre) que dice la versión taquigráfica: «…a las 14:02 del miércoles 17 de…» y
    «–Son las 14:19.». Es lo que identifica la reunión aunque cada comisión suba su propia copia del archivo."""
    h = _leer_vt(cliente, url)["h"]
    return tuple(h) if h else None


def _sin_quorum_vt(cliente: Cliente, url: str) -> bool:
    try:
        return bool(_leer_vt(cliente, url)["q"])
    except Exception:                      # dato accesorio: si no se puede leer, no se marca
        return False


def _unir_por_horario(cliente: Cliente, claves: dict[str, str], sin_horario: list[int] | None,
                      fallos: list[str] | None = None) -> None:
    """Una plenaria la publica cada comisión con su propia nota y su propia copia de la versión taquigráfica (no
    idénticas byte a byte). Dos versiones del mismo día que abren y cierran en el mismo minuto son la misma reunión.
    Verificado en septiembre-octubre de 2024 y 2025: 3 de 3 pares eran la misma plenaria (mismo encabezado,
    páginas y palabras) y ningún par de reuniones distintas coincidió en inicio y cierre.
    Se lee de a pocas a la vez y, si alguna falla por error del sitio, se vuelve a intentar al final de a una."""
    representantes = list(dict.fromkeys(claves.values()))
    if len(representantes) < 2:
        return

    def leer(u: str):
        try:
            return _horario_vt(cliente, u)
        except ErrorRed as e:
            return None if "código 404" in str(e) else _FALLO      # un archivo que no existe no se reintenta

    with ThreadPoolExecutor(max_workers=HILOS_VT) as ejecutor:
        horarios = dict(zip(representantes, ejecutor.map(leer, representantes)))
    for u in [u for u, h in horarios.items() if h is _FALLO]:      # segunda pasada, en serie y con pausa
        time.sleep(3)
        horarios[u] = leer(u)
    primeras: dict[tuple[int, int], str] = {}
    union = {}
    for u in representantes:
        h = horarios[u]
        if h is _FALLO:
            if fallos is not None:
                fallos.append(u)
        elif h is None:
            if sin_horario is not None:
                sin_horario.append(1)
        else:
            union[u] = primeras.setdefault(h, u)
    for u, k in claves.items():
        if k in union:
            claves[u] = union[k]


def _encabezado_vt(cliente: Cliente, url: str) -> str | None:
    """El encabezado de la primera página de la versión taquigráfica (normalizado): ahí figuran las comisiones que
    se reunieron («REUNIÓN PLENARIA DE COMISIONES · MINERÍA… · CIENCIA Y TECNOLOGÍA»)."""
    import hashlib
    import io
    import json

    from pypdf import PdfReader

    carpeta = getattr(cliente, "carpeta_cache", None) if getattr(cliente, "usar_cache", False) else None
    archivo = Path(carpeta) / ("vtenc_" + hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json") if carpeta else None
    if archivo is not None:
        try:
            return json.loads(archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    contenido = _reintentar(lambda: cliente.get(url, binario=True, max_bytes=80 * 1048576).contenido or b"")
    try:
        encabezado = normalizar(PdfReader(io.BytesIO(contenido)).pages[0].extract_text() or "")[:900]
    except Exception:
        encabezado = None
    if archivo is not None:
        try:
            archivo.write_text(json.dumps(encabezado), encoding="utf-8")
        except OSError:
            pass
    return encabezado


def _menciona(texto_normalizado: str, comision: str) -> bool:
    """El texto nombra a la comisión como tal («con la comisión de Salud», «las comisiones de A, de B y de C»), no
    cualquier aparición de la palabra («ley de salud mental»)."""
    return bool(re.search(r"(?:COMISION(?:ES)? |, |\bY )(?:PERMANENTES? )?(?:DE LA |DEL |DE LOS |DE )?"
                          + re.escape(normalizar(comision)) + r"(?![A-Z])", texto_normalizado))


def unir_sin_vt_por_texto(reuniones: list[Reunion], cliente: Cliente, avisar=_nada,
                          advertencias: list[str] | None = None) -> list[Reunion]:
    """Suma una plenaria sin versión taquigráfica a la reunión con la que dice haberse reunido, pero solo si:
    1) su texto nombra a otra comisión; 2) esa comisión tuvo UNA sola reunión ese día; y 3) lo confirma otra fuente:
    el encabezado de la versión taquigráfica de esa reunión nombra a la comisión de la plenaria (o, si tampoco tiene
    versión, su propio texto la nombra). Si falta una de las tres, queda aparte y marcada «sin confirmar»."""
    nombres = sorted({c for r in reuniones for c in r.comisiones})
    por_fecha: dict[date, list[Reunion]] = {}
    for r in reuniones:
        por_fecha.setdefault(r.fecha, []).append(r)
    quitadas: set[int] = set()
    sin_leer: list[str] = []
    for u in reuniones:
        if u.versiones or u.tipo == "Asesores":
            continue
        texto_u = normalizar(" ".join(u.titulos + u.textos))
        if not (u.tipo == "Plenario" or RE_PLENARIA.search(texto_u)):
            continue
        propias = set(u.comisiones)
        otras = [c for c in nombres if c not in propias and _menciona(texto_u, c)]
        if not otras:
            continue
        candidatas = [[r for r in por_fecha[u.fecha] if r is not u and id(r) not in quitadas and r.tipo != "Asesores"
                       and c in r.comisiones] for c in otras]
        if any(len(c) != 1 for c in candidatas) or any(c[0] is not candidatas[0][0] for c in candidatas):
            continue
        t = candidatas[0][0]
        if t.versiones:
            try:
                encabezado = _encabezado_vt(cliente, t.versiones[0])
            except ErrorRed:
                encabezado = None
                sin_leer.append(t.versiones[0])
            confirmada = bool(encabezado) and all(normalizar(c) in encabezado for c in propias)
        else:
            texto_t = normalizar(" ".join(t.titulos + t.textos))
            confirmada = all(_menciona(texto_t, c) for c in propias)
        if not confirmada:
            continue
        t.notas.extend(u.notas)
        t.leidas.extend(u.leidas)
        t.por_texto = True
        quitadas.add(id(u))
    if sin_leer and advertencias is not None:
        advertencias.append(f"{AVISO_INCOMPLETO}: no se pudo leer el encabezado de {len(sin_leer)} versiones "
                            f"taquigráficas para confirmar plenarias; esas plenarias figuran sin confirmar.")
    return [r for r in reuniones if id(r) not in quitadas]


def completar_reuniones(reuniones: list[Reunion], cliente: Cliente, avisar=_nada) -> None:
    """Lo último, con las reuniones ya formadas (no cambia cuántas son):
    - marca las que no tuvieron quórum, por lo que dice su versión taquigráfica o su noticia (cuentan igual);
    - a una plenaria sin versión taquigráfica le suma las comisiones que su noticia dice que convocó."""
    con_vt = {u: r for r in reuniones for u in r.versiones}
    if con_vt:
        with ThreadPoolExecutor(max_workers=HILOS_VT) as ejecutor:
            marcas = dict(zip(con_vt, ejecutor.map(lambda u: _sin_quorum_vt(cliente, u), con_vt)))
        for u, r in con_vt.items():
            r.sin_quorum = r.sin_quorum or marcas[u]
    nombres = sorted({c for r in reuniones for c in r.comisiones})
    for r in reuniones:
        texto = r._texto_noticia
        if RE_QUORUM_TEXTO.search(texto):
            r.sin_quorum = True
        if not r.versiones and r.tipo == "Plenario" and RE_PLENARIA.search(texto):
            r.extra = [c for c in nombres if c not in r.comisiones and _menciona(texto, c)]


def reunir_por_taquigrafica(grupos: list[list[reuniones_anio.ReunionAnual]],
                            leidas: dict[str, comisiones.NotaReunion | None], cliente: Cliente, avisar=_nada,
                            advertencias: list[str] | None = None) -> list[Reunion]:
    """Una reunión es una versión taquigráfica distinta (por su contenido y por su horario, no por su enlace).

    - Una nota con varias versiones taquigráficas es varias reuniones (p. ej. «Reuniones plenarias por…», 4 el
      mismo día); varias notas con la misma versión, una sola.
    - Las notas sin versión taquigráfica (dictamen, comunicado) se suman a una reunión con versión del mismo día y
      comisión: la que reúne sus comisiones o, si ninguna, la primera. Si en ese día y comisión ninguna nota tiene
      versión, quedan juntas como una sola reunión (no hay con qué distinguirlas).
    Se verificó en las versiones de septiembre a octubre de 2025: una misma comisión tuvo hasta 4 reuniones el mismo
    día (Salud, 1/10), con distinta combinación de comisiones, de tema y de horario, sin superponerse."""
    urls_por_fecha: dict[date, list[str]] = {}
    for g in grupos:
        for n in g:
            nota = leidas.get(n.nota_id)
            if nota:
                urls_por_fecha.setdefault(n.fecha, []).extend(d.url for d in nota.versiones)
    sin_horario: list[int] = []
    fallos: list[str] = []
    claves = {f: _claves_de_archivo(cliente, urls, avisar, fallos, sin_horario)
              for f, urls in urls_por_fecha.items()}
    if fallos and advertencias is not None:
        advertencias.append(f"{AVISO_INCOMPLETO}: el sitio no dejó leer {len(set(fallos))} versiones taquigráficas "
                            f"(ya reintentadas). Las plenarias que las usan pueden figurar repetidas; volvé a buscar "
                            f"para completarlas, lo ya leído queda guardado.")
    if sin_horario and advertencias is not None:
        advertencias.append(f"No se pudo leer la hora de {len(sin_horario)} versiones taquigráficas de días con varias "
                            f"reuniones: si alguna es de una plenaria que cada comisión publicó por su cuenta, esa "
                            f"plenaria puede figurar repetida.")

    reuniones: dict[tuple[date, str], Reunion] = {}
    resultado: list[Reunion] = []
    for g in grupos:
        del_grupo: list[Reunion] = []
        sin_vt: list[tuple[reuniones_anio.ReunionAnual, comisiones.NotaReunion | None]] = []
        for n in g:
            nota = leidas.get(n.nota_id)
            urls = list(dict.fromkeys(d.url for d in nota.versiones)) if nota else []
            if not urls:
                sin_vt.append((n, nota))
            for u in urls:
                r = reuniones.get((n.fecha, claves[n.fecha][u]))
                if r is None:
                    r = reuniones[(n.fecha, claves[n.fecha][u])] = Reunion([], [], [])
                    resultado.append(r)
                if all(x.nota_id != n.nota_id for x in r.notas):
                    r.notas.append(n)
                    r.leidas.append(nota)
                if u not in r.vt:
                    r.vt.append(u)
                if r not in del_grupo:
                    del_grupo.append(r)
        if not del_grupo:
            resultado.append(Reunion([n for n, _ in sin_vt], [x for _, x in sin_vt]))
            continue
        for n, nota in sin_vt:
            destino = next((r for r in del_grupo if set(n.comisiones) <= set(r.comisiones)), del_grupo[0])
            destino.notas.append(n)
            destino.leidas.append(nota)
    return resultado


def _leer_notas(cliente: Cliente, notas: list[reuniones_anio.ReunionAnual], avisar, hoy: date,
                advertencias: list[str]) -> dict[str, comisiones.NotaReunion | None]:
    """Abre cada nota (en paralelo; el sitio las sirve rápido y lo ya leído queda en caché)."""
    leidas: dict[str, comisiones.NotaReunion | None] = {}
    fallos = 0
    avisar("etapa", f"Leyendo el texto de {len(notas)} notas de reunión…")
    avisar("progreso", actual=0, total=max(1, len(notas)))
    with ThreadPoolExecutor(max_workers=config.HILOS_POR_DEFECTO) as ejecutor:
        futuros = {ejecutor.submit(comisiones.nota_reunion, cliente, n.url, n.fecha, hoy): n for n in notas}
        try:
            for hechas, futuro in enumerate(as_completed(futuros), 1):
                try:
                    leidas[futuros[futuro].nota_id] = futuro.result()
                except ErrorRed:
                    leidas[futuros[futuro].nota_id] = None
                    fallos += 1
                avisar("progreso", actual=hechas, total=len(notas))
        except Cancelado:
            for f in futuros:
                f.cancel()
            raise
    if fallos:
        advertencias.append(f"No se pudieron abrir {fallos} notas de reunión: figuran sin texto ni enlaces.")
    return leidas


def buscar_reuniones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    desde, hasta = f.desde or date(hoy.year, 1, 1), f.hasta or hoy
    con_asesores = f.incluir_asesores or f.tipo == "Asesores"
    bruto = reuniones_anio.recopilar(cliente, desde.year, con_asesores, avisar, hoy, desde=desde, hasta=hasta,
                                     comision_id=f.comision_id)
    res = ResultadoMasa(
        REUNIONES, f.criterios(hoy),
        ["Fecha", "Ámbito", "Tipo", "Plenaria", "Comisiones", "Reunión", "Notas", "Texto", "Expedientes nombrados",
         "Con versión taquigráfica", "Con video", "Observaciones", "Criterio"], [0, 2, 5, 7, 4],
        enlaces=["Nota", "Versión taquigráfica", "Video", "Otros archivos"])
    res.advertencias = list(bruto.advertencias)
    previas = [r for r in bruto.reuniones if not f.ambito or r.ambito == f.ambito]
    # Cada nota se lee una vez; con la casilla apagada se lista sin abrirlas (más rápido, sin texto ni taquigráfica).
    leidas = _leer_notas(cliente, previas, avisar, hoy, res.advertencias) if f.con_texto and previas else {}
    grupos = juntar_notas(previas) if f.juntar else [[n] for n in sorted(previas, key=lambda n: (n.fecha, n.nota_id))]
    if f.juntar and leidas:
        # Una reunión es una versión taquigráfica distinta; las notas son un dato más de ella.
        juntas = reunir_por_taquigrafica(grupos, leidas, cliente, avisar, res.advertencias)
        juntas = unir_sin_vt_por_texto(juntas, cliente, avisar, res.advertencias)
        completar_reuniones(juntas, cliente, avisar)
    else:
        juntas = [Reunion(g, [leidas.get(n.nota_id) for n in g]) for g in grupos]
        if f.juntar and previas:
            res.advertencias.append("Sin leer las notas no se conocen las versiones taquigráficas: las reuniones se "
                                    "cuentan juntando las notas del mismo día y comisión, y un día con varias "
                                    "reuniones de una comisión cuenta como una.")
    if not con_asesores:                    # la nota no lo decía, pero su texto cuenta que fue una reunión de asesores
        juntas = [r for r in juntas if r.tipo != "Asesores"]
    if f.tipo:
        juntas = [r for r in juntas if r.tipo == f.tipo]
    elegidas = []
    for r in juntas:
        if not _coincide(f.palabras, " ".join(r.titulos), " ".join(r.comisiones), " ".join(r.textos)):
            continue
        if f.expediente.strip() and not _nombra(f.expediente, r.expedientes, " ".join(r.titulos), " ".join(r.textos)):
            continue
        if f.solo_con_vt and not r.versiones:
            continue
        elegidas.append(r)
    elegidas = _ordenar(elegidas, f, lambda r: (r.fecha, r.titulos[:1]))
    for r in elegidas:
        titulos = " / ".join(r.titulos)
        fila = Fila(
            [fmt_fecha(r.fecha), "Bicameral" if r.bicameral else "Unicameral", r.tipo,
             "Sí" if r.tipo == "Plenario" else "No", ", ".join(r.comisiones), titulos, str(len(r.notas)),
             _fragmento(" ".join(r.textos), f.palabras) if f.con_texto else "", ", ".join(r.expedientes),
             ("Sí" if r.versiones else "No") if f.con_texto else "—",
             ("Sí" if r.videos else "No") if f.con_texto else "—",
             r.observaciones if f.con_texto else "",
             r.criterio if f.juntar and f.con_texto else "—"],
            r.primera.url, r.fecha,
            {"Nota": [n.url for n in r.notas], "Versión taquigráfica": r.versiones, "Video": r.videos,
             "Otros archivos": r.otros},
            r.detalle)
        res.filas.append(fila)
    actividades = [r for r in elegidas if r.tipo == "Actividad"]      # jornadas, ciclos, distinciones, visitas…
    elegidas = [r for r in elegidas if r.tipo != "Actividad"]        # lo que sigue cuenta solo reuniones
    uni = [r for r in elegidas if not r.bicameral and r.tipo != "Asesores"]
    bi = [r for r in elegidas if r.bicameral and r.tipo != "Asesores"]
    ases = [r for r in elegidas if r.tipo == "Asesores"]
    notas_total = len({n.nota_id for r in elegidas for n in r.notas})
    res.texto = (f"{len(elegidas)} reuniones: {len(uni)} de comisiones unicamerales permanentes (de las cuales "
                 f"{sum(1 for r in uni if r.tipo == 'Plenario')} plenarias de 2 o más comisiones) y {len(bi)} de "
                 f"comisiones bicamerales; {len(ases)} reuniones de asesores"
                 + (" (incluidas)." if con_asesores else " (no incluidas).")
                 + (f" Las {notas_total} notas corresponden a {len(elegidas)} reuniones (una reunión es una versión "
                    f"taquigráfica distinta)." if f.juntar and notas_total != len(elegidas) else ""))
    if f.con_texto and elegidas:
        res.texto += (f" Con versión taquigráfica: {sum(1 for r in elegidas if r.versiones)}; "
                      f"con video: {sum(1 for r in elegidas if r.videos)}.")
        if f.juntar:
            sin = [r for r in elegidas if not r.versiones]
            if sin:
                firmes = sum(1 for r in sin if r.confirmada_por_noticia or r.por_texto)
                res.texto += (f" Sin versión taquigráfica: {len(sin)} ("
                              f"{sum(1 for r in sin if r.tipo == 'Plenario')} plenarias, "
                              f"{sum(1 for r in sin if r.tipo == 'Comisión')} de comisión, "
                              f"{sum(1 for r in sin if r.tipo == 'Asesores')} de asesores): {firmes} las confirma la "
                              f"noticia de la propia comisión y {len(sin) - firmes} no se pudieron confirmar "
                              f"(solo una convocatoria o un texto sin datos).")
            sq = sum(1 for r in elegidas if r.sin_quorum)
            if sq:
                res.texto += f" Sin quórum: {sq} (cuentan como reunión)."
        if actividades:
            res.texto += (f" Además, {len(actividades)} actividades de comisión que no son reuniones (jornadas, "
                          f"ciclos, distinciones, visitas): figuran en la tabla como «Actividad» y no se cuentan.")
    por_comision: Counter = Counter()
    plenarias: Counter = Counter()
    for r in elegidas:
        for c in r.comisiones:
            por_comision[c] += 1
            plenarias[c] += r.tipo == "Plenario"
    res.conteos = [("Por tipo", _contar(r.tipo for r in elegidas)),
                   ("Por ámbito", _contar("Bicameral" if r.bicameral else "Unicameral" for r in elegidas)),
                   ("Por comisión (reuniones; las conjuntas cuentan en cada comisión)",
                    [(f"{c} — {plenarias[c]} plenarias" if plenarias[c] else c, n)
                     for c, n in sorted(por_comision.items(), key=lambda x: (-x[1], x[0]))]),
                   ("Por mes", _contar(f"{r.fecha:%Y-%m}" for r in elegidas))]
    if any(a.startswith(AVISO_INCOMPLETO) for a in res.advertencias):
        res.texto += (" ATENCIÓN: el resultado puede estar incompleto porque el sitio no dejó leer algunas versiones "
                      "taquigráficas (ver avisos); las plenarias afectadas pueden figurar repetidas.")
    if f.juntar and f.con_texto and elegidas:
        res.conteos.insert(1, ("Por criterio (qué sostiene que es una reunión)", _contar(r.criterio for r in elegidas)))
    return res


# ================================================================== sesiones (listado)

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


def _sesiones_del_anio(cliente: Cliente, anio: int) -> list[dict]:
    cliente.sesion_nueva()
    cliente.get(URL_SESIONES)
    html = cliente.post(URL_SESIONES, {"busqueda_proyectos[ordenDelDiaPeriodoTac]": str(anio),
                                       "busqueda_proyectos[palabra]": "", "busqueda_proyectos[opcion]": "Y",
                                       "busqueda_proyectos[palabra2]": ""}).texto
    return [x for x in parsear_sesiones(html) if x["fecha"].year == anio]


def buscar_sesiones(cliente: Cliente, f: Filtros, avisar=_nada, hoy: date | None = None) -> ResultadoMasa:
    hoy = hoy or date.today()
    res = ResultadoMasa(SESIONES, f.criterios(hoy),
                        ["Fecha", "Tipo", "N° de sesión", "N° de reunión", "Con versión taquigráfica", "Con diario de sesiones"],
                        [0, 1, 2, 3, 4], enlaces=["Versión taquigráfica", "Diario de sesiones"])
    anios = f.anios(hoy)
    elegidas = []
    avisar("etapa", "Leyendo el listado de sesiones…")
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios))
        try:
            elegidas += _sesiones_del_anio(cliente, anio)
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de sesiones de {anio}: {e}")
    avisar("progreso", actual=len(anios), total=len(anios))
    elegidas = [x for x in elegidas if _en_periodo(f, x["fecha"], hoy)
                and (not f.tipo or normalizar(f.tipo) in normalizar(x["tipo"])) and (not f.solo_con_vt or x["vt"])]
    elegidas = _ordenar(elegidas, f, lambda x: x["fecha"])
    for x in elegidas:
        res.filas.append(Fila([fmt_fecha(x["fecha"]), x["tipo"].capitalize(), x["numero"], x["reunion"],
                               "Sí" if x["vt"] else "No", "Sí" if x["diario"] else "No"],
                              x["vt"] or x["diario"], x["fecha"],
                              {"Versión taquigráfica": [x["vt"]] if x["vt"] else [],
                               "Diario de sesiones": [x["diario"]] if x["diario"] else []}))
    res.texto = f"{len(elegidas)} sesiones; con versión taquigráfica: {sum(1 for x in elegidas if x['vt'])}."
    res.conteos = [("Por tipo", _contar(x["tipo"].capitalize() for x in elegidas)),
                   ("Por mes", _contar(f"{x['fecha']:%Y-%m}" for x in elegidas))]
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
                        ["Fecha", "N° de acta", "Tipo", "Resultado", "Título", "Mayoría", "Expedientes",
                         "Con versión taquigráfica"], [0, 1, 2, 3, 4], enlaces=["Acta", "Versión taquigráfica"])
    anios = f.anios(hoy)
    avisar("etapa", "Leyendo el listado de votaciones…")
    elegidas = []
    vt_por_fecha: dict[date, str] = {}
    for i, anio in enumerate(anios):
        avisar("progreso", actual=i, total=len(anios) * 2)
        try:
            filas = indice.filas(cliente, anio, hoy)
        except ErrorRed as e:
            res.advertencias.append(f"No se pudo leer el listado de votaciones de {anio}: {e}")
            continue
        try:
            vt_por_fecha.update({x["fecha"]: x["vt"] for x in _sesiones_del_anio(cliente, anio) if x["vt"]})
        except ErrorRed as e:
            res.advertencias.append(f"No se pudieron leer las versiones taquigráficas de {anio}: {e}")
        for v in filas:
            if not _en_periodo(f, v.fecha, hoy):
                continue
            if f.tipo and _tipo_votacion(v.tipo) != f.tipo:
                continue
            if f.resultado and normalizar(v.resultado or "") != normalizar(f.resultado):
                continue
            if not _coincide(f.palabras, v.titulo, " ".join(v.expedientes)):
                continue
            if f.expediente.strip() and not _nombra(f.expediente, v.expedientes, v.titulo):
                continue
            if f.solo_con_vt and v.fecha not in vt_por_fecha:
                continue
            elegidas.append(v)
    indice.guardar()
    avisar("progreso", actual=len(anios) * 2, total=len(anios) * 2)
    elegidas = _ordenar(elegidas, f, lambda v: (v.fecha or date.min, v.id))
    for v in elegidas:
        vt = vt_por_fecha.get(v.fecha)
        acta = v.url_pdf or v.url_detalle
        res.filas.append(Fila([fmt_fecha(v.fecha), v.numero_en_sesion, v.tipo.capitalize(),
                               (v.resultado or "").capitalize(), v.titulo, v.mayoria, ", ".join(v.expedientes),
                               "Sí" if vt else "No"],
                              acta, v.fecha, {"Acta": [acta] if acta else [], "Versión taquigráfica": [vt] if vt else []}))
    fechas = {v.fecha for v in elegidas}
    res.texto = f"{len(elegidas)} votaciones en {len(fechas)} sesiones con votación."
    res.conteos = [("Por tipo", _contar(_tipo_votacion(v.tipo) for v in elegidas)),
                   ("Por resultado", _contar((v.resultado or "").capitalize() for v in elegidas)),
                   ("Por mayoría requerida", _contar(v.mayoria for v in elegidas)),
                   ("Votaciones por sesión", _contar(fmt_fecha(v.fecha) for v in elegidas))]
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
                        ["Orden del día", "Año", "Expedientes", "Tipos de proyecto", "Tipo/orden"], [0, 3, 4, 2],
                        enlaces=["Orden del día (PDF)"])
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
                              x["url"], None, {"Orden del día (PDF)": [x["url"]] if x["url"] else []}))
    res.filas.sort(key=lambda r: (int(r.valores[1]), int(re.match(r"\d+", r.valores[0]).group())),
                   reverse=f.mas_nuevas_primero)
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
    """Punto y coma, UTF-8 con BOM (Excel y Power BI lo abren con tildes). El texto de cada reunión va entero."""
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        w = csv.writer(archivo, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(res.columnas + res.enlaces)
        col_texto = res.columnas.index("Texto") if "Texto" in res.columnas else None
        for fila in res.filas:
            valores = list(fila.valores)
            if col_texto is not None and fila.detalle:
                valores[col_texto] = fila.detalle
            w.writerow(valores + [" | ".join(u) for u in _enlaces_de(res, fila)])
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
    columnas = res.columnas + res.enlaces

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
        for j, urls in enumerate(_enlaces_de(res, fila), len(res.columnas) + 1):
            if urls:
                c = hoja.cell(row=n, column=j, value="Abrir" if len(urls) == 1 else f"Abrir (1 de {len(urls)})")
                c.hyperlink, c.font = urls[0], enlace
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
    if res.que == VOTACIONES:
        from .tablero_votaciones import seccion_html

        partes.append(seccion_html(res))
    for rotulo, pares in res.conteos:
        filas = "".join(f"<tr><td>{e(c)}</td><td>{n}</td></tr>" for c, n in pares)
        partes.append(f"<h2>{e(rotulo)}</h2><div class='tabla'><table><thead><tr><th>Categoría</th><th>Cantidad</th>"
                      f"</tr></thead><tbody>{filas}</tbody></table></div>")
    if res.filas:
        cabeza = "".join(f"<th>{e(c)}</th>" for c in res.columnas) + "".join(f"<th>{e(n)}</th>" for n in res.enlaces)
        cuerpo = ""
        for f in res.filas:
            celdas = "".join(f"<td>{e(v)}</td>" for v in f.valores)
            for urls in _enlaces_de(res, f):
                celdas += "<td>" + " ".join(f"<a href='{e(u)}' target='_blank' rel='noopener'>"
                                            f"{'Abrir' if len(urls) == 1 else k}</a>"
                                            for k, u in enumerate(urls, 1)) + "</td>"
            cuerpo += f"<tr>{celdas}</tr>"
        partes.append(f"<h2>Resultados ({len(res.filas)})</h2><div class='tabla'><table><thead><tr>{cabeza}</tr>"
                      f"</thead><tbody>{cuerpo}</tbody></table></div>")
    else:
        partes.append('<p class="vacio">No hay resultados para mostrar.</p>')
    partes.append("<footer><p>Búsqueda armada con los listados públicos del sitio del H. Senado de la Nación. "
                  f"Sistema de Información Parlamentaria, versión {e(__version__)}.</p><p class='nota'>{e(nota('reuniones'))}</p></footer>")
    return pagina(f"{res.titulo} — H. Senado de la Nación", "".join(partes))


def escribir_html(res: ResultadoMasa, destino: Path) -> Path:
    Path(destino).write_text(generar_html(res), encoding="utf-8")
    return Path(destino)


def escribir(res: ResultadoMasa, carpeta: Path, formatos=("xlsx", "csv", "html")) -> dict[str, Path]:
    from .pdf import ErrorPDF, desde_html

    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = nombre_archivo_seguro(f"{res.que} ({res.generado:%Y-%m-%d %H%M%S})")
    escritores = {"xlsx": escribir_xlsx, "csv": escribir_csv, "html": escribir_html,
                  "pdf": desde_html(escribir_html)}
    for formato in formatos:
        if formato in escritores:
            destino = carpeta / f"{base}.{formato}"
            try:
                escritores[formato](res, destino)
            except ErrorPDF as error:
                res.advertencias.append(f"No se guardó el PDF: {error}")
                continue
            res.archivos[formato] = destino
    return res.archivos


__all__ = ["Filtros", "Fila", "ResultadoMasa", "buscar", "escribir", "resumen", "juntar_notas", "BUSQUEDAS",
           "REUNIONES", "VOTACIONES", "SESIONES", "ORDENES", "FORMATOS"]
