"""Resolución de cada asunto de la convocatoria PE-366/26 a su expediente, sin fiarse del número citado.

El corpus es el «Senado» simulado con los expedientes que el usuario confirmó a mano (nombres reales del
registro; los extractos son aproximados): sirve para fijar la lógica, no para probar el sitio."""

from pathlib import Path

from informe_expedientes import busqueda, contenido, mensajes, resolucion as R
from informe_expedientes.identificador import parsear

OCR = (Path(__file__).parent / "fixtures" / "pe_366_26_ocr.txt").read_text(encoding="utf-8")

# expediente → extracto (lo que diría la ficha / el buscador del Senado)
CORPUS = {
    "PE-366/26": "Convocatoria a sesiones extraordinarias",
    "CD-1/26": "PODER EJECUTIVO: Proyecto de ley de Hojarasca",
    "S-2044/26": "SENADOR: Proyecto de ley de combate contra el juego ilegal y la ludopatía",
    "CD-6/26": "CAMARA DE DIPUTADOS: Régimen de incentivo para grandes inversiones en nuevas industrias",
    "PE-102/26": "Mensaje N° 110/26 y proyecto de ley de reforma electoral integral",
    "S-1844/26": "MOISES: Régimen de cabotaje, marina mercante y admisión temporaria",
    "S-1861/25": "CARAMBIA: Marco regulatorio para la elaboración, almacenaje, comercialización, mezcla y autoconsumo de biocombustibles",
    "CD-23/26": "Proyecto de ley en revisión de presupuesto general de la administración nacional para el ejercicio fiscal del año 2027",
    "PE-305/26": "JEFATURA DE GABINETE: remite copia del mensaje N° 43/26 y proyecto de ley, ingresado por la H. Cámara de Diputados, de presupuesto general de la administración nacional para el ejercicio fiscal 2027",
    "CD-30/25": "Proyecto de ley en revisión de presupuesto general de la administración nacional para el ejercicio fiscal del año 2026",
    "PE-307/26": "JEFATURA DE GABINETE: remite copia del mensaje N° 275/26 y proyecto de ley, ingresado por la H. Cámara de Diputados, de defensa de la soberanía nacional",
    # los que el anexo cita por error
    "S-83/26": "LOSADA: Declárase la emergencia pública en materia de discapacidad",
    "S-72/26": "KIRCHNER: Régimen de protección de glaciares y ambiente periglaciar",
    "S-58/26": "GALARETTO: Creación del Parque Nacional de la Quebrada",
}


class _Cliente:
    def verificar_cancelacion(self): pass


def _extracto_de(_cliente, ident):
    return CORPUS.get(ident.corto, "")


def _buscar(_cliente, consulta):
    hallazgos = []
    for corto, extracto in CORPUS.items():
        h = busqueda.Hallazgo(parsear(corto), extracto)
        if busqueda.cumple(h, consulta):
            hallazgos.append(h)
    return hallazgos, {}


def _resolver():
    m = mensajes.analizar(OCR)
    R.resolver(_Cliente(), m, 2026, extracto_de=_extracto_de, buscar_fn=_buscar)
    return m


def test_cada_asunto_llega_a_su_expediente_aunque_el_anexo_se_equivoque():
    m = _resolver()
    r = m.resoluciones
    final = {n: (x.estado, x.ident.corto if x.ident else None) for n, x in r.items()}
    assert final[1] == (R.ENCONTRADO, "PE-307/26") and final[2] == (R.ENCONTRADO, "CD-23/26")
    assert final[3] == (R.CONFIRMADO, "CD-6/26") and final[7] == (R.CONFIRMADO, "S-2044/26")
    assert final[8] == (R.CONFIRMADO, "CD-1/26")
    assert final[4] == (R.CORREGIDO, "PE-102/26") and r[4].citado.corto == "S-83/26"
    assert final[5] == (R.CORREGIDO, "S-1844/26") and r[5].citado.corto == "S-72/26"
    assert final[6] == (R.CORREGIDO, "S-1861/25") and r[6].citado.corto == "S-58/26"
    assert final[9][0] == R.PENDIENTE and final[11][0] == R.PENDIENTE


