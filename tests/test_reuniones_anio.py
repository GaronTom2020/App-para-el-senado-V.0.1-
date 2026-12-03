import csv
from datetime import date

import pytest
from conftest import ClienteFalso

from informe_expedientes import reuniones_anio
from informe_expedientes.comisiones import EntradaListado

HOY = date(2026, 12, 3)
COMISIONES = {75: "DE EDUCACIÓN Y CULTURA", 78: "DE SALUD", 105: "BICAMERAL PERMANENTE DE TRÁMITE LEGISLATIVO (LEY 26.122)"}


def _entrada(nota, titulo, fecha, seccion="REUNIONES"):
    return EntradaListado(nota, f"https://www.senado.gob.ar/micrositios/nota/{nota}/noticias", titulo, fecha, seccion)


LISTADOS = {
    75: [_entrada("1", "REUNION CONJUNTA DE EDUCACION Y SALUD", date(2026, 3, 10)),
         _entrada("2", "PLENARIO DE COMISIONES", date(2026, 4, 2)),
         _entrada("3", "REUNION DE ASESORES", date(2026, 5, 6), "REUNIONES VARIAS"),
         _entrada("4", "REUNION DE 2025", date(2025, 11, 5)),
         _entrada("5", "INFORME", date(2026, 6, 1), "DOCUMENTACION"),
         _entrada("6", "SIN FECHA", None)],
    78: [_entrada("1", "REUNION CONJUNTA DE EDUCACION Y SALUD", date(2026, 3, 10)),
         _entrada("7", "ABORDAJE DE LA SALUD MENTAL", date(2026, 3, 11))],
    105: [_entrada("8", "ANALISIS DE DNU", date(2026, 3, 12))],
}


@pytest.fixture
def listados(monkeypatch):
    monkeypatch.setattr(reuniones_anio, "nombres_de_comisiones", lambda: COMISIONES)
    monkeypatch.setattr(reuniones_anio, "actualizar_mapa_comisiones", lambda html: 0)
    monkeypatch.setattr(reuniones_anio, "listar_reuniones",
                        lambda cliente, cid, desde, avisar=None: [_copia(e) for e in LISTADOS[cid]])


def _copia(e):
    return EntradaListado(e.nota_id, e.url, e.titulo, e.fecha, e.seccion)


def test_marca_plenarias_y_une_las_conjuntas(listados):
    res = reuniones_anio.recopilar(ClienteFalso(), 2026, True, hoy=HOY)
    por_nota = {r.nota_id: r for r in res.reuniones}
    assert set(por_nota) == {"1", "2", "3", "7", "8"}              # sin 2025, sin documentación y sin fecha
    assert por_nota["1"].tipo == "Plenario" and por_nota["1"].comisiones == ["Educación y Cultura", "Salud"]
    assert por_nota["2"].plenaria                              # el título dice «plenario»
    assert por_nota["3"].tipo == "Asesores"
    assert por_nota["7"].tipo == "Comisión" and not por_nota["7"].plenaria
    assert [r.nota_id for r in res.reuniones] == ["1", "7", "8", "2", "3"]      # por fecha
    assert por_nota["8"].bicameral and por_nota["8"].ambito == "Bicameral" and not por_nota["1"].bicameral
    assert res.comisiones_revisadas == 3
    assert res.desde == date(2026, 1, 1) and res.hasta == HOY
    assert any("sin fecha" in a or "no traen fecha" in a for a in res.advertencias)
    texto = reuniones_anio.resumen(res)
    assert "3 de comisiones unicamerales permanentes (de las cuales 2 plenarias de 2 o más comisiones)" in texto
    assert "1 de comisiones bicamerales" in texto and "1 reuniones de asesores (incluidas" in texto


def test_sin_asesores_y_lo_aclara(listados):
    res = reuniones_anio.recopilar(ClienteFalso(), 2026, False, hoy=HOY)
    assert {r.nota_id for r in res.reuniones} == {"1", "2", "7", "8"}
    assert "sin las reuniones de asesores" in reuniones_anio.resumen(res)
    assert len(res.unicamerales) == 3 and len(res.bicamerales) == 1


def test_anio_pasado_llega_hasta_el_31_de_diciembre(listados):
    res = reuniones_anio.recopilar(ClienteFalso(), 2025, True, hoy=HOY)
    assert res.hasta == date(2025, 12, 31)
    assert [r.nota_id for r in res.reuniones] == ["4"]


def test_por_comision_cuenta_la_conjunta_en_cada_una(listados):
    res = reuniones_anio.recopilar(ClienteFalso(), 2026, True, hoy=HOY)
    cuenta = {c: (a, b) for c, a, b in reuniones_anio.por_comision(res)}
    assert cuenta["Salud"] == (2, 1)
    assert cuenta["Educación y Cultura"] == (3, 2)


def test_archivos(listados, tmp_path):
    from openpyxl import load_workbook

    res = reuniones_anio.recopilar(ClienteFalso(), 2026, True, hoy=HOY)
    archivos = reuniones_anio.escribir(res, tmp_path)
    assert set(archivos) == {"xlsx", "csv", "html"}
    with open(archivos["csv"], encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == reuniones_anio.COLUMNAS
    assert filas[1][:5] == ["10/03/2026", "Unicameral", "Plenario", "Sí", "Educación y Cultura / Salud"]
    assert len(filas) == 6
    hoja = load_workbook(archivos["xlsx"])["Reuniones"]
    assert hoja.cell(row=5, column=4).value == "Sí" and hoja.cell(row=6, column=4).value == "No"
    assert "Por comisión" in load_workbook(archivos["xlsx"]).sheetnames
    html = archivos["html"].read_text(encoding="utf-8")
    assert "Incluye las reuniones de asesores" in html and "ABORDAJE DE LA SALUD MENTAL" in html


def test_con_las_paginas_reales_de_prueba(monkeypatch):
    monkeypatch.setattr(reuniones_anio, "nombres_de_comisiones", lambda: {75: "DE EDUCACIÓN Y CULTURA"})
    res = reuniones_anio.recopilar(ClienteFalso(), 2025, True, hoy=HOY)
    assert res.comisiones_revisadas == 1
    assert res.reuniones and all(r.fecha.year == 2025 for r in res.reuniones)
