"""Votaciones de una sesión: tablas por oficialismo y oposición, bloque, provincia…, con la clasificación del usuario."""

import csv
import re
from datetime import date

import pytest
from conftest import FIXTURES, ClienteFalso, leer

from informe_expedientes import alineamientos as alin, informe_votos, senadores, votos_sesion as vs
from informe_expedientes.votaciones import texto_pdf, votos_nominales

FECHA, HOY = date(2026, 10, 29), date(2026, 10, 31)


def _alin(**ajustes) -> alin.Alineamientos:
    """Oficialismo: La Libertad Avanza; simpatizante: UCR; oposición: Justicialista. El resto, sin clasificar."""
    a = alin.Alineamientos()
    a.fijar_bloque("UCR - Unión Cívica Radical", "Simpatizante")
    a.fijar_bloque("Justicialista", "Oposición")
    return a


def _res(**opciones) -> vs.ResultadoVotos:
    opciones.setdefault("alineamientos", _alin())
    return vs.leer(ClienteFalso(), FECHA, vs.OpcionesVotos(**opciones), hoy=HOY)


# ============================================================ listado de senadores y actas

def test_listado_oficial_de_senadores():
    lista = senadores.parsear_listado(leer("senadores_listado.json"))
    assert len(lista) == 72 and len({x.provincia for x in lista}) == 24
    abad = next(x for x in lista if x.id == 546)
    assert (abad.legible, abad.provincia, abad.alianza, abad.mandato) == (
        "Abad, Maximiliano", "Buenos Aires", "Juntos por el Cambio", "Hasta 2029")


def test_voto_abreviado_abs_no_se_pierde():
    """Acta 2873: «Corroza, Julieta ABS.» pegaba su nombre con el del senador siguiente y se perdía uno."""
    votos = votos_nominales(texto_pdf((FIXTURES / "acta_2873.pdf").read_bytes()))
    assert len(votos) == 72
    assert dict(votos)["Corroza, Julieta"] == "ABSTENCION" and dict(votos)["Coto, Agustín"] == "AFIRMATIVO"


def test_el_acta_se_cruza_con_el_listado_por_nombre():
    pad = senadores.Padron(senadores.parsear_listado(leer("senadores_listado.json")))
    assert pad.buscar("Royon, Flavia").id == 593
    assert pad.buscar("Álvarez Rivero, Carmen Silvia").legible == "Alvarez Rivero, Carmen"   # el listado sin tilde
    assert pad.buscar("Nadie, Ninguno") is None
    assert pad.buscar("López, Juan") is None                       # hay varias López y ninguna es Juan


def test_votos_nominales_de_un_acta_real():
    votos = votos_nominales(texto_pdf((FIXTURES / "acta_2863.pdf").read_bytes()))
    assert len(votos) == 72 and votos[0] == ("Abad, Maximiliano", "AFIRMATIVO")
    assert sum(1 for _n, v in votos if v == "NEGATIVO") == 2 and sum(1 for _n, v in votos if v == "AUSENTE") == 11


def test_lee_las_actas_de_la_sesion_y_avisa_las_que_no_pudo():
    res = _res()
    assert (res.total_actas, res.leidas) == (26, 9)
    assert res.advertencias[0].startswith("No se pudo leer el voto nominal de 17 de las 26 actas")
    assert not res.sin_identificar                                  # los 72 senadores se reconocen
    carbono = next(v for v in res.votaciones if v.acta.id == 2863)
    assert (carbono.afirmativos, carbono.negativos, carbono.abstenciones, carbono.ausentes) == (59, 2, 0, 11)


def test_sin_las_votaciones_en_particular_por_defecto():
    assert len(_res().mostradas) == 9 - 3                           # 2868, 2869 y 2870 son artículo por artículo
    assert len(_res(incluir_particulares=True).mostradas) == 9


# ============================================================ quién es quién

def test_alineamientos_por_bloque_y_por_senador():
    a = alin.Alineamientos()
    assert a.bloques == {"La Libertad Avanza": "Oficialismo"}                      # el único punto de partida
    pad = senadores.Padron(senadores.parsear_listado(leer("senadores_listado.json")))
    abad, royon = pad.por_id(546), pad.por_id(593)
    assert a.de(abad) == alin.SIN_CLASIFICAR
    a.fijar_bloque("UCR - Unión Cívica Radical", "Simpatizante")
    assert a.de(abad) == "Simpatizante"
    a.fijar_senador(546, "Oposición")                                               # el ajuste manda sobre el bloque
    assert a.de(abad) == "Oposición" and a.ajuste(abad) == "Oposición"
    a.fijar_senador(546, "")                                                        # y se puede quitar
    assert a.de(abad) == "Simpatizante" and a.ajuste(abad) == ""
    a.fijar_bloque("UCR - Unión Cívica Radical", alin.SIN_CLASIFICAR)
    assert a.de(abad) == alin.SIN_CLASIFICAR and a.de(royon) == alin.SIN_CLASIFICAR
    with pytest.raises(ValueError):
        a.fijar_bloque("Justicialista", "Aliado")


