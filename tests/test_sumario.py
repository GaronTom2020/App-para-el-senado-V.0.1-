"""Sumario por reglas (sin IA) de un proyecto o de un dictamen."""

from conftest import FIXTURES
from informe_expedientes import sumario, votaciones

PROYECTO = (
    "PROYECTO DE LEY El Senado y Cámara de Diputados... "
    "Artículo 1°- Objeto. Créase el Programa Nacional de Alfabetización Digital en el ámbito del Ministerio de "
    "Capital Humano, con el fin de garantizar el acceso a la conectividad en escuelas rurales. "
    "Artículo 2°- Autoridad de Aplicación. Será Autoridad de Aplicación el Ministerio de Capital Humano. "
    "Artículo 3°- Modifícase el artículo 11 de la Ley N° 26.206 de Educación Nacional. "
    "Artículo 4°- Derógase el artículo 5° de la ley 24156. "
    "Artículo 5°- Autorízase al Poder Ejecutivo a asignar hasta $ 2.500 millones. La reglamentación se dictará "
    "dentro de los noventa (90) días de su publicación. Ver Ley 27.520. "
    "Artículo 6°- Comuníquese al Poder Ejecutivo Nacional. "
    "FUNDAMENTOS Señor Presidente: La brecha digital en las escuelas rurales afecta el aprendizaje de más de "
    "200.000 alumnos. Este proyecto propone cerrarla en cinco años."
)


def _texto(nombre: str) -> str:
    return votaciones.texto_pdf((FIXTURES / nombre).read_bytes())


def test_proyecto_completo():
    s = sumario.sumariar(PROYECTO)
    assert s.tipo == "proyecto de ley" and s.articulos == 6
    assert s.objeto.startswith("Créase el Programa Nacional de Alfabetización Digital")
    assert dict(s.acciones) == {"crea": ["1"], "modifica": ["3"], "deroga": ["4"], "autoriza": ["5"]}
    assert s.leyes_que_toca == ["Ley 26.206", "Ley 24.156"]       # 24156 se normaliza
    assert s.leyes_citadas == ["Ley 27.520"]
    assert s.plazos == ["90 días"] and s.montos == ["$ 2.500 millones"]
    assert s.organismos == ["Ministerio de Capital Humano"]        # «Autoridad de Aplicación» no es un organismo
    assert s.fundamentos.startswith("La brecha digital") and s.fundamentos.endswith("cinco años.")


def test_texto_es_prosa_con_todo_lo_dicho():
    t = sumario.sumariar(PROYECTO).texto()
    assert "Proyecto de ley de 6 artículos." in t
    assert "Dispone: crea (art. 1); modifica (art. 3); deroga (art. 4); autoriza (art. 5)." in t
    assert "Fija plazos de 90 días y montos de $ 2.500 millones." in t
    assert "Fundamentos:" in t and "Fundamentos:" not in sumario.sumariar(PROYECTO).texto(con_fundamentos=False)


def test_proyecto_de_declaracion():
    s = sumario.sumariar("PROYECTO DE DECLARACIÓN El Senado DECLARA: Artículo 1°- Declarar de interés de este "
                         "Honorable Senado el 50° aniversario de la Escuela N° 12 de Rosario. Artículo 2°- De forma.")
    assert s.tipo == "proyecto de declaración"
    assert dict(s.acciones) == {"declara": ["1"]}
    assert "Escuela N° 12" in s.objeto


def test_numeracion_ignora_referencias_dentro_del_texto():
    """«Artículo 11 de la ley» dentro de un artículo no abre un artículo nuevo."""
    arts = sumario.separar_articulos("Artículo 1°- Modifícase el Artículo 11 de la ley. Artículo 2°- De forma.")
    assert [n for n, _ in arts] == [1, 2]


def test_dictamen_sin_articulado_propio():
    """OD 146/24: aconseja aprobar el proyecto de Diputados tal cual, con una disidencia parcial."""
    s = sumario.sumariar(_texto("od_2024_146.pdf"))
    assert not s.vacio and s.articulos == 0
    assert "aprobación del proyecto de ley venido en revisión" in s.consejo
    assert s.disidencias == ["parcial: Guadalupe Tagliaferri"]
    t = s.texto()
    assert t.startswith("Las comisiones de Educación y Cultura y de Presupuesto y Hacienda aconsejan")
    assert "financiamiento de Universidades Nacionales" in t and "Guadalupe Tagliaferri" in t


