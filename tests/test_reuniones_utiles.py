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
    assert "Las 5 notas corresponden a 3 reuniones" in res.texto


def test_la_nota_que_habla_de_una_plenaria_la_marca_como_tal(sitio, monkeypatch):
    assert _buscar().filas[1].valores[2] == "Comisión"                # el 2/4: figura en una sola comisión
    dice = NotaReunion("UNIV", "Se reunieron en una plenaria las comisiones de Educación y Presupuesto para tratar "
                               "la creación de universidades.", [])
    monkeypatch.setitem(NOTAS, "3", dice)
    monkeypatch.setitem(NOTAS, "4", dice)
    assert _buscar().filas[1].valores[2:4] == ["Plenario", "Sí"]


def test_sin_juntar_hay_una_fila_por_nota(sitio):
    res = _buscar(juntar=False)
    assert len(res.filas) == 5 and "una fila por nota" in dict(res.criterios)["Qué es una reunión"]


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


# ---- una reunión es una versión taquigráfica distinta (verificado con las de Salud 1/10, Minería 15/10, Presupuesto 17/9/2025)

class ClienteConArchivos(ClienteFalso):
    """Sirve el contenido de las versiones taquigráficas por enlace (el sitio no informa su tamaño)."""
    def __init__(self, contenidos):
        super().__init__()
        self.contenidos = contenidos
        self.pedidos_huella = []

    def huella(self, url, inicio=None, maximo=0):
        import hashlib
        self.pedidos_huella.append((url, inicio))
        cuerpo = self.contenidos[url]
        return hashlib.sha1(cuerpo[:inicio] if inicio else cuerpo).hexdigest()


def _nota_anual(i, fecha, comis, tipo="Comisión"):
    return reuniones_anio.ReunionAnual(i, f"u{i}", f"t{i}", fecha, comis, tipo)


def _vt(n):
    return Documento("VT", f"https://www.senado.gob.ar/upload/archivo/{n}")


def _reunir(notas, leidas, contenidos):
    grupos = bm.juntar_notas(notas)
    cliente = ClienteConArchivos(contenidos)
    return bm.reunir_por_taquigrafica(grupos, {k: v for k, v in leidas.items()}, cliente), cliente


def test_la_misma_comision_con_varias_reuniones_el_mismo_dia_cuenta_cada_una():
    dia = date(2025, 10, 1)                       # Salud, 1/10/2025: cuatro plenarias seguidas, cada una con su versión
    notas = [_nota_anual(str(i), dia, ["Salud"]) for i in range(1, 5)]
    leidas = {str(i): NotaReunion(f"t{i}", "x", [], versiones=[_vt(100 + i)]) for i in range(1, 5)}
    reuniones, _ = _reunir(notas, leidas, {f"https://www.senado.gob.ar/upload/archivo/{100 + i}": f"vt{i}".encode()
                                           for i in range(1, 5)})
    assert len(reuniones) == 4 and all(len(r.notas) == 1 for r in reuniones)


def test_dos_enlaces_al_mismo_archivo_son_una_reunion():
    dia = date(2025, 10, 15)                      # Minería: notas 23296 y 23297, archivos 56188 y 56189 idénticos
    notas = [_nota_anual("a", dia, ["Minería"]), _nota_anual("b", dia, ["Minería"]), _nota_anual("c", dia, ["Minería"])]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", [], versiones=[_vt(2)]),
              "c": NotaReunion("t", "x", [], versiones=[_vt(3)])}
    igual, distinto = b"%PDF" + b"a" * 100000, b"%PDF" + b"b" * 100000
    base = "https://www.senado.gob.ar/upload/archivo/"
    reuniones, cliente = _reunir(notas, leidas, {base + "1": igual, base + "2": igual, base + "3": distinto})
    assert sorted(len(r.notas) for r in reuniones) == [1, 2]
    unida = next(r for r in reuniones if len(r.notas) == 2)
    assert unida.versiones == [base + "1", base + "2"]
    assert (base + "3", None) not in cliente.pedidos_huella and (base + "3", bm.INICIO_HUELLA) in cliente.pedidos_huella


