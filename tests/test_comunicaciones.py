"""Comunicaciones dispositivas del PE → plan para la lista de seguimiento."""

from pathlib import Path

from informe_expedientes import comunicaciones, mensajes, resolucion as R
from informe_expedientes.identificador import IdExpediente
from informe_expedientes.modelos import Ficha
from informe_expedientes.seguimiento import Lista

from test_resolucion import _Cliente, _buscar, _extracto_de, OCR


class _Resultado:
    def __init__(self, mensaje):
        self.mensaje = mensaje
        self.ficha = Ficha(id=IdExpediente(366, 2026, "PE", "CE"), url="https://ejemplo")


def _resultado(resolver=True):
    m = mensajes.analizar(OCR)
    if resolver:
        R.resolver(_Cliente(), m, 2026, extracto_de=_extracto_de, buscar_fn=_buscar)
    return _Resultado(m)


def test_el_plan_suma_la_comunicacion_y_los_expedientes_resueltos_con_su_nombre():
    p = comunicaciones.plan(_resultado())
    assert p.grupo == "Convocatoria PE-366/26"
    por_exp = {i.expediente: i for i in p.items}
    assert set(por_exp) == {"PE-366/26", "PE-307/26", "CD-23/26", "PE-305/26", "CD-6/26", "PE-102/26", "S-1844/26",
                            "S-1861/25", "S-2044/26", "CD-1/26"}
    assert "corregido" in por_exp["PE-102/26"].motivo
    assert "S-83/26" not in por_exp                                   # el número erróneo del anexo no se suma
    assert [x.split(".")[0] for x in p.pendientes] == ["9", "11"]     # a ser enviados: todavía no existen
    assert any("asunto 10" in x.lower() for x in p.sin_sumar)         # el OCR del fixture perdió el 10


def test_lo_ambiguo_no_se_suma_y_se_informa():
    m = mensajes.analizar(OCR)
    R.resolver(_Cliente(), m, 2026, extracto_de=lambda c, i: "", buscar_fn=lambda c, q: ([], {}))
    p = comunicaciones.plan(_Resultado(m))
    assert {"CD-6/26", "S-2044/26", "CD-1/26"} <= {i.expediente for i in p.items}      # lo citado sin poder verificar
    assert not {"PE-307/26", "PE-102/26"} & {i.expediente for i in p.items}
    assert any(x.startswith("Asunto 1 ") for x in p.sin_sumar)


def test_aplicar_crea_el_grupo_y_no_duplica(tmp_path):
    lista = Lista(tmp_path / "seg.json")
    lista.agregar("CD-6/26")                                           # ya estaba, sin grupo
    p = comunicaciones.plan(_resultado())
    nuevos, repetidos, errores = comunicaciones.aplicar(lista, p)
    assert (nuevos, repetidos, errores) == (len(p.items) - 1, 1, [])
    assert p.grupo in lista.grupos
    assert {s.expediente for s in lista.del_grupo(p.grupo)} == {i.expediente for i in p.items}
    assert lista.buscar("CD-6/26").grupos == [p.grupo]
    assert comunicaciones.aplicar(lista, p)[:2] == (0, len(p.items))   # repetir no agrega nada
    lista.guardar()
    assert Lista(tmp_path / "seg.json").buscar("PE-102/26").grupos == [p.grupo]


def test_envio_de_un_proyecto_suma_lo_que_nombra_y_un_informe_comun_no_aplica():
    m = mensajes.analizar("Tengo el agrado de dirigirme a Ud. para remitir el proyecto de ley sobre registro de "
                          "armas (S-1234/26) del Mensaje N° 120/2026.")
    p = comunicaciones.plan(_Resultado(m))
    assert p.grupo == "Envío PE-366/26" and [i.expediente for i in p.items] == ["PE-366/26", "S-1234/26"]
    assert not comunicaciones.es_dispositiva(_Resultado(None)) and not comunicaciones.es_dispositiva(None)


def test_envio_con_un_expediente_que_no_es_el_del_proyecto_nombrado_se_avisa_pero_no_se_corrige():
    texto = ("Tengo el agrado de dirigirme a Ud. para remitir el proyecto de ley sobre registro de armas de fuego "
             "(S-1234/26) y el proyecto de ley sobre educación técnica (S-77/26) del Mensaje N° 120/2026.")
    m = mensajes.analizar(texto)
    assert m.contextos == {"S-1234/26": "sobre registro de armas de fuego", "S-77/26": "sobre educación técnica"} or \
        set(m.contextos) == {"S-1234/26", "S-77/26"}
    corpus = {"S-1234/26": "PEREZ: Registro nacional de armas de fuego", "S-77/26": "LOPEZ: Programa de turismo rural"}
    avisos = R.resolver(_Cliente(), m, 2026, extracto_de=lambda c, i: corpus.get(i.corto, ""))
    assert [i.corto for i, _ in m.citados] == ["S-1234/26", "S-77/26"]               # no se reemplaza nada
    assert [r.estado for r in m.resoluciones.values()] == [R.CONFIRMADO, R.DISCREPANTE]
    assert len(avisos) == 1 and "S-77/26" in avisos[0]
    p = comunicaciones.plan(_Resultado(m))
    assert p.avisos and "S-77/26" in p.avisos[0] and "Ojo" in p.texto()