def test_alineamientos_se_guardan_y_un_archivo_roto_vuelve_al_punto_de_partida(tmp_path):
    a = _alin()
    a.fijar_senador(546, "Oposición")
    archivo = tmp_path / "alineamientos.json"
    alin.guardar(a, archivo)
    b = alin.cargar(archivo)
    assert b.bloques == a.bloques and b.senadores == {546: "Oposición"}
    archivo.write_text("esto no es json", encoding="utf-8")
    assert alin.cargar(archivo).bloques == {"La Libertad Avanza": "Oficialismo"}
    assert alin.cargar(tmp_path / "no_existe.json").senadores == {}


# ============================================================ análisis

def test_por_grupo_oficialismo_y_oposicion():
    res = _res()
    salud = next(v for v in res.votaciones if v.acta.id == 2867)                   # 42 a 21
    filas = {f.grupo: f for f in vs.por_grupo(salud, "alineamiento", res.alineamientos)}
    assert list(filas) == ["Oficialismo", "Simpatizante", "Oposición", "Sin clasificar"]       # en ese orden
    assert (filas["Oficialismo"].integrantes, filas["Oficialismo"].afirmativos) == (21, 21)    # La Libertad Avanza
    assert (filas["Simpatizante"].integrantes, filas["Simpatizante"].afirmativos) == (10, 10)  # UCR
    assert (filas["Oposición"].integrantes, filas["Oposición"].negativos, filas["Oposición"].ausentes) == (22, 15, 7)
    assert sum(f.integrantes for f in filas.values()) == 72


def test_por_grupo_con_ajuste_individual():
    a = _alin()
    a.fijar_senador(546, "Oposición")                                              # Abad, de la UCR
    res = _res(alineamientos=a)
    salud = next(v for v in res.votaciones if v.acta.id == 2867)
    filas = {f.grupo: f for f in vs.por_grupo(salud, "alineamiento", a)}
    assert filas["Simpatizante"].integrantes == 9 and filas["Oposición"].integrantes == 23
    assert filas["Oposición"].disidentes and filas["Oposición"].disidentes[0].nombre == "Abad, Maximiliano"


@pytest.mark.parametrize("dimension", list(vs.DIMENSIONES))
def test_todas_las_dimensiones_reparten_a_los_72(dimension):
    res = _res()
    assert sum(f.integrantes for f in vs.por_grupo(res.votaciones[0], dimension, res.alineamientos)) == 72


def test_orden_de_los_grupos():
    res = _res()
    vn = res.votaciones[0]
    provincias = [f.grupo for f in vs.por_grupo(vn, "provincia", res.alineamientos)]
    assert provincias == sorted(provincias) and len(provincias) == 24
    bloques = [f.integrantes for f in vs.por_grupo(vn, "bloque", res.alineamientos)]
    assert bloques == sorted(bloques, reverse=True)


def test_mas_ajustadas_y_ausentismo():
    res = _res()
    assert [v.acta.id for v in vs.mas_ajustadas(res, 2)] == [2867, 2872]           # 42-21 (diferencia 21) y 43-11 (32)
    aus = vs.ausentismo(res)
    assert aus[0].porcentaje >= aus[-1].porcentaje
    assert sum(a.ausencias for a in aus) == sum(v.ausentes for v in res.mostradas)


# ============================================================ Excel

def _efectivo(libro, fila: int) -> str:
    """Lo que calcula la fórmula de «Alineamiento» de una fila de «Senadores», leyendo las celdas del libro."""
    sen, tabla = libro["Senadores"], libro["Alineamientos"]
    formula = sen.cell(row=fila, column=7).value
    assert formula == (f'=IF(F{fila}<>"",F{fila},IFERROR(VLOOKUP(B{fila},Alineamientos!$A$6:$B$19,2,FALSE),'
                       f'"Sin clasificar"))')
    ajuste = sen.cell(row=fila, column=6).value
    if ajuste:
        return ajuste
    bloques = {tabla.cell(row=r, column=1).value: tabla.cell(row=r, column=2).value for r in range(6, 20)}
    return bloques.get(sen.cell(row=fila, column=2).value, "Sin clasificar")