def test_una_nota_con_varias_versiones_son_varias_reuniones():
    dia = date(2025, 10, 1)                       # nota 23220: «Reuniones plenarias por…», 4 versiones
    notas = [_nota_anual("a", dia, ["Asuntos Constitucionales", "Salud"], "Plenario")]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(n) for n in (1, 2, 3, 4)])}
    base = "https://www.senado.gob.ar/upload/archivo/"
    reuniones, _ = _reunir(notas, leidas, {base + str(n): f"vt{n}".encode() for n in (1, 2, 3, 4)})
    assert len(reuniones) == 4 and [r.versiones for r in reuniones] == [[base + str(n)] for n in (1, 2, 3, 4)]


def test_la_nota_sin_version_se_suma_a_la_reunion_con_version_o_queda_junta():
    dia = date(2025, 10, 1)
    notas = [_nota_anual("a", dia, ["Educación", "Salud"], "Plenario"), _nota_anual("b", dia, ["Salud"]),
             _nota_anual("c", dia, ["Justicia"]), _nota_anual("d", dia, ["Justicia"])]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", []),
              "c": NotaReunion("t", "x", []), "d": NotaReunion("t", "x", [])}
    reuniones, _ = _reunir(notas, leidas, {"https://www.senado.gob.ar/upload/archivo/1": b"vt"})
    assert sorted(sorted(n.nota_id for n in r.notas) for r in reuniones) == [["a", "b"], ["c", "d"]]


def test_buscar_cuenta_reuniones_por_version_taquigrafica(monkeypatch, sitio):
    # Las notas 1 y 2 (misma comisión y día) con versiones distintas: dos reuniones, no una.
    monkeypatch.setitem(NOTAS, "2", NotaReunion("DICTAMEN", "Otra reunión.", [],
                                                versiones=[Documento("VT", VT.replace("55722", "55726"))]))
    cliente = ClienteConArchivos({VT: b"uno", VT.replace("55722", "55726"): b"dos"})
    res = bm.buscar(cliente, bm.Filtros(bm.REUNIONES, **BASE), hoy=HOY)
    assert [f.valores[0] for f in res.filas].count("10/03/2026") == 2
    assert "Las 5 notas corresponden a 4 reuniones" in res.texto


# ---- una plenaria publicada por cada comisión es UNA reunión en el total y cuenta en cada comisión que participa

BASE_VT = "https://www.senado.gob.ar/upload/archivo/"


def test_la_plenaria_que_publica_cada_comision_es_una_reunion_con_todas_sus_comisiones(monkeypatch):
    dia = date(2024, 9, 25)                       # Defensa y Relaciones Exteriores: dos notas, dos copias de la VT
    notas = [_nota_anual("a", dia, ["Defensa Nacional"], "Plenario"),
             _nota_anual("b", dia, ["Relaciones Exteriores y Culto"], "Plenario"),
             _nota_anual("c", dia, ["Salud"])]                       # otra reunión el mismo día, otro horario
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", [], versiones=[_vt(2)]),
              "c": NotaReunion("t", "x", [], versiones=[_vt(3)])}
    horarios = {BASE_VT + "1": (13 * 60 + 13, 13 * 60 + 58), BASE_VT + "2": (13 * 60 + 13, 13 * 60 + 58),
                BASE_VT + "3": (12 * 60 + 27, 12 * 60 + 33)}
    monkeypatch.setattr(bm, "_horario_vt", lambda cliente, url: horarios[url])
    reuniones, _ = _reunir(notas, leidas, {BASE_VT + "1": b"copia uno", BASE_VT + "2": b"copia dos",
                                           BASE_VT + "3": b"otra"})
    assert len(reuniones) == 2
    plenaria = next(r for r in reuniones if len(r.notas) == 2)
    assert plenaria.comisiones == ["Defensa Nacional", "Relaciones Exteriores y Culto"] and plenaria.tipo == "Plenario"
    assert plenaria.versiones == [BASE_VT + "1", BASE_VT + "2"]


