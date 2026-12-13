"""Convocatoria a sesiones extraordinarias (PE-366/26): el anexo del decreto enumera los asuntos."""

from pathlib import Path

from informe_expedientes import convocatoria

TEXTO = (Path(__file__).parent / "fixtures" / "convocatoria_pe_366_26.txt").read_text(encoding="utf-8")


def test_reconoce_la_convocatoria_y_su_vigencia():
    assert convocatoria.es_convocatoria(TEXTO) and not convocatoria.es_convocatoria("Orden del Día N° 366/26")
    conv = convocatoria.leer_anexo(TEXTO)
    assert (conv.desde, conv.hasta) == ("1° de diciembre de 2026", "31 de diciembre de 2026")


def test_lee_el_texto_del_ocr_con_espacios_perdidos_y_un_renglon_menos():
    ocr = (Path(__file__).parent / "fixtures" / "pe_366_26_ocr.txt").read_text(encoding="utf-8")
    conv = convocatoria.leer_anexo(ocr)
    assert (conv.desde, conv.hasta) == ("1° de diciembre de 2026", "31 de diciembre de 2026")
    assert [a.orden for a in conv.asuntos] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 11]
    assert convocatoria.ordinales_faltantes(conv) == [10]               # el OCR se salteó el renglón 10
    assert [x.corto for x in conv.expedientes_senado] == ["CD-6/26", "S-83/26", "S-72/26", "S-58/26", "S-2044/26", "CD-1/26"]
    assert [a.mensaje for a in conv.asuntos[:4]] == ["PEN 275/26", "JGM 43/26", "PEN 181/26", "PEN 110/26"]
    assert conv.asuntos[0].expediente_diputados == "10-PE-2026"
    assert [a.orden for a in conv.a_enviar] == [9, 11]


def test_once_asuntos_en_orden():
    conv = convocatoria.leer_anexo(TEXTO)
    assert [a.orden for a in conv.asuntos] == list(range(1, 12))
    assert conv.asuntos[3].titulo == "Proyecto de Ley de Reforma Electoral Integral"
    assert conv.asuntos[2].titulo.endswith("(\"Súper RIGI\")") and "Msje" not in conv.asuntos[2].titulo


def test_expedientes_del_senado():
    conv = convocatoria.leer_anexo(TEXTO)
    assert [a.expediente_senado.corto if a.expediente_senado else None for a in conv.asuntos] == [
        None, None, "CD-6/26", "S-83/26", "S-72/26", "S-58/26", "S-2044/26", "CD-1/26", None, None, None]
    assert [x.corto for x in conv.expedientes_senado] == ["CD-6/26", "S-83/26", "S-72/26", "S-58/26", "S-2044/26", "CD-1/26"]


def test_mensajes_y_numeracion_de_diputados_aparte():
    a = convocatoria.leer_anexo(TEXTO).asuntos
    assert (a[0].mensaje, a[0].expediente_diputados, a[0].expediente_senado) == ("PEN 275/26", "10-PE-2026", None)
    assert (a[1].mensaje, a[1].expediente_diputados) == ("JGM 43/26", "13-JGM-2026")
    assert a[3].mensaje == "PEN 110/26" and a[7].mensaje == "PEN 21/26"
    assert (a[3].etiqueta_diputados, a[4].etiqueta_diputados, a[5].etiqueta_diputados) == ("CD-0108", "CD-96/26", "CD-0076")


def test_asuntos_a_ser_enviados():
    conv = convocatoria.leer_anexo(TEXTO)
    assert [a.orden for a in conv.a_enviar] == [9, 10, 11]
    assert conv.asuntos[8].titulo.startswith("Proyecto de Ley de Fortalecimiento de la Alianza Estratégica")


def test_pdf_con_texto_propio_numera_al_final_de_cada_renglon():
    """PE-193/23: el PDF (GDE) trae texto, y el número de cada asunto va detrás de su renglón, no delante."""
    texto = (Path(__file__).parent / "fixtures" / "pe_193_23_texto.txt").read_text(encoding="utf-8")
    conv = convocatoria.leer_anexo(texto)
    assert [a.orden for a in conv.asuntos] == list(range(1, 12))
    assert conv.asuntos[0].titulo == "Proyecto de Ley de reforma de las funciones del Estado"
    assert conv.asuntos[1].expediente_senado.corto == "CD-4/22"
    assert [a.mensaje for a in conv.asuntos[4:9]] == ["PEN 230/19", "PEN 120/19", "PEN 99/19", "PEN 133/19", "PEN 98/19"]
    assert not conv.asuntos[3].a_enviar                     # «cuando razones de gobierno lo requieran» no es «a ser enviado»
    assert convocatoria.ordinales_faltantes(conv) == []