def _recalcular(libro) -> dict:
    """Evalúa las fórmulas COUNTIF/COUNTIFS de «Oficialismo y oposición» tal como las evaluaría Excel."""
    sen, hoja = libro["Senadores"], libro["Oficialismo y oposición"]
    efectivos = {r: _efectivo(libro, r) for r in range(6, sen.max_row + 1)}
    salida = {}
    for fila in hoja.iter_rows(min_row=7):
        for c in fila:
            if not (isinstance(c.value, str) and c.value.startswith("=")):
                continue
            m = re.fullmatch(r'=COUNTIF\(Senadores!\$G\$6:\$G\$(\d+),"([^"]+)"\)', c.value)
            if m:
                assert int(m.group(1)) == sen.max_row
                salida[c.coordinate] = sum(1 for v in efectivos.values() if v == m.group(2))
                continue
            m = re.fullmatch(r'=COUNTIFS\(Senadores!\$G\$6:\$G\$(\d+),"([^"]+)",Senadores!([A-Z]+)\$6:\3\$\1,"([^"]+)"\)',
                             c.value)
            assert m, c.value
            assert int(m.group(1)) == sen.max_row
            columna = sen[f"{m.group(3)}5"].column
            salida[c.coordinate] = sum(1 for r in range(6, sen.max_row + 1)
                                       if efectivos[r] == m.group(2) and sen.cell(row=r, column=columna).value == m.group(4))
    return salida


def test_excel_hojas_y_fila_de_cada_senador(tmp_path):
    res = _res()
    from openpyxl import load_workbook
    libro = load_workbook(informe_votos.escribir_xlsx(res, tmp_path / "v.xlsx"))
    assert libro.sheetnames == ["Resumen", "Oficialismo y oposición", "Por bloque", "Por provincia",
                                "Por partido o alianza", "Por fin de mandato", "Senadores", "Alineamientos"]
    assert libro["Resumen"]["A1"].value == "HONORABLE SENADO DE LA NACIÓN"
    assert "29 de octubre de 2026" in libro["Resumen"]["A2"].value
    assert libro["Senadores"].max_row == 5 + 72
    # La tabla de bloques va de mayor a menor: Justicialista (22), La Libertad Avanza (21) y UCR (10).
    assert [libro["Alineamientos"].cell(row=r, column=2).value for r in (6, 7, 8)] == [
        "Oposición", "Oficialismo", "Simpatizante"]


def test_excel_oficialismo_y_oposicion_coincide_con_el_analisis(tmp_path):
    res = _res()
    from openpyxl import load_workbook
    libro = load_workbook(informe_votos.escribir_xlsx(res, tmp_path / "v.xlsx"))
    valores = _recalcular(libro)
    hoja = libro["Oficialismo y oposición"]
    assert hoja["D7"].value.startswith("=COUNTIF(") and valores["D7"] == 21        # senadores de cada categoría
    for j, vn in enumerate(res.mostradas):
        for f in vs.por_grupo(vn, "alineamiento", res.alineamientos):             # omite las categorías vacías
            c0 = 4 + 4 * alin.OPCIONES.index(f.grupo)
            esperado = (f.afirmativos, f.negativos, f.abstenciones, f.ausentes)
            obtenido = tuple(valores[hoja.cell(row=8 + j, column=c0 + i).coordinate] for i in range(4))
            assert obtenido == esperado, (vn.titulo, f.grupo)


def test_excel_el_ajuste_manual_cambia_el_resultado(tmp_path):
    """Si en Excel se marca a un senador como oposición, la hoja lo cuenta ahí (las fórmulas siguen su Ajuste manual)."""
    res = _res()
    from openpyxl import load_workbook
    libro = load_workbook(informe_votos.escribir_xlsx(res, tmp_path / "v.xlsx"))
    antes = _recalcular(libro)
    fila_abad = next(r for r in range(6, 78) if libro["Senadores"].cell(row=r, column=1).value == "Abad, Maximiliano")
    libro["Senadores"].cell(row=fila_abad, column=6).value = "Oposición"            # era de la UCR (simpatizante)
    despues = _recalcular(libro)
    assert (antes["H7"], despues["H7"]) == (10, 9) and (antes["P7"], despues["P7"]) == (22, 23)
    libro["Alineamientos"]["B6"].value = "Oficialismo"                              # y si se cambia un bloque entero
    assert _recalcular(libro)["D7"] == 21 + 22


def test_excel_celdas_de_las_vistas_y_validaciones(tmp_path):
    res = _res()
    from openpyxl import load_workbook
    libro = load_workbook(informe_votos.escribir_xlsx(res, tmp_path / "v.xlsx"))
    hoja = libro["Por bloque"]
    assert [hoja.cell(row=5, column=c).value for c in (1, 2, 3)] == ["Bloque", "Integrantes", "Acta 1"]
    la_libertad = next(r for r in range(7, 21) if hoja.cell(row=r, column=1).value == "La Libertad Avanza")
    salud = [hoja.cell(row=5, column=c).value for c in range(3, 20)].index("Acta 20") + 3
    assert hoja.cell(row=la_libertad, column=salud).value == "21 / 0"
    assert hoja.cell(row=la_libertad, column=salud).fill.fgColor.rgb.endswith("E3F0E6")      # verde: votó a favor
    assert len(libro["Por provincia"]["A"]) >= 24
    validaciones = libro["Senadores"].data_validations.dataValidation
    assert validaciones and "Oposición" in validaciones[0].formula1


