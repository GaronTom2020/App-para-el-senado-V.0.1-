import csv
from datetime import date

from conftest import ClienteFalso, leer
from test_reuniones_anio import listados  # noqa: F401  (fixture con comisiones y reuniones armadas)

from informe_expedientes import busqueda_masa as bm
from informe_expedientes.cliente import Respuesta

B = "https://www.senado.gob.ar"
HOY = date(2026, 12, 3)


class ClienteListados(ClienteFalso):
    """Agrega los listados por POST de sesiones y órdenes del día (páginas guardadas del sitio real)."""

    def get(self, url, ttl=None, binario=False, max_bytes=None):
        if "ordenDelDiaResultado?page=" in url:
            self.pedidos.append(url)
            return Respuesta(url, 200, "<html><body>sin filas</body></html>")
        if url in (bm.URL_SESIONES, bm.URL_ORDENES):
            self.pedidos.append(url)
            return Respuesta(url, 200, "<html></html>")
        return super().get(url, ttl, binario, max_bytes)

    def post(self, url, datos):
        if url == bm.URL_SESIONES:
            self.pedidos.append("POST " + url)
            self.ultimo_post = datos
            return Respuesta(url, 200, leer("sesiones_2025.html"))
        if url == bm.URL_ORDENES_RESULTADO:
            self.pedidos.append("POST " + url)
            self.ultimo_post = datos
            return Respuesta(url, 200, leer("ordenes_2025.html"))
        return super().post(url, datos)


def test_sesiones_por_tipo_y_periodo():
    c = ClienteListados()
    res = bm.buscar(c, bm.Filtros(bm.SESIONES, date(2025, 1, 1), date(2025, 12, 31)), hoy=HOY)
    assert len(res.filas) == 14 and res.texto.startswith("14 sesiones")
    assert c.ultimo_post["busqueda_proyectos[ordenDelDiaPeriodoTac]"] == "2025"
    assert res.filas[0].valores[:2] == ["20/02/2025", "Extraordinaria"]
    assert dict(res.conteos[0][1])["Extraordinaria"] >= 1
    solo = bm.buscar(c, bm.Filtros(bm.SESIONES, date(2025, 1, 1), date(2025, 12, 31), tipo="ESPECIAL"), hoy=HOY)
    assert 0 < len(solo.filas) < 14 and all("special" in f.valores[1].lower() for f in solo.filas)
    marzo = bm.buscar(c, bm.Filtros(bm.SESIONES, date(2025, 2, 21), date(2025, 12, 31)), hoy=HOY)
    assert len(marzo.filas) == 13                             # sin la del 20/02


def test_ordenes_del_dia_por_anio_y_tipo():
    c = ClienteListados()
    res = bm.buscar(c, bm.Filtros(bm.ORDENES, date(2025, 1, 1), date(2025, 12, 31), palabras="universidad", tipo="PL",
                                  numero="706", mas_nuevas_primero=True), hoy=HOY)
    assert c.ultimo_post["busqueda_orden[ordenDelDiaPeriodo]"] == "2025"
    assert c.ultimo_post["busqueda_orden[palabra]"] == "universidad" and c.ultimo_post["tipoExpedientes"] == "PL"
    assert c.ultimo_post["busqueda_orden[ordenDelDiaNumero]"] == "706"
    assert len(res.filas) == 20 and res.texto == "20 registros de 20 órdenes del día."
    assert res.filas[0].valores[0] == "706/2025 (N)" and res.filas[0].valores[2] == "PE-159/25-PL"
    assert any(p.endswith("ordenDelDiaResultado?page=2") for p in c.pedidos)        # sigue por las páginas
    assert dict(res.conteos[0][1])["CA — Comunicaciones de auditoría"] == 12


def test_votaciones_por_tipo_y_resultado():
    c = ClienteListados()
    todas = bm.buscar(c, bm.Filtros(bm.VOTACIONES, date(2026, 1, 1), date(2026, 12, 3)), hoy=HOY)
    assert len(todas.filas) == 165
    assert dict(todas.conteos[0][1])["EN PARTICULAR"] == 101 and dict(todas.conteos[0][1])["OTRAS"] == 12
    generales = bm.buscar(c, bm.Filtros(bm.VOTACIONES, date(2026, 1, 1), date(2026, 12, 3), tipo="EN GENERAL"), hoy=HOY)
    assert len(generales.filas) == 11
    laboral = bm.buscar(c, bm.Filtros(bm.VOTACIONES, date(2026, 1, 1), date(2026, 12, 3), palabras="modernizacion laboral"),
                        hoy=HOY)
    assert laboral.filas and all("MODERNIZACION" in bm.normalizar(f.valores[4]) for f in laboral.filas)
    febrero = bm.buscar(c, bm.Filtros(bm.VOTACIONES, date(2026, 2, 1), date(2026, 2, 28)), hoy=HOY)
    assert febrero.filas and all(f.fecha.month == 2 for f in febrero.filas)


def test_reuniones_con_filtros(listados):
    c = ClienteListados()
    base = dict(desde=date(2026, 1, 1), hasta=date(2026, 12, 3))
    todas = bm.buscar(c, bm.Filtros(bm.REUNIONES, **base), hoy=HOY)
    assert len(todas.filas) == 5 and "2 plenarias de 2 o más comisiones" in todas.texto
    assert [f.valores[2] for f in bm.buscar(c, bm.Filtros(bm.REUNIONES, tipo="Plenario", **base), hoy=HOY).filas] == \
        ["Plenario", "Plenario"]
    bi = bm.buscar(c, bm.Filtros(bm.REUNIONES, ambito="Bicameral", **base), hoy=HOY)
    assert [f.valores[1] for f in bi.filas] == ["Bicameral"]
    salud = bm.buscar(c, bm.Filtros(bm.REUNIONES, comision_id=78, **base), hoy=HOY)
    assert len(salud.filas) == 2 and ("Comisión", "Salud") in salud.criterios
    mental = bm.buscar(c, bm.Filtros(bm.REUNIONES, palabras="salud mental", **base), hoy=HOY)
    assert len(mental.filas) == 1
    sin = bm.buscar(c, bm.Filtros(bm.REUNIONES, incluir_asesores=False, **base), hoy=HOY)
    assert len(sin.filas) == 4 and "no incluidas" in sin.texto
    solo_asesores = bm.buscar(c, bm.Filtros(bm.REUNIONES, tipo="Asesores", incluir_asesores=False, **base), hoy=HOY)
    assert len(solo_asesores.filas) == 1                      # pedir asesores explícitamente los trae igual


def test_archivos_de_cada_busqueda(tmp_path):
    from openpyxl import load_workbook

    c = ClienteListados()
    res = bm.buscar(c, bm.Filtros(bm.SESIONES, date(2025, 1, 1), date(2025, 12, 31)), hoy=HOY)
    archivos = bm.escribir(res, tmp_path)
    assert set(archivos) == {"xlsx", "csv", "html"}
    with open(archivos["csv"], encoding="utf-8-sig", newline="") as f:
        filas = list(csv.reader(f, delimiter=";"))
    assert filas[0][-2:] == ["Versión taquigráfica", "Diario de sesiones"] and len(filas) == 15
    libro = load_workbook(archivos["xlsx"])
    assert libro.sheetnames == ["Resultados", "Conteos"]
    assert libro["Resultados"].cell(row=5, column=1).value.year == 2025
    html = archivos["html"].read_text(encoding="utf-8")
    assert "14 sesiones" in html and "Por tipo" in html