def test_los_expedientes_corregidos_reemplazan_a_los_citados_en_el_informe():
    m = _resolver()
    assert {i.corto for i, _ in m.citados} == {"PE-307/26", "CD-23/26", "PE-305/26", "CD-6/26", "PE-102/26", "S-1844/26",
                                               "S-1861/25", "S-2044/26", "CD-1/26"}
    assert "S-83/26" not in {i.corto for i, _ in m.citados}
    avisos = R.avisos(m)
    assert len(avisos) == 3 and all("corregido" in a for a in avisos) and "S-83/26" in avisos[0]

    class _R:
        mensaje = m
    lineas = contenido.lineas_mensaje(_R)
    linea4 = next(x for x in lineas if x.startswith("4. "))
    assert "PE-102/26" in linea4 and "CORREGIDO" in linea4 and "cita S-83/26" in linea4


def test_si_hay_dos_candidatos_parecidos_no_se_elige_a_ciegas():
    corpus = dict(CORPUS)
    corpus["S-901/26"] = "OTRO: Régimen de cabotaje, marina mercante y admisión temporaria (reproducción)"
    m = mensajes.analizar(OCR)

    def buscar(c, consulta):
        return [h for h in (busqueda.Hallazgo(parsear(k), v) for k, v in corpus.items()) if busqueda.cumple(h, consulta)], {}
    R.resolver(_Cliente(), m, 2026, extracto_de=lambda c, i: corpus.get(i.corto, ""), buscar_fn=buscar)
    r5 = m.resoluciones[5]
    assert r5.estado == R.AMBIGUO and r5.ident is None
    assert {c.ident.corto for c in r5.candidatos} == {"S-1844/26", "S-901/26"}
    assert not {"S-72/26", "S-1844/26", "S-901/26"} & {i.corto for i, _ in m.citados}   # ni el erróneo ni uno al azar
    assert m.resoluciones[4].ident.corto == "PE-102/26"            # el mensaje del Ejecutivo desempata el asunto 4


def test_sin_candidato_claro_queda_sin_identificar_y_sin_ficha_queda_sin_verificar():
    m = mensajes.analizar(OCR)
    sin_nada = lambda c, q: ([], {})
    R.resolver(_Cliente(), m, 2026, extracto_de=lambda c, i: "", buscar_fn=sin_nada)
    assert m.resoluciones[3].estado == R.SIN_VERIFICAR and m.resoluciones[3].ident.corto == "CD-6/26"
    assert m.resoluciones[1].estado == R.SIN_IDENTIFICAR and m.resoluciones[1].ident is None
    assert "CD-6/26" in {i.corto for i, _ in m.citados}                # lo citado se conserva, marcado «sin verificar»


def test_dos_asuntos_no_pueden_resolverse_al_mismo_expediente():
    m = mensajes.analizar(OCR)
    corpus = {"PE-307/26": "Defensa de la soberanía nacional y presupuesto general de la administración nacional"}
    buscar = lambda c, q: ([h for h in (busqueda.Hallazgo(parsear(k), v) for k, v in corpus.items())
                            if busqueda.cumple(h, q)], {})
    R.resolver(_Cliente(), m, 2026, extracto_de=lambda c, i: "", buscar_fn=buscar)
    estados = [m.resoluciones[n].estado for n in (1, 2)]
    assert R.AMBIGUO in estados and not (estados[0] == estados[1] == R.ENCONTRADO)


def test_palabras_de_busqueda_y_puntaje():
    assert R.palabras_de_busqueda('Proyecto de Ley de Régimen de Incentivo para Grandes Inversiones en Nuevas '
                                  'Industrias ("Súper RIGI")')[0] == "RIGI"
    assert R.palabras_de_busqueda("Proyecto de Ley de Defensa de la Soberanía Nacional") == ["SOBERANIA", "DEFENSA"]
    assert R.puntaje("Proyecto de Ley de Hojarasca", "Hojarasca") == 1.0
    assert R.puntaje("Proyecto de Ley de Reforma Electoral Integral", CORPUS["S-83/26"]) == 0.0
    assert R.puntaje("algo", "") is None