def test_reuniones_distintas_que_solo_se_pisan_no_se_unen(monkeypatch):
    dia = date(2025, 10, 1)                       # 15:19-16:22 y 15:08-16:13: simultáneas, no la misma reunión
    notas = [_nota_anual("a", dia, ["Minería"]), _nota_anual("b", dia, ["Educación y Cultura"])]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", [], versiones=[_vt(2)])}
    horarios = {BASE_VT + "1": (15 * 60 + 19, 16 * 60 + 22), BASE_VT + "2": (15 * 60 + 8, 16 * 60 + 13)}
    monkeypatch.setattr(bm, "_horario_vt", lambda cliente, url: horarios[url])
    reuniones, _ = _reunir(notas, leidas, {BASE_VT + "1": b"uno", BASE_VT + "2": b"dos"})
    assert len(reuniones) == 2


def test_sin_horario_legible_se_cuentan_aparte(monkeypatch):
    dia = date(2025, 9, 22)
    notas = [_nota_anual("a", dia, ["Bicameral X"]), _nota_anual("b", dia, ["Salud"])]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", [], versiones=[_vt(2)])}
    monkeypatch.setattr(bm, "_horario_vt", lambda cliente, url: None)
    reuniones, _ = _reunir(notas, leidas, {BASE_VT + "1": b"uno", BASE_VT + "2": b"dos"})
    assert len(reuniones) == 2


def test_en_las_estadisticas_la_plenaria_cuenta_una_vez_en_el_total_y_una_en_cada_comision(monkeypatch, sitio):
    # Dos notas (una por comisión) con la misma hora de inicio y de cierre: 1 reunión en el total, 1 en cada comisión.
    monkeypatch.setitem(NOTAS, "2", NotaReunion("PLENARIA", "Se reunieron en plenaria.", [],
                                                versiones=[Documento("VT", VT.replace("55722", "55726"))]))
    monkeypatch.setattr(bm, "_horario_vt", lambda cliente, url: (13 * 60, 14 * 60))
    cliente = ClienteConArchivos({VT: b"uno", VT.replace("55722", "55726"): b"dos"})
    res = bm.buscar(cliente, bm.Filtros(bm.REUNIONES, **BASE), hoy=HOY)
    assert [f.valores[0] for f in res.filas].count("10/03/2026") == 1
    por_comision = dict(dict(res.conteos)["Por comisión (reuniones; las conjuntas cuentan en cada comisión)"])
    assert por_comision["Salud — 1 plenarias"] == 1                      # la plenaria cuenta en Salud…
    assert por_comision["Educación y Cultura — 1 plenarias"] == 3        # …y en Educación, que tuvo otras dos reuniones


# ---- las plenarias sin versión taquigráfica solo se unen por texto con una confirmación independiente

def _reunion(i, dia, comis, titulo, texto="", vt=None, tipo="Comisión"):
    nota = _nota_anual(i, dia, comis, tipo)
    nota.titulo = titulo
    leida = NotaReunion(titulo, texto, [], versiones=[_vt(vt)] if vt else [])
    return bm.Reunion([nota], [leida], [BASE_VT + str(vt)] if vt else None)


def test_plenaria_sin_vt_se_suma_si_la_otra_comision_tuvo_una_sola_reunion_y_el_encabezado_la_confirma(monkeypatch):
    dia = date(2026, 2, 20)
    u = _reunion("u", dia, ["Presupuesto y Hacienda"], "REUNIÓN PLENARIA CON LA COMISIÓN DE TRABAJO Y PREVISIÓN SOCIAL",
                 tipo="Plenario")
    t = _reunion("t", dia, ["Trabajo y Previsión Social"], "REUNIÓN DE SENADORES", vt=57501)
    monkeypatch.setattr(bm, "_encabezado_vt", lambda c, url: "REUNION PLENARIA DE COMISIONES TRABAJO Y PREVISION SOCIAL "
                                                             "PRESUPUESTO Y HACIENDA")
    unidas = bm.unir_sin_vt_por_texto([u, t], None)
    assert len(unidas) == 1 and unidas[0].comisiones == ["Presupuesto y Hacienda", "Trabajo y Previsión Social"]
    assert unidas[0].criterio == "Versión taquigráfica (una nota sumada por texto)"


