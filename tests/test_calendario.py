from datetime import date

from conftest import leer

from informe_expedientes import calendario
from informe_expedientes.calendario import ReunionAgenda, de_la_semana, fusionar, lunes_de, parsear_agenda_completa

HOY = date(2026, 10, 15)


def test_la_agenda_de_una_comision_se_lee_completa_con_su_temario_y_la_reunion_de_asesores():
    r = parsear_agenda_completa(leer("agenda_75.html"), "https://x/agenda/75", "Educación y Cultura", HOY)
    plenaria, asesores = [x for x in r if not x.asesores][0], [x for x in r if x.asesores][0]
    assert plenaria.fecha == date(2026, 10, 20) and plenaria.hora == "15:00"
    assert plenaria.lugar == "FRONDIZI - MORENO"
    assert plenaria.expedientes == ["S-478/26", "S-643/25", "S-311/26"]
    assert asesores.fecha == date(2026, 10, 20) and asesores.hora == "15:00" and asesores.lugar == "FRONDIZI - MORENO"
    assert len(r) == 2


def test_una_agenda_vacia_no_da_reuniones():
    assert parsear_agenda_completa(leer("agenda_vacia.html"), "u", "Salud", HOY) == []


def test_las_plenarias_se_juntan_en_una_fila():
    a = ReunionAgenda(date(2026, 10, 20), "10:00", ["Salud"], "Sala 1", False, "", ["S-1/26"])
    b = ReunionAgenda(date(2026, 10, 20), "10:00", ["Educación y Cultura"], "Sala 1", False, "", ["S-1/26", "S-2/26"])
    c = ReunionAgenda(date(2026, 10, 21), "09:00", ["Salud"], "Sala 2")
    junta = fusionar([a, b, c])
    assert len(junta) == 2
    assert junta[0].comisiones == ["Salud", "Educación y Cultura"] and junta[0].expedientes == ["S-1/26", "S-2/26"]
    assert junta[0].comision == "Salud + Educación y Cultura"


def test_semana_y_filtros():
    reuniones = [ReunionAgenda(date(2026, 10, 20), "10:00", ["Salud"], expedientes=["S-1/26"]),
                 ReunionAgenda(date(2026, 10, 21), "11:00", ["Presupuesto y Hacienda"]),
                 ReunionAgenda(date(2026, 10, 27), "11:00", ["Salud"])]
    lunes = lunes_de(date(2026, 10, 22))
    assert lunes == date(2026, 10, 19)
    assert len(de_la_semana(reuniones, lunes)) == 2
    assert [r.comision for r in de_la_semana(reuniones, lunes, comision="salud")] == ["Salud"]
    assert [r.comision for r in de_la_semana(reuniones, lunes, seguidos={"S-1/26"}, solo_seguidos=True)] == ["Salud"]


def test_titulos():
    assert calendario.titulo_semana(date(2026, 10, 19)) == "19 al 25 de octubre de 2026"
    assert calendario.titulo_semana(date(2026, 10, 26)) == "26 de octubre al 1 de noviembre de 2026"
    assert calendario.titulo_dia(date(2026, 10, 20)) == "Martes 20 de octubre"
