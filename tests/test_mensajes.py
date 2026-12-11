"""Mensajes del Poder Ejecutivo: tipo, expedientes nombrados y lectura de escaneos con OCR."""

from pathlib import Path

import pytest

from informe_expedientes import contenido, mensajes, ocr, relacionados as R
from informe_expedientes.identificador import IdExpediente
from informe_expedientes.modelos import Ficha

OCR = (Path(__file__).parent / "fixtures" / "pe_366_26_ocr.txt").read_text(encoding="utf-8")


def test_convocatoria_leida_del_escaneo():
    m = mensajes.analizar(OCR)
    assert (m.tipo, m.numero, m.nombre) == (mensajes.CONVOCATORIA, "318/2026", "Convocatoria a sesiones extraordinarias")
    assert [i.corto for i, _ in m.citados] == ["CD-6/26", "S-83/26", "S-72/26", "S-58/26", "S-2044/26", "CD-1/26"]
    assert m.citados[1][1] == "asunto 4 de la convocatoria a sesiones extraordinarias"
    assert len(m.avisos) == 1 and "asunto 10" in m.avisos[0]            # el OCR perdió ese renglón


def test_asuntos_sin_expediente_del_senado_y_resto_del_renglon_perdido():
    m = mensajes.analizar(OCR)
    a = m.convocatoria.asuntos
    assert a[8].resto_huerfano == "EJECUTIVONACIONAL." and a[8].texto.endswith("PODER EJECUTIVO NACIONAL.")
    assert "10-PE-2026" in a[0].estado and "a ser enviado" in a[9].estado
    assert "«EJECUTIVONACIONAL.»" in m.avisos[0] and "asunto 10" in m.avisos[0]

    class _R:
        mensaje = m
    lineas = contenido.lineas_mensaje(_R)
    assert any(x.startswith("1. ") and "tramita en Diputados (10-PE-2026)" in x for x in lineas)
    assert any(x.startswith("10. (no se pudo leer") for x in lineas)


def test_envio_y_retiro_de_proyectos():
    envio = mensajes.analizar("Tengo el agrado de dirigirme a Ud. para remitir el proyecto de ley sobre "
                              "registro de armas (S-1234/26) del Mensaje N° 120/2026.")
    assert (envio.tipo, envio.numero) == (mensajes.ENVIO, "120/2026")
    assert [i.corto for i, _ in envio.citados] == ["S-1234/26"]
    retiro = mensajes.analizar("Se retira el proyecto de ley remitido por Mensaje N° 77/2025 (PE-90/25) "
                               "y registrado como expediente S-512/25.")
    assert retiro.tipo == mensajes.RETIRO
    assert {i.corto for i, _ in retiro.citados} == {"PE-90/25", "S-512/25"}
    assert mensajes.analizar("Acuse de recibo de la nota.").tipo == mensajes.OTRO


def test_el_mensaje_suma_relacionados_y_se_informa():
    f = Ficha(id=IdExpediente(366, 2026, "PE", "CE"), url="https://ejemplo")
    m = mensajes.analizar(OCR)
    lista = R.detectar(f, mensaje=m)
    assert len(lista) == 6
    assert {r.ident.corto for r in lista} == {i.corto for i, _ in m.citados}
    assert "mensaje del Poder Ejecutivo" in lista[0].texto_relacion()

    class _R:
        mensaje = m
    lineas = contenido.lineas_mensaje(_R)
    assert lineas[0] == "Convocatoria a sesiones extraordinarias — Mensaje N° 318/2026."
    assert "Sesiones extraordinarias desde el 1° de diciembre de 2026 hasta el 31 de diciembre de 2026." in lineas
    assert any(x.startswith("9. ") and "a ser enviado por el Poder Ejecutivo" in x for x in lineas)


def test_ocr_unicamente_si_el_pdf_no_tiene_texto(monkeypatch):
    llamadas = []
    monkeypatch.setattr(ocr, "texto_de_imagen", lambda datos: llamadas.append(datos) or "texto reconocido")
    class Pagina:
        def __init__(self, texto, imagenes): self._t, self.images = texto, imagenes
        def extract_text(self): return self._t
    class Imagen: data = b"x"
    class Lector:
        def __init__(self, *_): self.pages = [Pagina("", [Imagen()]), Pagina("t" * 200, [Imagen()])]
    import pypdf
    monkeypatch.setattr(pypdf, "PdfReader", Lector)
    txt = ocr.texto_de_pdf(b"%PDF")
    assert txt.split("\n\f")[0] == "texto reconocido" and txt.split("\n\f")[1] == "t" * 200
    assert len(llamadas) == 1                                          # la página con texto no se reconoce


def test_sin_biblioteca_de_ocr_se_devuelve_lo_que_haya(monkeypatch):
    def falta(_):
        raise ocr.OCRNoDisponible("no está")
    monkeypatch.setattr(ocr, "texto_de_imagen", falta)
    class Pagina:
        images = [type("I", (), {"data": b"x"})()]
        def extract_text(self): return ""
    class Lector:
        def __init__(self, *_): self.pages = [Pagina()]
    import pypdf
    monkeypatch.setattr(pypdf, "PdfReader", Lector)
    assert ocr.texto_de_pdf(b"%PDF") == ""