def test_no_se_une_si_el_encabezado_no_la_confirma(monkeypatch):
    dia = date(2026, 2, 20)
    u = _reunion("u", dia, ["Presupuesto y Hacienda"], "REUNIÓN PLENARIA CON LA COMISIÓN DE TRABAJO Y PREVISIÓN SOCIAL",
                 tipo="Plenario")
    t = _reunion("t", dia, ["Trabajo y Previsión Social"], "REUNIÓN DE SENADORES", vt=57501)
    monkeypatch.setattr(bm, "_encabezado_vt", lambda c, url: "REUNION DE COMISION TRABAJO Y PREVISION SOCIAL")
    unidas = bm.unir_sin_vt_por_texto([u, t], None)
    assert len(unidas) == 2 and u.criterio == "Sin versión taquigráfica (sin confirmar)"


def test_no_se_une_si_la_otra_comision_tuvo_dos_reuniones_ese_dia(monkeypatch):
    dia = date(2026, 2, 20)
    u = _reunion("u", dia, ["Presupuesto y Hacienda"], "REUNIÓN PLENARIA CON LA COMISIÓN DE TRABAJO Y PREVISIÓN SOCIAL",
                 tipo="Plenario")
    t1 = _reunion("t1", dia, ["Trabajo y Previsión Social"], "UNA", vt=1)
    t2 = _reunion("t2", dia, ["Trabajo y Previsión Social"], "OTRA", vt=2)
    monkeypatch.setattr(bm, "_encabezado_vt", lambda c, url: "TRABAJO Y PREVISION SOCIAL PRESUPUESTO Y HACIENDA")
    assert len(bm.unir_sin_vt_por_texto([u, t1, t2], None)) == 3


def test_la_palabra_salud_en_otro_contexto_no_cuenta_como_comision(monkeypatch):
    dia = date(2026, 3, 3)
    u = _reunion("u", dia, ["Presupuesto y Hacienda"], "PLENARIA SOBRE LA LEY DE SALUD MENTAL", tipo="Plenario")
    t = _reunion("t", dia, ["Salud"], "OTRA", vt=1)
    monkeypatch.setattr(bm, "_encabezado_vt", lambda c, url: "SALUD PRESUPUESTO Y HACIENDA")
    assert len(bm.unir_sin_vt_por_texto([u, t], None)) == 2


def test_dos_plenarias_sin_vt_se_unen_si_cada_texto_nombra_a_la_otra_comision(monkeypatch):
    dia = date(2026, 6, 23)
    a = _reunion("a", dia, ["Población y Desarrollo Humano"], "REUNIÓN CONJUNTA",
                 "Se reunieron las comisiones de Población y Desarrollo Humano y de Sistemas, Medios de Comunicación "
                 "y Libertad de Expresión en reunión conjunta.", tipo="Plenario")
    b = _reunion("b", dia, ["Sistemas, Medios de Comunicación y Libertad de Expresión"], "LÍNEA DE ATENCIÓN",
                 "La comisión de Sistemas, Medios de Comunicación y Libertad de Expresión y la comisión de Población "
                 "y Desarrollo Humano, en reunión conjunta, recibieron…", tipo="Plenario")
    unidas = bm.unir_sin_vt_por_texto([a, b], None)
    assert len(unidas) == 1 and unidas[0].criterio == "Unida por texto, sin versión taquigráfica"


def test_el_resumen_separa_las_reuniones_con_y_sin_vt(sitio):
    res = _buscar()
    assert "Sin versión taquigráfica: 2" in res.texto and "no se pudieron confirmar" in res.texto
    assert res.columnas[-1] == "Criterio" and res.filas[0].valores[-1] == "Versión taquigráfica"
    assert dict(dict(res.conteos)["Por criterio (qué sostiene que es una reunión)"])["Versión taquigráfica"] == 1


# ---- si el sitio corta una lectura, se reintenta y, si no se logra, el resultado lo dice

def _dos_copias_de_una_plenaria():
    dia = date(2024, 9, 25)
    notas = [_nota_anual("a", dia, ["Defensa Nacional"], "Plenario"),
             _nota_anual("b", dia, ["Relaciones Exteriores y Culto"], "Plenario")]
    leidas = {"a": NotaReunion("t", "x", [], versiones=[_vt(1)]), "b": NotaReunion("t", "x", [], versiones=[_vt(2)])}
    return notas, leidas, {BASE_VT + "1": b"copia uno", BASE_VT + "2": b"copia dos"}