def test_dictamen_con_texto_propio():
    """OD 366/26: las comisiones aconsejan un texto propio, y el sumario lee su artículo 1."""
    s = sumario.sumariar(_texto("od_2026_366.pdf"))
    assert s.tipo == "proyecto de ley"
    assert "texto propio" in s.consejo
    assert s.objeto.startswith("La presente ley tiene por objeto establecer el marco jurídico")
    assert s.leyes_citadas == ["Ley 27.520"]


def test_sin_texto_no_inventa_nada():
    assert sumario.sumariar("").vacio and sumario.sumariar("").texto() == ""
    assert sumario.sumariar("Texto sin artículos ni encabezados reconocibles.").texto() == ""


# ============================================================ en los informes

from datetime import date  # noqa: E402

from conftest import ClienteFalso  # noqa: E402

from informe_expedientes import plan_labor  # noqa: E402
from informe_expedientes.servicio import Opciones, generar  # noqa: E402
from informe_expedientes.sesion import OpcionesSesion, generar_sesion  # noqa: E402
from informe_expedientes.tematico import OpcionesTematicas, generar_tematico  # noqa: E402
from informe_expedientes.busqueda import Consulta  # noqa: E402


def test_informe_de_expediente_con_sumario(tmp_path):
    r = generar("CD-14/24", Opciones(carpeta_salida=tmp_path, formatos=("html", "docx"), buscar_reuniones=False,
                                     buscar_agenda=False, incluir_sumario=True), ClienteFalso(), hoy=date(2026, 10, 29))
    assert r.sumario is not None and "aprobación del proyecto de ley venido en revisión" in r.sumario.consejo
    html = r.archivos["html"].read_text(encoding="utf-8")
    assert "Sumario del proyecto" in html and "Lectura automática del texto del proyecto" in html
    assert "Guadalupe Tagliaferri" in html
    from docx import Document
    assert "Sumario del proyecto" in "\n".join(p.text for p in Document(str(r.archivos["docx"])).paragraphs)


def test_sin_la_casilla_el_informe_queda_como_antes(tmp_path):
    cliente = ClienteFalso()
    r = generar("CD-14/24", Opciones(carpeta_salida=tmp_path, formatos=("html",), buscar_reuniones=False,
                                     buscar_agenda=False, buscar_relacionados=False), cliente, hoy=date(2026, 10, 29))
    assert r.sumario is None
    assert "Sumario del proyecto" not in r.archivos["html"].read_text(encoding="utf-8")
    assert not any("downloadOrdenDia" in u for u in cliente.pedidos)      # y no se descargó ningún PDF


def test_sesion_con_sumario(tmp_path):
    plan = plan_labor.leer(plan_labor.texto_de_pdf((FIXTURES / "plan_labor_2026-10-28.pdf").read_bytes()), "plan")
    res = generar_sesion(plan, OpcionesSesion(carpeta_salida=tmp_path, incluir_sumario=True, formatos=("html", "xlsx", "csv")),
                         ClienteFalso(), hoy=date(2026, 10, 31))
    carbono = res.temas[2].resultados[0]
    assert carbono.sumario is not None and "texto propio" in carbono.sumario.consejo
    assert "Sumario:" in res.archivos["html"].read_text(encoding="utf-8")
    from openpyxl import load_workbook
    hoja = load_workbook(res.archivos["xlsx"])["Asuntos"]
    encabezados = [c.value for c in hoja[4]]
    assert "Sumario" in encabezados and encabezados.index("Sumario") < encabezados.index("Situación")
    assert encabezados[-3:] == ["Ficha", "Autores", "Autoría"]                 # la autoría va después de «Ficha»
    # El sumario no entra al CSV de Power BI: sigue con las columnas de siempre más la autoría.
    assert open(res.archivos["csv"], encoding="utf-8-sig").readline().strip().split(";")[:7] == [
        "Fecha de sesión", "Orden", "Expediente", "OD", "Título", "Tipo", "Comisiones"]


