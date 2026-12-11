"""Resolución de los asuntos de una convocatoria: ¿a qué expediente del Senado corresponde cada título?

El anexo del decreto identifica cada proyecto por su título y, a veces, por un número de expediente. El
número puede estar mal redactado (otro proyecto) o faltar (solo se cita la numeración de Diputados). Por
eso el número se toma como pista, no como verdad:

1. **Se verifica** el expediente citado: se compara el título del anexo con el extracto de su ficha.
   Si coinciden, queda CONFIRMADO.
2. **Si no coincide, o no hay número, se busca por título** en el buscador del Senado (por extracto,
   año de la convocatoria y el anterior) y se puntúa cada candidato.
3. **Se acepta solo con evidencia clara**: puntaje alto y ventaja sobre el segundo. Si no, queda AMBIGUO
   (se listan los candidatos) o SIN_IDENTIFICAR; nunca se elige a ciegas.
4. Un mismo expediente no puede resolver dos asuntos distintos.

Todo lo que no es CONFIRMADO se informa con su motivo, para que se contraste con el PDF.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import busqueda, ficha as ficha_mod
from .cliente import Cancelado, ErrorRed
from .identificador import IdExpediente
from .util import normalizar

CONFIRMADO = "confirmado"            # el número citado corresponde al título
CORREGIDO = "corregido"              # el número citado era de otro proyecto: se halló el correcto
ENCONTRADO = "encontrado"            # el anexo no citaba expediente del Senado: se halló por título
SIN_VERIFICAR = "sin verificar"      # el número citado no se pudo contrastar (ficha sin extracto o sin red)
AMBIGUO = "ambiguo"
SIN_IDENTIFICAR = "sin identificar"
PENDIENTE = "pendiente"              # «a ser enviado por el Poder Ejecutivo»: todavía no existe
DISCREPANTE = "discrepante"          # envío/retiro: lo que la nota dice no se parece al expediente que nombra
MIN_PALABRAS_CONTEXTO = 2            # palabras distintivas que debe dar el texto previo para poder verificar

UMBRAL_CITADO = 0.5                  # puntaje mínimo para dar por buena la cita del anexo
UMBRAL_ACEPTA = 0.6                  # puntaje mínimo de un candidato hallado por título
VENTAJA = 0.15                       # distancia mínima al segundo candidato
UMBRAL_AMBIGUO = 0.34                # por debajo de esto ni se lista como candidato
MAX_PALABRAS = 4                     # palabras por consulta al sitio
MAX_CANDIDATOS = 3

# Palabras que no distinguen un proyecto de otro.
_VACIAS = {"PROYECTO", "PROYECTOS", "LEY", "REGIMEN", "ESTABLECE", "ESTABLECER", "NACIONAL", "ARGENTINA", "PODER",
           "EJECUTIVO", "SENADO", "MENSAJE", "SOBRE", "PARA", "CON", "LAS", "LOS", "DEL", "QUE", "ENVIADO", "ENVIAR",
           "CONGRESO", "MARCO", "REGULATORIO", "CONSIDERACION", "GENERAL", "REPUBLICA", "NACION", "ESTADO", "ESTADOS",
           "UNIDOS", "DESIGNACIONES", "PROMOCIONES", "DELA", "DELAS", "DELOS", "LEYDE", "LEYDEL", "ENVIADOS", "ENVIADOSYA", "REVISION", "JEFATURA", "GABINETE", "REMITE", "COPIA", "INGRESADO", "CAMARA", "DIPUTADOS", "HONORABLE"}
_PARENTESIS = re.compile(r"\([^()]*\)")
_PALABRA = re.compile(r"[A-Z]{4,}|(?<!\d)\d{4}(?!\d)")


@dataclass
class Candidato:
    ident: IdExpediente
    extracto: str
    puntaje: float                 # con la evidencia del mensaje
    base: float = 0.0              # solo por el título
    con_mensaje: bool = False      # su extracto nombra el mismo mensaje del Ejecutivo que el anexo
    nota_del_pe: bool = False      # origen PE/JGM: la nota del Ejecutivo que remite el proyecto, no el proyecto


@dataclass
class Resolucion:
    orden: int
    estado: str
    ident: IdExpediente | None = None              # el expediente al que se resolvió el asunto
    citado: IdExpediente | None = None             # el que citaba el anexo (si citaba)
    candidatos: list[Candidato] = field(default_factory=list)
    complementarios: list[IdExpediente] = field(default_factory=list)   # notas del PE que remiten el mismo proyecto
    detalle: str = ""
    extracto: str = ""                             # el del expediente resuelto, según el Senado (para nombrarlo)

    @property
    def usable(self) -> bool:
        """¿Se puede tomar `ident` como el expediente del asunto?"""
        return self.estado in (CONFIRMADO, CORREGIDO, ENCONTRADO, SIN_VERIFICAR, DISCREPANTE) and self.ident is not None


def _tokens(texto: str) -> list[str]:
    """Palabras distintivas. El OCR pega palabras («deDefensa delaSoberania»): se separan en el cambio de
    minúscula a mayúscula y se descarta el «Proyecto de» pegado a la palabra siguiente."""
    texto = re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", texto or "")
    texto = re.sub(r"PROYECTOS?", " ", normalizar(texto))
    return [p for p in _PALABRA.findall(texto) if p not in _VACIAS]


def _raices(texto: str) -> set[str]:
    return {p[:5] for p in _tokens(texto)}


def _plano(texto: str) -> str:
    """Solo letras y cifras, sin espacios: permite buscar una raíz aunque el OCR haya perdido los espacios."""
    return re.sub(r"[^A-Z0-9]", "", normalizar(texto))


def _sin_autor(extracto: str) -> str:
    """Quita el encabezado del extracto del Senado: «KIRCHNER Y OTROS:», «JEFATURA DE GABINETE:»."""
    return re.sub(r"^[^:]{0,90}:\s*", "", extracto or "")


def _medidas(titulo: str, extracto: str) -> tuple[float, float] | None:
    """(cobertura, precisión): qué parte del título aparece en el extracto, y qué parte del extracto es el título."""
    titulo, extracto = _PARENTESIS.sub(" ", titulo), _sin_autor(extracto)
    del_titulo, del_extracto = _raices(titulo), _raices(extracto)
    if not del_titulo or not del_extracto:
        return None
    plano_t, plano_e = _plano(titulo), _plano(extracto)
    en_extracto = sum(r in plano_e for r in del_titulo)           # raíces del título que están en el extracto
    en_titulo = sum(r in plano_t for r in del_extracto)           # raíces del extracto que están en el título
    if max(en_titulo, en_extracto) < min(2, len(del_titulo), len(del_extracto)):
        return 0.0, 0.0
    return en_extracto / len(del_titulo), en_titulo / len(del_extracto)


def cobertura(titulo: str, extracto: str) -> float | None:
    """Qué parte del título está en el extracto: alcanza para descartar un número que es de otro proyecto."""
    medidas = _medidas(titulo, extracto)
    return None if medidas is None else medidas[0]


def puntaje(titulo: str, extracto: str) -> float | None:
    """Qué tanto el extracto ES el título (0 a 1); None si no hay con qué comparar.

    Es la media geométrica de la cobertura y la precisión: con solo la cobertura, un extracto largo que
    menciona las mismas palabras («concejo deliberante … defensa de la soberanía de Malvinas») empata con el
    proyecto buscado. Las raíces se buscan como texto corrido porque el título viene de un escaneo que
    pierde espacios («deDefensa delaSoberania»)."""
    medidas = _medidas(titulo, extracto)
    return None if medidas is None else round((medidas[0] * medidas[1]) ** 0.5, 3)
def palabras_de_busqueda(titulo: str, cuantas: int = MAX_PALABRAS) -> list[str]:
    """Las palabras más distintivas del título (y la sigla del apodo, si la hay) para consultar el sitio."""
    siglas = [s for p in _PARENTESIS.findall(titulo) for s in re.findall(r"\b[A-ZÁÉÍÓÚÑ]{3,6}\b", p)]
    palabras = sorted(set(_tokens(_PARENTESIS.sub(" ", titulo))), key=lambda p: (-len(p), p))
    return list(dict.fromkeys(siglas[:1] + palabras[:cuantas]))


def _bonus(asunto, ident: IdExpediente, extracto: str) -> float:
    """Evidencia que no es el título: el Ejecutivo comunicó el proyecto con un mensaje, y la nota del Senado
    que lo ingresó dice «Mensaje N° 110/26». Que el extracto nombre el mismo mensaje del anexo es casi decisivo."""
    if not asunto.mensaje:
        return 0.0
    num, _, anio = asunto.mensaje.split(" ", 1)[1].partition("/")
    if re.search(rf"MENSAJE\W*(?:N\W{{0,3}})?{int(num)}\s*/\s*(?:20)?{anio}\b", normalizar(extracto)):
        return 0.4
    return 0.05 if ident.origen in ("PE", "CD", "JGM") else 0.0

def _extracto_de_ficha(cliente, ident: IdExpediente) -> str:
    tipo = ficha_mod.resolver_tipo(cliente, ident)
    return ficha_mod.descargar_ficha(cliente, ident.con_tipo(tipo)).extracto or ""


def _buscar_candidatos(cliente, asunto, anio: int, excluir: set[str], buscar_fn) -> list[Candidato]:
    palabras = palabras_de_busqueda(asunto.titulo)
    if not palabras:
        return []
    consulta = busqueda.Consulta(palabras=palabras, modo="alguna", anio_desde=anio - 1, anio_hasta=anio)
    hallazgos, _ = buscar_fn(cliente, consulta)
    candidatos = []
    for h in hallazgos:
        if h.ident.corto in excluir:
            continue
        p = puntaje(asunto.titulo, h.extracto)
        if p:      # el mensaje solo suma si el título ya se parece: los números de mensaje se repiten entre años y notas
            extra = _bonus(asunto, h.ident, h.extracto) if p >= UMBRAL_AMBIGUO else 0.0
            candidatos.append(Candidato(h.ident, h.extracto, round(min(1.0, p + extra), 3), p,
                                        extra >= 0.4, h.ident.origen in ("PE", "JGM")))
    candidatos.sort(key=lambda c: (-c.puntaje, -c.ident.anio, c.ident.numero))
    return candidatos


def _decidir(candidatos: list[Candidato], con_mensaje: bool = False) -> tuple[str, Candidato | None]:
    """El candidato elegido, solo si la evidencia es clara.

    Un mismo proyecto puede tener dos expedientes en el Senado: la nota del Ejecutivo que lo remite (PE) y el
    proyecto ya aprobado por Diputados (CD). El asunto de la convocatoria es el proyecto: si hay uno solo
    y se parece al título, se prefiere a la nota (que queda como complementaria). Si el asunto viene con un
    mensaje del Ejecutivo, solo vale como proyecto uno que pasó por Diputados (CD): un proyecto de un senador
    con título parecido no es el del Ejecutivo."""
    validos = [c for c in candidatos if c.puntaje >= UMBRAL_AMBIGUO]
    if not validos:
        return SIN_IDENTIFICAR, None
    proyectos = [c for c in validos if not c.nota_del_pe and c.base >= UMBRAL_ACEPTA
                 and (c.ident.origen == "CD" or not con_mensaje)]
    notas = [c.base for c in validos if c.nota_del_pe]
    if proyectos and (len(proyectos) == 1 or proyectos[0].base - proyectos[1].base >= VENTAJA) \
            and proyectos[0].base >= max(notas, default=0.0) - 0.25:
        return "ok", proyectos[0]
    primero = validos[0]
    segundo = validos[1].puntaje if len(validos) > 1 else 0.0
    if primero.puntaje >= UMBRAL_ACEPTA and primero.puntaje - segundo >= VENTAJA:
        return "ok", primero
    return AMBIGUO, None

def _lista(candidatos: list[Candidato]) -> str:
    return "; ".join(f"{c.ident.corto} («{c.extracto[:90]}»)" for c in candidatos[:MAX_CANDIDATOS])


def resolver_asunto(cliente, asunto, anio: int, avisar=lambda *a, **k: None, extracto_de=None,
                    buscar_fn=None) -> Resolucion:
    extracto_de = extracto_de or _extracto_de_ficha
    buscar_fn = buscar_fn or busqueda.buscar
    citado = asunto.expediente_senado
    if asunto.a_enviar:
        return Resolucion(asunto.orden, PENDIENTE, citado=citado,
                          detalle="a ser enviado por el Poder Ejecutivo: todavía no está disponible")
    excluir: set[str] = set()
    motivo = ""
    if citado:
        try:
            extracto = extracto_de(cliente, citado)
        except Cancelado:
            raise
        except Exception as e:  # noqa: BLE001 - sin ficha no se puede verificar, pero se puede buscar
            extracto = ""
            avisar("log", f"No se pudo leer {citado.corto} para verificar el asunto {asunto.orden}: {e}")
        p = cobertura(asunto.titulo, extracto)
        if p is None:
            return Resolucion(asunto.orden, SIN_VERIFICAR, citado, citado,
                              detalle=f"se tomó {citado.corto} tal como lo cita el anexo, sin poder contrastarlo con su ficha")
        if p >= UMBRAL_CITADO:
            return Resolucion(asunto.orden, CONFIRMADO, citado, citado, extracto=extracto)
        if asunto.solo_verificar:       # el texto no da un título confiable: se avisa, no se corrige
            return Resolucion(asunto.orden, DISCREPANTE, citado, citado, extracto=extracto,
                              detalle=f"lo que dice la nota («{asunto.titulo}») no se parece al extracto de {citado.corto} "
                                      f"(«{extracto[:110]}»); se conserva el número de la nota, revisalo en el PDF")
        excluir.add(citado.corto)
        motivo = (f"el anexo cita {citado.corto}, pero su extracto («{extracto[:110]}») no corresponde al título; ")
    try:
        candidatos = _buscar_candidatos(cliente, asunto, anio, excluir, buscar_fn)
    except Cancelado:
        raise
    except (ErrorRed, busqueda.ErrorBusqueda) as e:
        avisar("log", f"No se pudo buscar el asunto {asunto.orden} por título: {e}")
        if citado:
            return Resolucion(asunto.orden, SIN_VERIFICAR, citado, citado,
                              detalle=motivo + "no se pudo buscar el proyecto correcto (sin conexión con el buscador)")
        return Resolucion(asunto.orden, SIN_IDENTIFICAR, None, None, detalle="no se pudo consultar el buscador del Senado")
    veredicto, elegido = _decidir(candidatos, bool(asunto.mensaje))
    if elegido:
        estado = CORREGIDO if citado else ENCONTRADO
        det = (motivo + f"por título corresponde a {elegido.ident.corto} («{elegido.extracto[:110]}»)" if citado
               else f"hallado por su título: {elegido.ident.corto} («{elegido.extracto[:110]}»)")
        notas = [c.ident for c in candidatos if c.nota_del_pe and c.ident != elegido.ident
                 and c.con_mensaje]        # solo las que nombran el mismo mensaje del anexo
        return Resolucion(asunto.orden, estado, elegido.ident, citado, candidatos[:MAX_CANDIDATOS], notas, det,
                          elegido.extracto)
    if veredicto == AMBIGUO:
        return Resolucion(asunto.orden, AMBIGUO, None, citado, candidatos[:MAX_CANDIDATOS],
                          motivo + "varios proyectos podrían ser: " + _lista(candidatos) + ". Revisalo en el PDF.")
    base = ("no se halló en el Senado un proyecto con ese título (puede estar en Diputados o no haber ingresado)"
            if not citado else "no se halló por título el proyecto correcto")
    return Resolucion(asunto.orden, SIN_IDENTIFICAR, None, citado, [], motivo + base)


@dataclass
class _Citado:
    """Un expediente nombrado en un envío o retiro, con lo que la nota dice del proyecto (si dice algo)."""
    orden: int
    titulo: str
    expediente_senado: IdExpediente
    mensaje: str | None = None
    a_enviar: bool = False
    solo_verificar: bool = True


def verificar_citados(cliente, mensaje, avisar=lambda *a, **k: None, extracto_de=None) -> list[str]:
    """Envíos y retiros: cada expediente que nombra la nota se contrasta con lo que la nota dice de él.

    La nota nombra el expediente y a veces el proyecto («remitir el proyecto sobre registro de armas (S-1234/26)»).
    Si el texto previo da palabras suficientes y no se parecen al extracto de la ficha, se avisa; el número de la
    nota se conserva, porque ese texto no es un título como el del anexo y no alcanza para corregir."""
    if mensaje is None or mensaje.convocatoria is not None or not mensaje.contextos:
        return []
    mensaje.resoluciones = {}
    for n, (ident, _como) in enumerate(mensaje.citados, 1):
        titulo = mensaje.contextos.get(ident.corto, "")
        if len(_tokens(titulo)) < MIN_PALABRAS_CONTEXTO:
            continue
        cliente.verificar_cancelacion()
        mensaje.resoluciones[n] = resolver_asunto(cliente, _Citado(n, titulo, ident), ident.anio, avisar, extracto_de,
                                                  lambda *_a, **_k: ([], {}))
    return [f"{r.citado.corto} ({r.estado}): {r.detalle}." for r in mensaje.resoluciones.values()
            if r.estado in (DISCREPANTE, SIN_VERIFICAR)]


def resolver(cliente, mensaje, anio: int, avisar=lambda *a, **k: None, extracto_de=None, buscar_fn=None) -> list[str]:
    """Resuelve todos los asuntos de la convocatoria, deja el resultado en `mensaje` y devuelve los avisos."""
    if mensaje is None:
        return []
    if mensaje.convocatoria is None:
        return verificar_citados(cliente, mensaje, avisar, extracto_de)
    resoluciones = {}
    for a in mensaje.convocatoria.asuntos:
        cliente.verificar_cancelacion()
        resoluciones[a.orden] = resolver_asunto(cliente, a, anio, avisar, extracto_de, buscar_fn)
    # Un expediente no puede ser dos asuntos: gana el de mayor puntaje; el otro queda en duda.
    por_ident: dict[str, list[Resolucion]] = {}
    for r in resoluciones.values():
        if r.estado in (CORREGIDO, ENCONTRADO) and r.ident:
            por_ident.setdefault(r.ident.corto, []).append(r)
    for corto, lista in por_ident.items():
        if len(lista) > 1:
            lista.sort(key=lambda r: -(r.candidatos[0].puntaje if r.candidatos else 0))
            for r in lista[1:]:
                r.estado, r.detalle, r.ident = AMBIGUO, f"{corto} también corresponde a otro asunto; " + r.detalle, None
    mensaje.resoluciones = resoluciones
    aplicar(mensaje)
    return avisos(mensaje)


def aplicar(mensaje) -> None:
    """Rehace los expedientes que nombra el mensaje con lo resuelto (los corregidos reemplazan a los citados)."""
    mensaje.citados = [
        (r.ident, f"asunto {r.orden} de la convocatoria a sesiones extraordinarias"
                  + (f" (el anexo citaba {r.citado.corto}, que no corresponde)" if r.estado == CORREGIDO and r.citado else ""))
        for r in sorted(mensaje.resoluciones.values(), key=lambda r: r.orden) if r.usable]
    mensaje.citados += [(n, f"nota del Poder Ejecutivo que remite el proyecto del asunto {r.orden} de la convocatoria")
                        for r in sorted(mensaje.resoluciones.values(), key=lambda r: r.orden) if r.usable
                        for n in r.complementarios]


def avisos(mensaje) -> list[str]:
    salida = []
    for r in sorted(mensaje.resoluciones.values(), key=lambda r: r.orden):
        if r.estado in (CORREGIDO, AMBIGUO, SIN_IDENTIFICAR, SIN_VERIFICAR, DISCREPANTE):
            salida.append(f"Asunto {r.orden} del anexo ({r.estado}): {r.detalle}.")
    return salida


__all__ = ["Resolucion", "Candidato", "resolver", "resolver_asunto", "puntaje", "cobertura", "palabras_de_busqueda", "aplicar",
           "avisos", "verificar_citados", "DISCREPANTE", "CONFIRMADO", "CORREGIDO", "ENCONTRADO", "SIN_VERIFICAR", "AMBIGUO", "SIN_IDENTIFICAR", "PENDIENTE"]