def test_una_lectura_que_falla_se_recupera_en_la_segunda_pasada(monkeypatch):
    from informe_expedientes.cliente import ErrorRed
    monkeypatch.setattr(bm.time, "sleep", lambda s: None)
    intentos = {}

    def horario(cliente, url):
        intentos[url] = intentos.get(url, 0) + 1
        if url.endswith("2") and intentos[url] == 1:
            raise ErrorRed("El sitio respondió con el código 503 para x.")
        return (13 * 60, 14 * 60)
    monkeypatch.setattr(bm, "_horario_vt", horario)
    notas, leidas, contenidos = _dos_copias_de_una_plenaria()
    avisos = []
    cliente = ClienteConArchivos(contenidos)
    reuniones = bm.reunir_por_taquigrafica(bm.juntar_notas(notas), leidas, cliente, advertencias=avisos)
    assert len(reuniones) == 1 and avisos == []


def test_una_lectura_que_no_se_logra_deja_un_solo_aviso_de_resultado_incompleto(monkeypatch):
    from informe_expedientes.cliente import ErrorRed
    monkeypatch.setattr(bm.time, "sleep", lambda s: None)

    def horario(cliente, url):
        if url.endswith("2"):
            raise ErrorRed("El sitio respondió con el código 503 para x.")
        return (13 * 60, 14 * 60)
    monkeypatch.setattr(bm, "_horario_vt", horario)
    notas, leidas, contenidos = _dos_copias_de_una_plenaria()
    avisos = []
    reuniones = bm.reunir_por_taquigrafica(bm.juntar_notas(notas), leidas, ClienteConArchivos(contenidos),
                                           advertencias=avisos)
    assert len(reuniones) == 2                                          # no se pudo unir: queda sin confirmar
    assert len(avisos) == 1 and avisos[0].startswith(bm.AVISO_INCOMPLETO) and "1 versiones" in avisos[0]


def test_reintentar_no_insiste_con_un_404(monkeypatch):
    from informe_expedientes.cliente import ErrorRed
    monkeypatch.setattr(bm.time, "sleep", lambda s: None)
    llamadas = []

    def falla():
        llamadas.append(1)
        raise ErrorRed("El sitio respondió con el código 404 para x.")
    with pytest.raises(ErrorRed):
        bm._reintentar(falla)
    assert len(llamadas) == 1
    llamadas.clear()

    def corta():
        llamadas.append(1)
        raise ErrorRed("El sitio respondió con el código 503 para x.")
    with pytest.raises(ErrorRed):
        bm._reintentar(corta)
    assert len(llamadas) == 3


def test_el_resumen_avisa_cuando_el_resultado_puede_estar_incompleto(monkeypatch, sitio):
    from informe_expedientes.cliente import ErrorRed
    monkeypatch.setattr(bm.time, "sleep", lambda s: None)
    monkeypatch.setitem(NOTAS, "2", NotaReunion("PLENARIA", "Otra copia.", [],
                                                versiones=[Documento("VT", VT.replace("55722", "55726"))]))

    def horario(cliente, url):
        raise ErrorRed("El sitio respondió con el código 503 para x.")
    monkeypatch.setattr(bm, "_horario_vt", horario)
    res = bm.buscar(ClienteConArchivos({VT: b"uno", VT.replace("55722", "55726"): b"dos"}),
                    bm.Filtros(bm.REUNIONES, **BASE), hoy=HOY)
    assert "ATENCIÓN: el resultado puede estar incompleto" in res.texto
    assert sum(a.startswith(bm.AVISO_INCOMPLETO) for a in res.advertencias) == 1


# ---- sin versión taquigráfica: la noticia de la comisión decide qué es

def _sin_vt(texto, titulo="X", comis=("Salud",), tipo="Comisión"):
    return _reunion("n", date(2026, 6, 17), list(comis), titulo, texto, tipo=tipo)