# ============================================================ página blanca y CSV

def test_pagina_blanca_con_membrete(tmp_path):
    res = _res()
    html = informe_votos.generar_html(res)
    assert "Honorable Senado de la Nación" in html and "Sesión del 29 de octubre de 2026" in html
    assert "data:image/png;base64," in html and "border-bottom:4px double" in html          # escudo y filete doble
    assert [m for m in re.findall(r"<h2>(.*?)</h2>", html)] == [
        "Votaciones consideradas", "Oficialismo y oposición", "Bloque", "Provincia", "Voto de cada senador"]
    assert "<strong>Oficialismo:</strong> La Libertad Avanza (21)" in html
    assert "<strong>Simpatizante:</strong> UCR - Unión Cívica Radical (10)" in html
    assert "<strong>Oposición:</strong> Justicialista (22)" in html
    assert ">21 / 0<" in html and "Votaron distinto" not in html                           # tabla, no relato
    assert "no es una calificación del Senado" in html


def test_pagina_voto_de_cada_senador_y_enlaces_a_las_actas():
    res = _res()
    html = informe_votos.generar_html(res)
    seccion = html.split("<h2>Voto de cada senador</h2>")[1]
    assert seccion.count("<tr>") == 1 + 72                                                # cabecera + un senador por fila
    fila_abad = next(f for f in seccion.split("</tr>") if "Abad, Maximiliano" in f)
    assert "Buenos Aires" in fila_abad and "Simpatizante" in fila_abad and "Afirm." in fila_abad
    con_pdf = [vn for vn in res.mostradas if vn.acta.url_pdf]
    assert con_pdf
    for vn in con_pdf:
        assert f"<a href='{vn.acta.url_pdf}'>" in html


def test_enlace_de_acta_solo_http_y_sin_pdf():
    vn = _res().mostradas[0]
    vn.acta.url_pdf = "javascript:alert(1)"
    assert "<a " not in informe_votos._enlace_acta(vn)
    vn.acta.url_pdf = ""
    assert informe_votos._enlace_acta(vn) == str(vn.acta.numero_en_sesion)


def test_oposicion_dialoguista_es_una_categoria_entre_simpatizante_y_oposicion():
    assert alin.CATEGORIAS == ("Oficialismo", "Simpatizante", "Oposición dialoguista", "Oposición")
    a = alin.Alineamientos()
    a.fijar_bloque("Justicialista", "Oposición dialoguista")
    assert a.del_bloque("Justicialista") == "Oposición dialoguista"


def test_pagina_avisa_si_no_se_clasifico_a_los_demas():
    res = _res(alineamientos=alin.Alineamientos())                                        # solo LLA como oficialismo
    html = informe_votos.generar_html(res)
    assert "Todavía no se clasificó a los demás bloques" in html


def test_csv_con_alineamiento(tmp_path):
    res = _res()
    informe_votos.escribir_csv(res, tmp_path / "v.csv")
    with open(tmp_path / "v.csv", encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0] == informe_votos.COLUMNAS_CSV and filas[0][-2:] == ["Alineamiento", "Voto"]
    assert len(filas) == 1 + 9 * 72                                                       # todas las leídas
    abad = next(f for f in filas[1:] if f[6] == "Abad, Maximiliano")
    assert abad[5:] == ["546", "Abad, Maximiliano", "UCR - Unión Cívica Radical", "Buenos Aires", "Juntos por el Cambio",
                        "Hasta 2029", "Simpatizante", "Afirmativo"]


def test_generar_todos_los_formatos_y_sin_word(tmp_path):
    avisos = []
    res = vs.generar_votos(ClienteFalso(), FECHA, vs.OpcionesVotos(
        carpeta_salida=tmp_path, alineamientos=_alin(), formatos=("xlsx", "html", "csv", "docx")),
        lambda ev, msg="", **d: avisos.append((ev, msg)), hoy=HOY)
    assert set(res.archivos) == {"xlsx", "html", "csv"}
    assert any(ev == "log" and "no tiene versión en Word" in msg for ev, msg in avisos)


def test_sesion_sin_actas_avisa():
    res = vs.leer(ClienteFalso(), date(2026, 10, 15), vs.OpcionesVotos(alineamientos=_alin()), hoy=HOY)
    assert res.votaciones == [] and "no tiene actas del 15/10/2026" in res.advertencias[0]