def test_renglones_del_ocr_se_ordenan_de_arriba_abajo_y_de_izquierda_a_derecha():
    def caja(x, y, ancho=40, alto=10):
        return [[x, y], [x + ancho, y], [x + ancho, y + alto], [x, y + alto]]
    res = [(caja(200, 102), "dos", .9), (caja(10, 100), "uno", .9), (caja(10, 200), "tres", .9)]
    assert ocr._renglones(res) == "uno dos\ntres"


def test_leer_mensajes_es_opcional_y_viene_apagado():
    from informe_expedientes.servicio import Opciones
    assert Opciones().leer_mensaje is False                  # el OCR es lento: solo si se pide


def test_si_no_se_puede_leer_el_pdf_el_informe_lo_avisa(monkeypatch):
    class Respuesta:
        contenido = b"%PDF"

    class Cliente:
        def get(self, *a, **k):
            return Respuesta()

    avisos = []
    monkeypatch.setattr(ocr, "texto_de_pdf", lambda contenido, **kw: (_ for _ in ()).throw(RuntimeError("sin modelo")))
    import pypdf
    monkeypatch.setattr(pypdf, "PdfReader", lambda *_: type("L", (), {"pages": []})())
    assert mensajes.leer_pdf(Cliente(), "https://x", lambda ev, msg="", **d: avisos.append((ev, msg))) is None
    assert avisos[-1][0] == "advertencia" and "RuntimeError: sin modelo" in avisos[-1][1]
    monkeypatch.setattr(ocr, "texto_de_pdf", lambda contenido, **kw: "")
    mensajes.leer_pdf(Cliente(), "https://x", lambda ev, msg="", **d: avisos.append((ev, msg)))
    assert avisos[-1][0] == "advertencia" and "reconocimiento de texto" in avisos[-1][1]



def test_el_repaso_de_huecos_solo_se_hace_si_falta_un_asunto_y_el_resultado_queda_en_cache(monkeypatch, tmp_path):
    llamadas = []
    primero = "ANEXO\nTEMAS PARA LAS SESIONES EXTRAORDINARIAS\n1. Proyecto de Ley A (Exp. 0083-S-2026).\n3. Proyecto de Ley C (Exp. 0072-S-2026)."
    completo = primero.replace("3. Proyecto", "2. Proyecto de Ley B (Exp. 0058-S-2026).\n3. Proyecto")

    def texto_de_pdf(contenido, **kw):
        llamadas.append(("leer", kw.get("repasar")))
        return primero

    def repasar_anexo(contenido, texto):
        llamadas.append(("repasar",))
        return completo
    monkeypatch.setattr(ocr, "texto_de_pdf", texto_de_pdf)
    monkeypatch.setattr(ocr, "repasar_anexo", repasar_anexo)
    monkeypatch.setattr(mensajes.config, "carpeta_app", lambda: tmp_path)
    import pypdf
    monkeypatch.setattr(pypdf, "PdfReader", lambda *_: type("L", (), {"pages": []})())

    class Respuesta:
        contenido = b"%PDF-escaneo"

    class Cliente:
        def get(self, *a, **k):
            return Respuesta()
    m = mensajes.leer_pdf(Cliente(), "https://x")
    assert llamadas == [("leer", False), ("repasar",)]                  # primero rápido, y repaso porque faltaba el 2
    assert [a.orden for a in m.convocatoria.asuntos] == [1, 2, 3]
    llamadas.clear()
    assert [a.orden for a in mensajes.leer_pdf(Cliente(), "https://x").convocatoria.asuntos] == [1, 2, 3]
    assert llamadas == []                                               # la segunda vez sale del caché, sin OCR


def test_un_renglon_perdido_por_el_detector_se_recupera_repasando_el_hueco(monkeypatch):
    """PE-366/26: el detector se salteó el «10.» y dejó un blanco de casi dos renglones entre el 9 y el resto."""
    from PIL import Image
    def caja(y, alto=50):
        return [[100, y], [900, y], [900, y + alto], [100, y + alto]]
    pagina = [(caja(100), "9. Proyecto de Ley de Fortalecimiento", .9), (caja(160), "NACIONAL.", .9),
              (caja(330), "11. Consideracion de Pliegos", .9), (caja(390), "PODER EJECUTIVO NACIONAL.", .9)]
    franja_pedida = []

    def motor(imagen):
        if imagen.shape[0] == 500:                                   # la página entera
            return pagina, None
        franja_pedida.append(imagen.shape[0])                       # la franja recortada: ve el renglón que faltaba
        return [([[100, 100], [900, 100], [900, 150], [100, 150]], "10. Proyecto de Ley de Competitividad", .9),
                ([[100, 5], [900, 5], [900, 40], [100, 40]], "ruido repetido", .5)], None
    monkeypatch.setattr(ocr, "_ocr", lambda: motor)
    texto = ocr.texto_de_imagen(_png(900, 500))
    renglones = texto.splitlines()
    assert [r[:3] for r in renglones] == ["9. ", "NAC", "10.", "11.", "POD"]     # en su lugar, sin el ruido repetido
    assert len(franja_pedida) == 1 and franja_pedida[0] < 500        # se repasó solo la franja, no la página
    assert "Competitividad" in texto


def _png(ancho, alto):
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (ancho, alto), "white").save(b, "PNG")
    return b.getvalue()