def test_tematico_con_sumario(tmp_path):
    consulta = Consulta(palabras=["universidad"], anio_desde=2023, anio_hasta=2026, tipos={"PL", "PR", "PC"})
    res = generar_tematico(consulta, OpcionesTematicas(carpeta_salida=tmp_path, incluir_sumario=True),
                           ClienteFalso(), hoy=date(2026, 10, 29))
    universidades = next(it for it in res.items if it.hallazgo.ident.corto == "CD-14/24")
    assert universidades.sumario is not None and universidades.sumario.disidencias
    assert "Sumario:" in res.archivos["html"].read_text(encoding="utf-8")
    from openpyxl import load_workbook
    assert load_workbook(res.archivos["xlsx"])["Expedientes"].cell(row=1, column=16).value == "Sumario"


# ============================================================ tope de tamaño

class _RespuestaFalsa:
    def __init__(self, tandas, declarado=None, estado=200):
        self.status_code, self.url, self.cerrada = estado, "https://x/y.pdf", False
        self.headers = {"Content-Length": str(declarado)} if declarado is not None else {}
        self._tandas, self.leidas = tandas, 0

    def iter_content(self, _tamanio):
        for t in self._tandas:
            self.leidas += 1
            yield t

    def close(self):
        self.cerrada = True


def _cliente_con(resp):
    from informe_expedientes.cliente import Cliente

    class Sesion:
        def get(self, url, timeout=None, stream=False):
            assert stream                       # con tope, nunca se baja todo de golpe
            return resp

    c = Cliente()
    c._sesion = lambda: Sesion()
    c._esperar_turno = lambda: None
    return c


def test_descarga_con_tope_dentro_del_limite():
    resp = _RespuestaFalsa([b"ab", b"cd"], declarado=4)
    assert _cliente_con(resp).get("https://x/y.pdf", binario=True, max_bytes=10).contenido == b"abcd"
    assert resp.cerrada


def test_descarga_con_tope_corta_si_el_sitio_avisa_el_peso():
    import pytest
    from informe_expedientes.cliente import ArchivoDemasiadoGrande
    resp = _RespuestaFalsa([b"x"] * 5, declarado=20 * 1048576)
    with pytest.raises(ArchivoDemasiadoGrande, match="20 MB"):
        _cliente_con(resp).get("https://x/y.pdf", binario=True, max_bytes=15 * 1048576)
    assert resp.leidas == 0 and resp.cerrada           # no se leyó ni una tanda


def test_descarga_con_tope_corta_a_mitad_si_no_avisa_el_peso():
    import pytest
    from informe_expedientes.cliente import ArchivoDemasiadoGrande
    resp = _RespuestaFalsa([b"x" * 6] * 10)            # sin Content-Length
    with pytest.raises(ArchivoDemasiadoGrande, match="más de"):
        _cliente_con(resp).get("https://x/y.pdf", binario=True, max_bytes=10)
    assert resp.leidas == 2 and resp.cerrada           # se detuvo al pasarse; no leyó las 10 tandas


def test_sumario_omite_el_pdf_pesado_y_lo_avisa(tmp_path, monkeypatch):
    from informe_expedientes import config
    monkeypatch.setattr(config, "MAX_BYTES_PDF_SUMARIO", 100)         # todos los PDF de prueba pesan más

    class Cliente(ClienteFalso):
        def get(self, url, ttl=None, binario=False, max_bytes=None):
            r = super().get(url, ttl, binario)
            if max_bytes and binario and len(r.contenido) > max_bytes:
                from informe_expedientes.cliente import ArchivoDemasiadoGrande
                raise ArchivoDemasiadoGrande(url, max_bytes, len(r.contenido))
            return r

    avisos = []
    r = generar("CD-14/24", Opciones(carpeta_salida=tmp_path, formatos=(), buscar_reuniones=False, buscar_agenda=False,
                                     buscar_relacionados=False, incluir_sumario=True),
                Cliente(), lambda ev, msg="", **d: avisos.append((ev, msg)), hoy=date(2026, 10, 29))
    assert r.sumario is None                                            # sin texto que leer, no inventa nada
    assert any(ev == "advertencia" and "no usa el texto" in msg and "CD-14/24" in msg for ev, msg in avisos)
    assert any("no usa el texto" in a for a in r.advertencias)           # y queda en los avisos del informe
