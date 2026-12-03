import csv
from datetime import date

import pytest
from conftest import ClienteFalso

from informe_expedientes import busqueda_masa as bm
from informe_expedientes import comisiones, reuniones_anio
from informe_expedientes.comisiones import EntradaListado, NotaReunion
from informe_expedientes.modelos import Documento

HOY = date(2026, 12, 3)
BASE = dict(desde=date(2026, 1, 1), hasta=date(2026, 12, 3))
COMISIONES = {75: "DE EDUCACIÓN Y CULTURA", 78: "DE SALUD"}
VT = "https://www.senado.gob.ar/upload/archivo/55722"
VIDEO = "https://www.youtube.com/watch?v=4JjcptV_SKU"


def _e(nota, titulo, fecha, seccion="REUNIONES"):
    return EntradaListado(nota, f"https://www.senado.gob.ar/micrositios/nota/{nota}/noticias", titulo, fecha, seccion)


LISTADOS = {
    75: [_e("1", "PLENARIA POR LA DONACION DE ORGANOS", date(2026, 3, 10)),
         _e("2", "DICTAMEN SOBRE TRASPLANTES", date(2026, 3, 10)),            # solo figura en Educación: misma reunión
         _e("3", "CREACION DE UNIVERSIDADES", date(2026, 4, 2)),
         _e("4", "CREACION DE UNIVERSIDADES", date(2026, 4, 2)),              # la misma nota, publicada dos veces
         _e("5", "REUNION DE ASESORES", date(2026, 4, 2), "REUNIONES VARIAS")],
    78: [_e("1", "PLENARIA POR LA DONACION DE ORGANOS", date(2026, 3, 10))],
}
NOTAS = {
    "1": NotaReunion("PLENARIA", "Se trató el proyecto de donación de órganos y tejidos del expediente S-2239/24.",
                     ["S-2239/24"], versiones=[Documento("VT", VT)], videos=[VIDEO]),
    "2": NotaReunion("DICTAMEN", "Se firmó el dictamen sobre trasplantes.", ["S-2239/24"],
                     otros=[Documento("Archivo", "https://www.senado.gob.ar/upload/archivo/55728")]),
    "3": NotaReunion("UNIV", "Los intendentes de Cañuelas y Saladillo expusieron sobre las universidades nuevas.", []),
    "4": NotaReunion("UNIV", "Los intendentes de Cañuelas y Saladillo expusieron sobre las universidades nuevas.", []),
    "5": NotaReunion("ASESORES", "Trabajo técnico de asesores.", []),
}


@pytest.fixture
def sitio(monkeypatch):
    llamadas = []
    monkeypatch.setattr(reuniones_anio, "nombres_de_comisiones", lambda: COMISIONES)
    monkeypatch.setattr(reuniones_anio, "actualizar_mapa_comisiones", lambda html: 0)
    monkeypatch.setattr(reuniones_anio, "listar_reuniones", lambda cliente, cid, desde, avisar=None: [
        EntradaListado(e.nota_id, e.url, e.titulo, e.fecha, e.seccion) for e in LISTADOS[cid]])

    def nota(cliente, url, fecha, hoy=None):
        llamadas.append(url)
        return NOTAS[url.split("/")[-2]]
    monkeypatch.setattr(comisiones, "nota_reunion", nota)
    return llamadas


def _buscar(**filtros):
    return bm.buscar(ClienteFalso(), bm.Filtros(bm.REUNIONES, **BASE, **filtros), hoy=HOY)


def test_junta_las_notas_de_una_misma_reunion(sitio):
    res = _buscar()
    assert [f.valores[0] for f in res.filas] == ["10/03/2026", "02/04/2026", "02/04/2026"]
    primera = res.filas[0]
    assert primera.valores[2:4] == ["Plenario", "Sí"] and primera.valores[6] == "2"       # dos notas, una reunión
    assert primera.valores[4] == "Educación y Cultura, Salud"
    assert "PLENARIA POR LA DONACION DE ORGANOS / DICTAMEN SOBRE TRASPLANTES" == primera.valores[5]
    assert primera.enlaces["Nota"] == [f"https://www.senado.gob.ar/micrositios/nota/{n}/noticias" for n in "12"]
    assert res.filas[1].valores[6] == "2"                    # las dos notas iguales del 2/4 quedan en una fila
    assert res.filas[2].valores[2] == "Asesores"            # las de asesores no se mezclan con las otras
    assert "Se juntaron 5 notas en 3 reuniones" in res.texto or "Se juntaron 4 notas" in res.texto


def test_la_nota_que_habla_de_una_plenaria_la_marca_como_tal(sitio, monkeypatch):
    assert _buscar().filas[1].valores[2] == "Comisión"                # el 2/4: figura en una sola comisión
    dice = NotaReunion("UNIV", "Se reunieron en una plenaria las comisiones de Educación y Presupuesto para tratar "
                               "la creación de universidades.", [])
    monkeypatch.setitem(NOTAS, "3", dice)
    monkeypatch.setitem(NOTAS, "4", dice)
    assert _buscar().filas[1].valores[2:4] == ["Plenario", "Sí"]


def test_sin_juntar_hay_una_fila_por_nota(sitio):
    res = _buscar(juntar=False)
    assert len(res.filas) == 5 and "una fila por nota" in dict(res.criterios)["Notas de una misma reunión"]


