"""Cuánto puede tardar una búsqueda, a ojo, según lo que se tilda.

Son estimaciones gruesas (segundos) a partir de lo que cuesta cada paso con el sitio respondiendo normal; con la
caché llena tardan mucho menos y con el sitio lento, más. Sirven para saber si conviene destildar algo, no son una
promesa. Mientras se busca, `restante()` las va corrigiendo con el avance real.
"""

from __future__ import annotations


def expedientes(n: int, reuniones: bool, asesores: bool, agenda: bool, sumario: bool, mensaje: bool) -> float:
    """Informe de uno o más expedientes (el contraste con Diputados y las votaciones van siempre)."""
    por_uno = 14.0
    if reuniones:
        por_uno += 28.0 + (6.0 if asesores else 0.0)
    if agenda:
        por_uno += 5.0
    if sumario:
        por_uno += 12.0
    if mensaje:
        por_uno += 35.0
    return max(1, n) * por_uno


def tema(anios: int, palabras: int, reuniones: bool, informes: bool, sumario: bool, ficha: bool) -> float:
    consultas = max(1, anios) * max(1, palabras)
    s = 3.0 * consultas
    if ficha:
        s += 45.0                        # hasta 200 fichas, varias a la vez
    if reuniones:
        s += 150.0
    if sumario:
        s += 100.0
    if informes:
        s += 90.0
    return s


def masa(que: str, meses: int, leer_texto: bool) -> float:
    meses = max(1, meses)
    if que == "reuniones":
        return 25.0 + meses * (22.0 if leer_texto else 5.0)
    if que == "votaciones":
        return 12.0 + meses * 2.0
    if que == "sesiones":
        return 10.0 + meses * 1.0
    return 15.0                                     # órdenes del día


def seguimiento(n: int, reuniones: bool, relacionados: bool) -> float:
    por_uno = 6.0 + (22.0 if reuniones else 0.0) + (14.0 if relacionados else 0.0)
    return max(1, n) * por_uno


def sesion(asuntos: int, reuniones: bool, relacionados: bool, taquigrafica: bool, sumario: bool) -> float:
    por_asunto = 8.0 + (22.0 if reuniones else 0.0) + (10.0 if relacionados else 0.0) + (10.0 if sumario else 0.0)
    return 25.0 + max(1, asuntos) * por_asunto + (15.0 if taquigrafica else 0.0)


def asuntos(sin_dae: bool, varios: bool) -> float:
    return 20.0 + (25.0 if sin_dae else 0.0) + (25.0 if varios else 0.0)


def calendario() -> float:
    return 20.0


def texto(segundos: float) -> str:
    """«~40 s», «~2 min», «~1 min 30 s», «~1 h 5 min»."""
    s = max(0, int(round(segundos)))
    if s < 10:
        return "unos segundos"
    if s < 60:
        return f"~{int(round(s / 5.0) * 5)} s"
    if s < 3600:
        m, resto = divmod(s, 60)
        resto = int(round(resto / 15.0) * 15)
        if resto == 60:
            m, resto = m + 1, 0
        return f"~{m} min" + (f" {resto} s" if resto and m < 10 else "")
    h, resto = divmod(s, 3600)
    return f"~{h} h {resto // 60} min"


def reloj(segundos: float, redondeo: int = 1) -> str:
    """«01:45» (minutos:segundos) o «1:05:00» desde la hora. `redondeo` en segundos, para no aparentar precisión."""
    s = max(0, int(round(segundos / redondeo) * redondeo))
    h, resto = divmod(s, 3600)
    m, seg = divmod(resto, 60)
    return f"{h}:{m:02d}:{seg:02d}" if h else f"{m:02d}:{seg:02d}"


def restante(estimado: float, transcurrido: float, actual: int = 0, total: int = 0) -> float:
    """Cuánto falta. Con el avance real (`actual` de `total`) se corrige la estimación inicial: cuanto más avanzó,
    más pesa lo que se ve y menos lo que se supuso."""
    por_estimacion = max(0.0, estimado - transcurrido)
    if 0 < actual < total:
        # Solo cuenta mientras una etapa está a medias: una etapa ya terminada no dice nada de las que faltan.
        por_avance = transcurrido * (total - actual) / actual
        peso = 0.6 * actual / total
        return peso * por_avance + (1.0 - peso) * por_estimacion
    return por_estimacion
