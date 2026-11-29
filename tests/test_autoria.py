"""Autoría como categoría de cada expediente: el bloque de sus autores (o su origen), con los bloques actuales."""

from datetime import date

from conftest import FIXTURES, ClienteFalso, leer

from informe_expedientes import autoria, ficha, plan_labor, senadores
from informe_expedientes.busqueda import Consulta
from informe_expedientes.identificador import parsear
from informe_expedientes.sesion import OpcionesSesion, generar_sesion
from informe_expedientes.tematico import OpcionesTematicas, generar_tematico


def _ficha(archivo: str, ident: str):
    return ficha.parsear_ficha(leer(archivo), "https://x", parsear(ident))


def _autoria(excluir: set[int] = frozenset()) -> autoria.Autoria:
    bloques = senadores.parsear_bloques(leer("senadores_bloques.html"))
    return autoria.Autoria({s.id: n for n, xs in bloques.items() for s in xs if s.id not in excluir})


F718, F808, F865 = (_ficha("ficha_s_718_26.html", "S-718/26"), _ficha("ficha_s_808_26.html", "S-808/26"),
                    _ficha("ficha_s_865_26.html", "S-865/26"))
CD14, PE13 = _ficha("ficha_cd_14_24.html", "CD-14/24"), _ficha("ficha_pe_13_26.html", "PE-13/26")


def test_categoria_es_el_bloque_de_los_autores():
    a = _autoria()
    assert a.categoria(F718) == ["Justicialista"]                                  # Capitanich
    assert a.categoria(F808) == ["Primero los Salteños", "Despierta Chubut", "Frente Pro"]    # tres bloques
    assert a.categoria(F865) == ["Movimiento por Misiones"]                        # Rojas Decut y Arce, el mismo bloque
    assert a.firmantes(F808)[0] == ("Royon, Flavia Gabriela", "Primero los Salteños")


def test_muchos_bloques_son_transversales_en_la_celda_y_completos_en_el_excel():
    a = _autoria()
    f645 = _ficha("ficha_s_645_26.html", "S-645/26")
    assert len(a.categoria(f645)) == 10 and a.etiqueta(f645) == "Transversal (10 bloques)"
    assert a.etiqueta(F808) == "Primero los Salteños · Despierta Chubut · Frente Pro"      # hasta tres, se nombran


def test_sin_senadores_la_categoria_es_el_origen():
    a = _autoria()
    assert a.categoria(CD14) == ["Cámara de Diputados"] and a.categoria(PE13) == ["Poder Ejecutivo Nacional"]
    assert a.quienes(CD14) == ""


def test_quienes_firman_y_cuantos_mas():
    a = _autoria()
    assert a.quienes(F718) == "Capitanich, Jorge Milton"
    assert a.quienes(F865) == "Rojas Decut, Sonia Elizabeth y Arce, Carlos Omar"
    assert a.quienes(F808) == "Royon, Flavia Gabriela, Terenzi, Edith Elizabeth y 1 más"
    assert a.texto(F718) == "Justicialista — Capitanich, Jorge Milton"


def test_senador_que_ya_no_esta_en_funciones():
    a = _autoria(excluir={285})                                                     # Capitanich
    assert a.categoria(F718) == [autoria.SIN_BLOQUE]


def test_sin_senadores_no_se_pide_nada():
    cliente = ClienteFalso({})                                                      # si pidiera algo, fallaría
    assert autoria.para_fichas(cliente, [CD14, PE13]) is None and cliente.pedidos == []


def test_sin_la_composicion_de_bloques_avisa_y_sigue():
    avisos = []
    assert autoria.para_fichas(ClienteFalso({}), [F718], lambda ev, msg="", **d: avisos.append((ev, msg))) is None
    assert avisos[0][0] == "advertencia" and "composición de los bloques" in avisos[0][1]