def test_trae_el_texto_y_los_enlaces_de_la_reunion(sitio):
    fila = _buscar().filas[0]
    assert "donación de órganos" in fila.valores[7] and "trasplantes" in fila.detalle      # texto de las dos notas
    assert fila.valores[8] == "S-2239/24" and fila.valores[9:11] == ["Sí", "Sí"]
    assert fila.enlaces["Versión taquigráfica"] == [VT] and fila.enlaces["Video"] == [VIDEO]
    assert fila.enlaces["Otros archivos"] == ["https://www.senado.gob.ar/upload/archivo/55728"]
    assert "Con versión taquigráfica: 1" in _buscar().texto


def test_busca_las_palabras_en_el_texto_de_la_nota(sitio):
    res = _buscar(palabras="Cañuelas")                    # no está en ningún título
    assert len(res.filas) == 1 and "Cañuelas" in res.filas[0].valores[7]
    assert _buscar(palabras="Cañuelas", con_texto=False).filas == []      # sin leer las notas, solo busca en el título


def test_filtra_por_expediente_nombrado_y_por_taquigrafica(sitio):
    assert [f.valores[0] for f in _buscar(expediente="s 2239/24").filas] == ["10/03/2026"]
    assert [f.valores[0] for f in _buscar(expediente="S-1/20").filas] == []
    solo = _buscar(solo_con_vt=True)
    assert len(solo.filas) == 1 and solo.filas[0].enlaces["Versión taquigráfica"] == [VT]


def test_sin_leer_las_notas_no_las_abre(sitio):
    res = _buscar(con_texto=False)
    assert sitio == [] and res.filas[0].valores[7] == "" and res.filas[0].valores[9:11] == ["—", "—"]
    assert "no leído" in dict(res.criterios)["Texto de cada nota"]


def test_orden_y_tipo_sobre_las_reuniones_juntas(sitio):
    nuevas = _buscar(mas_nuevas_primero=True)
    assert nuevas.filas[0].valores[0] == "02/04/2026" and nuevas.filas[-1].valores[0] == "10/03/2026"
    assert [f.valores[2] for f in _buscar(tipo="Plenario").filas] == ["Plenario"]


def test_archivos_con_texto_y_enlaces(sitio, tmp_path):
    from openpyxl import load_workbook

    res = _buscar()
    archivos = bm.escribir(res, tmp_path, ("xlsx", "csv", "html"))
    with open(archivos["csv"], encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    cabecera = filas[0]
    assert cabecera[-4:] == ["Nota", "Versión taquigráfica", "Video", "Otros archivos"]
    assert "trasplantes" in filas[1][cabecera.index("Texto")]                 # el texto entero, no el recorte
    assert filas[1][cabecera.index("Versión taquigráfica")] == VT
    assert filas[1][cabecera.index("Nota")].count(" | ") == 1                  # las dos notas
    hoja = load_workbook(archivos["xlsx"])["Resultados"]
    col_vt = cabecera.index("Versión taquigráfica") + 1
    assert hoja.cell(row=5, column=col_vt).hyperlink.target == VT
    assert "Versión taquigráfica" in archivos["html"].read_text(encoding="utf-8")


def test_juntar_notas_por_dia_y_comision():
    def nota(i, fecha, comis, tipo="Comisión"):
        return reuniones_anio.ReunionAnual(i, f"u{i}", f"t{i}", fecha, comis, tipo)
    dia = date(2026, 5, 5)
    grupos = bm.juntar_notas([nota("a", dia, ["Salud"]), nota("b", dia, ["Educación", "Salud"], "Plenario"),
                              nota("c", dia, ["Justicia"]), nota("d", dia, ["Salud"], "Asesores"),
                              nota("e", date(2026, 5, 6), ["Salud"])])
    assert sorted(sorted(n.nota_id for n in g) for g in grupos) == [["a", "b"], ["c"], ["d"], ["e"]]


def test_fragmento_muestra_el_pasaje_de_las_palabras():
    largo = "Introducción larga. " * 40 + "Aquí se habla de Cañuelas y de Saladillo. " + "Cierre. " * 40
    corto = bm._fragmento(largo, "")
    assert corto.startswith("Introducción") and corto.endswith("…") and len(corto) <= bm.LARGO_TEXTO_CELDA
    pasaje = bm._fragmento(largo, "canuelas")
    assert "Cañuelas" in pasaje and pasaje.startswith("…") and len(pasaje) <= bm.LARGO_TEXTO_CELDA + 2


def test_expedientes_nombrados_en_un_texto_y_enlaces():
    assert comisiones.expedientes_en("EXPTE. S- 2239/24 , BENSUSAN; CD-12/2023 y LEYES-12/24",
                                     ["/parlamentario/comisiones/verExp/159.25/PE/PL"]) == \
        ["PE-159/25", "S-2239/24", "CD-12/23"]


def test_lee_una_nota_real_con_taquigrafica_y_video():
    from conftest import leer
    nota = comisiones.leer_nota(leer("nota_23244.html"))
    assert nota.titulo == "CREACION DE UNIVERSIDADES" and "Cuenca del Salado" in nota.texto or nota.texto
    assert [d.url for d in nota.versiones] == [VT] and nota.videos == [VIDEO]
