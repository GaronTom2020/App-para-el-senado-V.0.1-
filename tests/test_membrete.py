"""Todos los informes llevan el mismo membrete ceremonial y la misma estética sobria."""

import re
import zipfile
from datetime import date

import pytest
from conftest import FIXTURES, ClienteFalso

from informe_expedientes import asuntos_entrados as ae, informe_asuntos, informe_votos, plan_labor, votos_sesion
from informe_expedientes import alineamientos as alin
from informe_expedientes.busqueda import Consulta
from informe_expedientes.seguimiento import Lista, OpcionesSeguimiento, revisar
from informe_expedientes.servicio import Opciones, generar
from informe_expedientes.sesion import OpcionesSesion, generar_sesion
from informe_expedientes.tematico import OpcionesTematicas, generar_tematico

HOY = date(2026, 10, 31)


def _verificar_html(html: str, rotulo: str):
    assert '<header class="membrete">' in html and "Honorable Senado de la Nación" in html
    assert "data:image/png;base64," in html                                    # el escudo va incrustado
    assert f'<p class="membrete-rotulo">{rotulo}</p>' in html
    assert "border-bottom:4px double" in html                                  # el filete doble
    assert "--cupula:#3A3A3A" in html or "<style>:root{--tinta-suave" in html or "@page{size:A4 landscape" in html
    assert "#1A64AB" not in html and "prefers-color-scheme" not in html        # sin azul institucional ni modo oscuro
    assert 'class="membrete"><span>' not in html                               # el membrete viejo ya no está


def _verificar_docx(ruta, rotulo: str):
    from docx import Document
    doc = Document(str(ruta))
    textos = [p.text for p in doc.paragraphs[:6]]
    assert "HONORABLE SENADO DE LA NACIÓN" in textos and rotulo.upper() in textos
    xml = zipfile.ZipFile(ruta).read("word/document.xml").decode("utf-8")
    assert "<pic:pic" in xml and 'w:val="double"' in xml                        # escudo y filete doble
    assert "5A6478" not in xml and "1A64AB" not in xml                         # la paleta azul anterior no queda


def test_expediente_y_orden_del_dia(tmp_path):
    r = generar("CD-14/24", Opciones(carpeta_salida=tmp_path, formatos=("html", "docx"), buscar_reuniones=False,
                                     buscar_agenda=False, buscar_relacionados=False), ClienteFalso(), hoy=HOY)
    _verificar_html(r.archivos["html"].read_text(encoding="utf-8"), "Informe de expediente")
    _verificar_docx(r.archivos["docx"], "Informe de expediente")
    od = generar("OD 366/26", Opciones(carpeta_salida=tmp_path / "od", formatos=("html", "docx"),
                                       buscar_reuniones=False, buscar_agenda=False), ClienteFalso(), hoy=HOY)
    _verificar_html(od.archivos["html"].read_text(encoding="utf-8"), "Informe de orden del día")
    _verificar_docx(od.archivos["docx"], "Informe de orden del día")


def test_sesion(tmp_path):
    plan = plan_labor.leer(plan_labor.texto_de_pdf((FIXTURES / "plan_labor_2026-10-28.pdf").read_bytes()), "plan")
    res = generar_sesion(plan, OpcionesSesion(carpeta_salida=tmp_path, formatos=("html", "docx", "xlsx")),
                         ClienteFalso(), hoy=HOY)
    _verificar_html(res.archivos["html"].read_text(encoding="utf-8"), "Informe de sesión")
    _verificar_docx(res.archivos["docx"], "Informe de sesión")
    from openpyxl import load_workbook
    hoja = load_workbook(res.archivos["xlsx"])["Asuntos"]
    assert hoja["A1"].value == "HONORABLE SENADO DE LA NACIÓN" and hoja["A2"].value.startswith("Informe de sesión del")
    assert hoja["A4"].value == "Orden" and hoja["A4"].fill.fgColor.rgb.endswith("1F3A5F")      # la tabla sigue en la fila 4


def test_tematico(tmp_path):
    consulta = Consulta(palabras=["universidad"], anio_desde=2023, anio_hasta=2026, tipos={"PL", "PR", "PC"})
    res = generar_tematico(consulta, OpcionesTematicas(carpeta_salida=tmp_path), ClienteFalso(), hoy=HOY)
    _verificar_html(res.archivos["html"].read_text(encoding="utf-8"), "Informe temático")
    _verificar_docx(res.archivos["docx"], "Informe temático")
    from openpyxl import load_workbook
    libro = load_workbook(res.archivos["xlsx"])
    assert libro["Resumen"]["A1"].value == "HONORABLE SENADO DE LA NACIÓN"
    assert libro["Expedientes"]["A1"].value == "Expediente"                    # la lista con filtros sigue desde la fila 1


def test_asuntos_entrados(tmp_path):
    res = ae.revisar(ClienteFalso(), ae.Registro.cargar(tmp_path / "ae.json"), desde=date(2026, 10, 21))
    archivos = informe_asuntos.escribir(res, ae.filtrar(res.asuntos, {"PL"}), tmp_path / "informes")
    _verificar_html(archivos["html"].read_text(encoding="utf-8"), "Informe de asuntos entrados")
    _verificar_docx(archivos["docx"], "Informe de asuntos entrados")


def test_seguimiento(tmp_path):
    lista = Lista(tmp_path / "seguimiento.json")
    lista.agregar("PE-99/26")
    res = revisar(lista, ClienteFalso(), OpcionesSeguimiento(buscar_reuniones=False, carpeta_salida=tmp_path), hoy=HOY)
    _verificar_html(res.archivos["html"].read_text(encoding="utf-8"), "Informe de seguimiento")


def test_votaciones(tmp_path):
    a = alin.Alineamientos()
    res = votos_sesion.generar_votos(ClienteFalso(), date(2026, 10, 29), votos_sesion.OpcionesVotos(
        carpeta_salida=tmp_path, alineamientos=a, formatos=("html", "xlsx")), hoy=HOY)
    _verificar_html(res.archivos["html"].read_text(encoding="utf-8"), "Votaciones nominales")
    from openpyxl import load_workbook
    assert load_workbook(res.archivos["xlsx"])["Resumen"]["A1"].value == "HONORABLE SENADO DE LA NACIÓN"


def test_una_sola_definicion_del_membrete():
    """El HTML de votaciones usa el mismo membrete (y la misma hoja de estilos de membrete) que los demás."""
    from informe_expedientes import informe_html
    assert informe_votos.membrete_html is informe_html.membrete_html
    assert informe_votos.ESTILO_MEMBRETE in informe_html.ESTILOS
