from datetime import date

from informe_expedientes import busqueda_masa, tablero_votaciones as t
from informe_expedientes.busqueda_masa import Fila, ResultadoMasa


def _fila(fecha: date, resultado: str, tipo="En general", mayoria="Simple", exps="S-1/26"):
    return Fila([f"{fecha:%d/%m/%Y}", "1", tipo, resultado, "Título", mayoria, exps, "Sí"], None, fecha)


def _resultado():
    res = ResultadoMasa(busqueda_masa.VOTACIONES, [], ["Fecha", "N° de acta", "Tipo", "Resultado", "Título", "Mayoría",
                                                      "Expedientes", "Con versión taquigráfica"], [0, 1, 2, 3, 4])
    res.filas = [_fila(date(2026, 3, 5), "Afirmativo"), _fila(date(2026, 3, 5), "Afirmativo", exps="S-1/26, S-2/26"),
                 _fila(date(2026, 5, 7), "Negativo", "En particular", "Dos tercios")]
    return res


def test_por_mes_incluye_los_meses_sin_votaciones():
    meses = t.por_mes(_resultado().filas)
    assert meses == [("mar 26", 2, 0, 0), ("abr 26", 0, 0, 0), ("may 26", 0, 1, 0)]


def test_expedientes_mas_votados():
    assert t.expedientes_mas_votados(_resultado().filas)[0] == ("S-1/26", 3)


def test_el_html_de_la_busqueda_de_votaciones_trae_el_tablero():
    html = busqueda_masa.generar_html(_resultado())
    assert "Tablero" in html and "<svg" in html and "Votaciones por mes" in html
    assert "Expedientes más votados" in html and "Por mayoría requerida" in html


def test_otras_busquedas_no_llevan_tablero_y_sin_filas_no_hay_nada():
    res = _resultado()
    res.que = busqueda_masa.SESIONES
    assert "Tablero" not in busqueda_masa.generar_html(res)
    res.filas = []
    assert t.seccion_html(res) == ""