def test_informe_de_sesion_con_la_categoria_en_cada_expediente(tmp_path):
    plan = plan_labor.leer(plan_labor.texto_de_pdf((FIXTURES / "plan_labor_2026-10-28.pdf").read_bytes()), "plan")
    res = generar_sesion(plan, OpcionesSesion(carpeta_salida=tmp_path, formatos=("html", "docx", "xlsx", "csv")),
                         ClienteFalso(), hoy=date(2026, 10, 31))
    assert res.autoria is not None
    html = res.archivos["html"].read_text(encoding="utf-8")
    assert "<th>Autoría</th>" in html and "Autoría por bloque" not in html          # una columna, no una sección
    assert "Primero los Salteños · Despierta Chubut · Frente Pro" in html
    assert "Poder Ejecutivo Nacional" in html and "los bloques son los actuales" in html
    from docx import Document
    doc = Document(str(res.archivos["docx"]))
    celdas = [c.text for t in doc.tables for f in t.rows for c in f.cells]
    assert any("Primero los Salteños · Despierta Chubut · Frente Pro" in c for c in celdas)
    from openpyxl import load_workbook
    libro = load_workbook(res.archivos["xlsx"])
    assert libro.sheetnames == ["Asuntos"]                                          # sin hoja aparte
    encabezados = [c.value for c in libro["Asuntos"][4]]
    assert encabezados[-2:] == ["Autores", "Autoría"]
    carbono = next(f for f in libro["Asuntos"].iter_rows(min_row=5, values_only=True) if f[4] == "S-808/26")
    assert "Royon, Flavia Gabriela" in carbono[-2] and carbono[-1] == "Primero los Salteños; Despierta Chubut; Frente Pro"
    # El CSV de Power BI conserva sus siete columnas de siempre y suma la autoría al final.
    assert open(res.archivos["csv"], encoding="utf-8-sig").readline().strip().split(";")[6:] == [
        "Comisiones", "Autoría", "Autores"]


def test_informe_tematico_con_la_columna_autoria(tmp_path):
    from informe_expedientes import informe_tematico
    consulta = Consulta(palabras=["universidad"], anio_desde=2023, anio_hasta=2026, tipos={"PL", "PR", "PC"})
    res = generar_tematico(consulta, OpcionesTematicas(carpeta_salida=tmp_path, formatos=()), ClienteFalso(),
                           hoy=date(2026, 10, 29))
    assert res.autoria is None                      # ninguno de estos expedientes lo firma un senador
    assert "Autoría" not in informe_tematico.generar_html(res)
    res.autoria = _autoria()
    for it in res.items:                            # se les da autores como a los de la sesión
        if it.ficha and it.hallazgo.ident.corto == "CD-14/24":
            it.ficha.autores = list(F808.autores)
    html = informe_tematico.generar_html(res)
    assert "<th>Autoría</th>" in html and "Primero los Salteños · Despierta Chubut · Frente Pro" in html
    from docx import Document
    docx = informe_tematico.escribir_docx(res, tmp_path / "t.docx")
    celdas = [c.text for t in Document(str(docx)).tables for f in t.rows for c in f.cells]
    assert any("Primero los Salteños · Despierta Chubut · Frente Pro" in c for c in celdas)
    from openpyxl import load_workbook
    libro = load_workbook(informe_tematico.escribir_xlsx(res, tmp_path / "t.xlsx"))
    assert "Autoría" not in libro.sheetnames
    assert [c.value for c in libro["Expedientes"][1]][-2:] == ["Autores", "Autoría"]


def test_la_busqueda_por_autor_no_agrega_la_columna(tmp_path):
    mendoza = senadores.Senador(540, "MENDOZA,SANDRA MARIELA")
    res = generar_tematico(Consulta(anio_desde=2026, anio_hasta=2026, tipos={"PL"}, autores=[mendoza]),
                           OpcionesTematicas(carpeta_salida=tmp_path, formatos=()), ClienteFalso(),
                           hoy=date(2026, 10, 31))
    assert res.autoria is None                      # ya es una búsqueda por autor
