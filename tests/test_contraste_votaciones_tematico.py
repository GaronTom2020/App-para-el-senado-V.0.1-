"""La búsqueda por tema no se queda con «En comisión» cuando la ficha del Senado va atrasada y el recinto ya votó
(caso S-2044/26: aprobado, pero con el giro sin egreso en la ficha)."""

from datetime import date

from informe_expedientes import tematico
from informe_expedientes.busqueda import Hallazgo
from informe_expedientes.identificador import IdExpediente
from informe_expedientes.modelos import Ficha, Giro, Votacion
from informe_expedientes.situacion import calcular

HOY = date(2026, 12, 11)


def _item_en_comision():
    ident = IdExpediente(2044, 2026, "S", "PL")
    ficha = Ficha(id=ident, url="")
    ficha.fecha_mesa_entradas = date(2026, 9, 1)
    ficha.giros = [Giro("SALUD", 1, date(2026, 9, 1), None)]
    item = tematico.Item(Hallazgo.__new__(Hallazgo))
    item.hallazgo.ident = ident
    item.ficha = ficha
    item.situacion = calcular(ficha, HOY)
    return item


def _votacion():
    return Votacion(1, date(2026, 11, 12), titulo="S-2044/26", tipo="EN GENERAL", resultado="AFIRMATIVO",
                    expedientes=["S-2044/26"])


def test_la_ficha_atrasada_dice_en_comision():
    assert _item_en_comision().situacion.nivel == "en_comision"


def test_si_el_recinto_ya_voto_la_situacion_sale_de_la_votacion_y_lo_aclara(monkeypatch):
    item = _item_en_comision()
    monkeypatch.setattr(tematico.votaciones_mod, "buscar", lambda cliente, ficha, hoy=None, *a, **k: [_votacion()])
    tematico._contrastar_con_votaciones(None, item, HOY)
    s = item.situacion
    assert s.nivel == "aprobado" and s.titulo == "Media sanción del Senado (votada en el recinto)"
    assert any("todavía muestra el giro a" in linea for linea in s.detalle)


def test_sin_votaciones_o_con_el_listado_caido_queda_lo_que_dice_la_ficha(monkeypatch):
    item = _item_en_comision()
    monkeypatch.setattr(tematico.votaciones_mod, "buscar", lambda *a, **k: [])
    tematico._contrastar_con_votaciones(None, item, HOY)
    assert item.situacion.nivel == "en_comision"

    def cae(*_a, **_k):
        raise RuntimeError("sin red")
    monkeypatch.setattr(tematico.votaciones_mod, "buscar", cae)
    tematico._contrastar_con_votaciones(None, item, HOY)
    assert item.situacion.nivel == "en_comision"