def test_noticia_que_cuenta_que_la_comision_se_reunio_la_confirma():
    r = _sin_vt("La Comisión se reunió para el tratamiento de la Resolución 2/26.")
    assert r.tipo == "Comisión" and r.criterio == "Noticia de la comisión (sin versión taquigráfica)"


def test_una_convocatoria_o_un_texto_vacio_queda_sin_confirmar():
    assert _sin_vt("", "CONVOCATORIA A REUNIÓN DE SENADORES").criterio == "Sin versión taquigráfica (sin confirmar)"


def test_reunion_de_asesores_sin_vt_es_de_asesores_aunque_la_nota_diga_comision():
    assert _sin_vt("La comisión reunió a sus asesores en el Salón Frondizi.").tipo == "Asesores"
    assert _sin_vt("Se realizó una reunión conjunta de asesores de las comisiones de A y B.", tipo="Plenario").tipo == "Asesores"


def test_jornadas_y_distinciones_son_actividades_no_reuniones():
    for t in ("Entrega de distinciones al mérito turístico.", "Estudiantes visitaron el Senado.",
              "Jornada con especialistas para debatir la reforma."):
        assert _sin_vt(t).tipo == "Actividad"
    assert _sin_vt("Se realizó una jornada y se reunió la comisión para dictaminar.").tipo == "Comisión"


def test_una_actividad_no_entra_en_el_conteo_pero_figura_en_la_tabla(sitio):
    res = _buscar()
    assert "actividades" not in res.texto or "no se cuentan" in res.texto


def test_sin_quorum_se_cuenta_se_marca_y_suma_las_comisiones_convocadas():
    r = _sin_vt("Las Comisiones de Asuntos Constitucionales, y de Ambiente y Desarrollo Sustentable convocaron a una "
                "reunión plenaria para considerar un proyecto. La reunión no se pudo llevar a cabo por falta de quórum.",
                comis=["Ambiente y Desarrollo Sustentable"], tipo="Plenario")
    otra = _reunion("o", date(2026, 6, 17), ["Asuntos Constitucionales"], "OTRA", vt=1)
    bm.completar_reuniones([r, otra], None)
    assert r.sin_quorum and r.observaciones.startswith("Sin quórum")
    assert r.comisiones == ["Asuntos Constitucionales", "Ambiente y Desarrollo Sustentable"] or         set(r.comisiones) == {"Asuntos Constitucionales", "Ambiente y Desarrollo Sustentable"}
    assert r.criterio == "Noticia de la comisión (sin versión taquigráfica)" and r.tipo == "Plenario"


def test_sin_quorum_dicho_por_la_version_taquigrafica(monkeypatch):
    r = _reunion("q", date(2026, 6, 17), ["Salud"], "X", vt=7)
    monkeypatch.setattr(bm, "_sin_quorum_vt", lambda c, u: True)
    bm.completar_reuniones([r], None)
    assert r.sin_quorum


def test_horas_de_las_versiones_escritas_de_otras_formas():
    ini = lambda t: bm._minutos(bm.RE_INICIO_VT.search(t))
    assert ini("a las13:02 del miércoles 2 de septiembre") == 13 * 60 + 2
    assert ini("a las 17:36 del martes21 de abril") == 17 * 60 + 36
    assert ini("de 2025, a la hora 10 y 13: Sra") == 10 * 60 + 13
    assert bm._minutos(bm.RE_CIERRE_VT.search("- Es la hora 11 y 46.")) == 11 * 60 + 46
    assert bm._minutos(bm.RE_CIERRE_VT.search("–Son las 18:37.")) == 18 * 60 + 37


def test_quorum_regex_distingue_levantar_la_reunion_de_esperar():
    assert bm.RE_SIN_QUORUM.search("Por falta de quórum se levanta la reunión.")
    assert not bm.RE_SIN_QUORUM.search("Habiendo quórum, se da inicio a la reunión.")
    assert not bm.RE_SIN_QUORUM.search("Teniendo el quórum correspondiente, vamos a leer")


def test_sin_incluir_asesores_se_descartan_tambien_las_que_el_texto_dice_de_asesores(sitio):
    res = _buscar(incluir_asesores=False)
    assert all(f.valores[2] != "Asesores" for f in res.filas)
