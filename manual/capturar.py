"""Capturas de pantalla del programa para el manual de usuario.

Abre la ventana con una carpeta de configuración vacía y con las páginas de prueba de ``tests/fixtures``
(no hace falta conexión), recorre las pestañas y guarda una imagen de cada una en ``manual/capturas``.
Solo funciona en Windows (usa ImageGrab sobre el escritorio).

    python manual/capturar.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = Path(__file__).resolve().parent / "capturas"
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="manual_")      # no toca la configuración real

from PIL import Image, ImageGrab  # noqa: E402

from conftest import ClienteFalso  # noqa: E402
from informe_expedientes import gui  # noqa: E402
from informe_expedientes.servicio import Opciones, generar  # noqa: E402

HOY = date(2026, 10, 30)
ORIGINALES: dict = {}


def _por_pantalla(_widget, x, y, ancho, alto):
    return ImageGrab.grab(bbox=(x, y, x + ancho, y + alto), all_screens=True)


def _por_ventana(widget, x, y, ancho, alto):
    """PrintWindow de Win32: dibuja la ventana en memoria, sin depender de que esté a la vista (sirve en los
    runners de GitHub, donde el escritorio puede no estar disponible para ImageGrab)."""
    import ctypes
    from ctypes import wintypes
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    ventana = widget.winfo_toplevel()
    hwnd = ventana.winfo_id()
    ancho_v, alto_v = ventana.winfo_width(), ventana.winfo_height()
    hdc = user32.GetDC(hwnd)
    memoria = gdi32.CreateCompatibleDC(hdc)
    mapa = gdi32.CreateCompatibleBitmap(hdc, ancho_v, alto_v)
    gdi32.SelectObject(memoria, mapa)
    try:
        if not user32.PrintWindow(hwnd, memoria, 2):           # PW_RENDERFULLCONTENT
            raise OSError("PrintWindow no pudo dibujar la ventana")

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                        ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                        ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
        cabecera = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), ancho_v, -alto_v, 1, 32, 0, 0, 0, 0, 0, 0)
        datos = ctypes.create_string_buffer(ancho_v * alto_v * 4)
        gdi32.GetDIBits(memoria, mapa, 0, alto_v, datos, ctypes.byref(cabecera), 0)
    finally:
        gdi32.DeleteObject(mapa)
        gdi32.DeleteDC(memoria)
        user32.ReleaseDC(hwnd, hdc)
    imagen = Image.frombuffer("RGB", (ancho_v, alto_v), datos, "raw", "BGRX", 0, 1)
    dx, dy = x - ventana.winfo_rootx(), y - ventana.winfo_rooty()
    return imagen.crop((dx, dy, dx + ancho, dy + alto))


def _vacia(imagen) -> bool:
    """Negra o de un solo color: el escritorio no estaba disponible."""
    return imagen.convert("L").getextrema()[0] == imagen.convert("L").getextrema()[1]


def capturar(app, nombre: str, widget=None) -> None:
    """Guarda la ventana entera o, con ``widget``, solo ese recuadro. Si ningún método da una imagen
    válida, deja la captura anterior del repositorio y avisa."""
    app.update()
    app.after(350)
    app.update()
    w = widget or app
    caja = (w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())
    print("capturando", nombre, caja, flush=True)
    errores = []
    for metodo in (_por_pantalla, _por_ventana):
        try:
            imagen = metodo(w, *caja)
        except Exception as error:                              # noqa: BLE001 - se prueba el siguiente método
            errores.append(f"{metodo.__name__}: {error!r}")
            continue
        if _vacia(imagen):
            errores.append(f"{metodo.__name__}: imagen vacía")
            continue
        imagen.save(SALIDA / f"{nombre}.png")
        print("captura", nombre, f"({metodo.__name__})", flush=True)
        return
    raise RuntimeError(f"No se pudo capturar «{nombre}»: " + "; ".join(errores))


def capturar_luces(app) -> None:
    """La barra de menú con las luces de conexión en sus tres estados, una debajo de otra:
    verde (en línea), rojo (el sitio no responde) y amarillo (sin internet)."""
    estados = (("En línea", {"HSN": True, "HCDN": True}),
               ("Diputados no responde", {"HSN": True, "HCDN": False}),
               ("Sin internet", {"HSN": "sin_red", "HCDN": "sin_red"}))
    tiras = []
    for nombre, estado in estados:
        app._estado_sitios.update(estado)
        for _ in range(8):                      # que las luces se pongan al día
            app.update()
            app.after(60)
        capturar(app, f"_luces_{len(tiras)}", app.barra_menu)
        tiras.append(Image.open(SALIDA / f"_luces_{len(tiras)}.png").convert("RGB"))
    # Solo la mitad derecha de cada tira, donde están las luces; las tres juntas con una línea fina entre ellas.
    recortes = [t.crop((t.width - 420, 0, t.width, t.height)) for t in tiras]
    hoja = Image.new("RGB", (420, sum(t.height for t in recortes) + 2 * (len(recortes) - 1)), (185, 200, 222))
    y = 0
    for t in recortes:
        hoja.paste(t, (0, y))
        y += t.height + 2
    hoja.save(SALIDA / "10_luces.png")
    for i in range(len(tiras)):
        (SALIDA / f"_luces_{i}.png").unlink(missing_ok=True)
    app._estado_sitios.update({"HSN": True, "HCDN": True})


def capturar_pausa(app) -> None:
    """La ventana que aparece cuando el sitio no responde y los reintentos no alcanzaron."""
    def tomar() -> None:
        ventana = next(w for w in app.winfo_children() if isinstance(w, gui.tk.Toplevel))
        ventana.attributes("-topmost", True)
        capturar(app, "11_pausa", ventana)
        ventana.destroy()
    app.after(700, tomar)
    app._preguntar_pausa("el informe de S-351/25", "sin respuesta del sitio")


def _ventana_nueva(app):
    return next(w for w in reversed(app.winfo_children()) if isinstance(w, gui.tk.Toplevel))


def capturar_formatos(app) -> None:
    """Herramientas → Formatos de los informes."""
    app._elegir_formatos()
    ventana = _ventana_nueva(app)
    ventana.attributes("-topmost", True)
    ventana.grab_release()
    capturar(app, "12_formatos", ventana)
    ventana.destroy()


def capturar_alineamientos(app) -> None:
    """«Oficialismo y oposición…»: con el listado oficial de senadores de las páginas de prueba y una clasificación
    de ejemplo (la real la define cada usuario)."""
    from informe_expedientes import alineamientos as alin, senadores
    from conftest import leer
    padron = senadores.Padron(senadores.parsear_listado(leer("senadores_listado.json")))
    alineamientos = alin.Alineamientos()
    alineamientos.fijar_bloque("UCR - Unión Cívica Radical", "Simpatizante")
    alineamientos.fijar_bloque("Justicialista", "Oposición")
    ventana = gui.DialogoAlineamientos(app, padron, alineamientos, lambda _a: None)
    ventana.attributes("-topmost", True)
    ventana.grab_release()
    capturar(app, "13_alineamientos", ventana)
    ventana.destroy()


def informe_de_votaciones() -> None:
    """La página del informe de votaciones de la sesión del 29/10/2026 (la que se abre en el navegador)."""
    from informe_expedientes import alineamientos as alin, informe_votos, votos_sesion
    alineamientos = alin.Alineamientos()
    alineamientos.fijar_bloque("UCR - Unión Cívica Radical", "Simpatizante")
    alineamientos.fijar_bloque("Justicialista", "Oposición")
    res = votos_sesion.leer(ClienteFalso(), date(2026, 10, 29), votos_sesion.OpcionesVotos(alineamientos=alineamientos),
                            hoy=date(2026, 10, 31))
    (SALIDA / "informe_votos_ejemplo.html").write_text(informe_votos.generar_html(res), encoding="utf-8")


def capturar_aviso() -> None:
    """El aviso en pantalla del resumen diario, con novedades de ejemplo."""
    import tkinter
    from informe_expedientes import asuntos_entrados, correo, seguimiento
    seguido = seguimiento.Seguido
    revisiones = [
        seguimiento.Revision(seguido("PE-99/26", alias="Presupuesto 2027"), [seguimiento.Novedad(
            "situacion", "Cambió la situación: con dictamen de comisión"), seguimiento.Novedad(
            "dictamen", "Orden del Día N° 413/26")]),
        seguimiento.Revision(seguido("S-351/25"), [seguimiento.Novedad("convocatoria", "Reunión convocada: Salud, 04/11")]),
        seguimiento.Revision(seguido("CD-14/24"), [seguimiento.Novedad("caducidad", "Caduca en menos de 60 días")]),
    ]
    resumen = correo.Resumen(seguimiento=seguimiento.ResultadoSeguimiento(revisiones),
                             asuntos=[asuntos_entrados.Asunto.__new__(asuntos_entrados.Asunto) for _ in range(7)],
                             generado=__import__("datetime").datetime(2026, 10, 30, 7, 30))
    original = tkinter.Tk.mainloop

    def tomar(ventana, *_a, **_k):
        ventana.update()
        capturar(ventana, "14_aviso", ventana)
        ventana.destroy()

    tkinter.Tk.mainloop = tomar
    try:
        correo.mostrar_aviso(resumen)
    finally:
        tkinter.Tk.mainloop = original


def _unir(nombres: list[str], salida: str, vertical: bool = True) -> None:
    """Junta varias capturas chicas en una sola figura y borra las parciales."""
    ims = [Image.open(SALIDA / f"{n}.png").convert("RGB") for n in nombres]
    if vertical:
        hoja = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + 8 * (len(ims) - 1)), (185, 200, 222))
        y = 0
        for i in ims:
            hoja.paste(i, (0, y))
            y += i.height + 8
    else:
        hoja = Image.new("RGB", (sum(i.width for i in ims) + 8 * (len(ims) - 1), max(i.height for i in ims)), (185, 200, 222))
        x = 0
        for i in ims:
            hoja.paste(i, (x, 0))
            x += i.width + 8
    hoja.save(SALIDA / f"{salida}.png")
    for n in nombres:
        (SALIDA / f"{n}.png").unlink(missing_ok=True)


def _recortar(nombre: str, alto: int) -> None:
    """Deja solo la parte de arriba de una captura (el resto es espacio en blanco)."""
    imagen = Image.open(SALIDA / f"{nombre}.png")
    imagen.crop((0, 0, imagen.width, min(alto, imagen.height))).save(SALIDA / f"{nombre}.png")


def _ventana_nativa(app, nombre: str, abrir) -> None:
    """Captura un cuadro de mensaje de Windows (los de aceptar / cancelar): mientras está abierto, lo busca como
    ventana en primer plano, la fotografía y la cierra."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32

    def tomar() -> None:
        hwnd = user32.GetForegroundWindow()
        caja = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(caja))
        imagen = _por_pantalla(None, caja.left, caja.top, caja.right - caja.left, caja.bottom - caja.top)
        imagen.save(SALIDA / f"{nombre}.png")
        print("captura", nombre, "(ventana de Windows)", flush=True)
        user32.PostMessageW(hwnd, 0x0111, 7, 0)                 # WM_COMMAND, «No» (si tiene ese botón)
        user32.PostMessageW(hwnd, 0x0010, 0, 0)                 # WM_CLOSE (los de solo «Aceptar»)

    app.after(900, tomar)
    abrir()


def _con_ventana_de_tk(app, nombre: str, abrir) -> None:
    """Un cuadro de Tk (pide un texto): se fotografía cuando ya está abierto y se cierra."""
    def tomar() -> None:
        ventana = _ventana_nueva(app)
        ventana.attributes("-topmost", True)
        capturar(app, nombre, ventana)
        ventana.destroy()
    app.after(700, tomar)
    abrir()


def _boton_de_menu(app, texto: str):
    pendientes = [app]
    while pendientes:
        w = pendientes.pop()
        try:
            if w.winfo_class() == "TMenubutton" and str(w.cget("text")) == texto and w.winfo_ismapped():
                return w
        except gui.tk.TclError:
            pass
        pendientes.extend(w.winfo_children())
    raise LookupError(texto)


def _capturar_menu(app, nombre: str, boton, menu, ancho: int, alto: int) -> None:
    """El menú desplegado de un botón, con el botón."""
    x, y = boton.winfo_rootx(), boton.winfo_rooty()

    def tomar() -> None:
        imagen = _por_pantalla(None, x - 6, y - 6, ancho, alto)
        imagen.save(SALIDA / f"{nombre}.png")
        print("captura", nombre, "(menú)", flush=True)
        menu.unpost()
        import ctypes
        for evento in (0, 2):                                    # Esc: sale del menú aunque unpost no alcance
            ctypes.windll.user32.keybd_event(0x1B, 0, evento, 0)
    app.after(700, tomar)
    menu.tk_popup(x, y + boton.winfo_height())
    menu.grab_release()


def capturar_seguimiento(app, hoy) -> None:
    """La pestaña Seguimiento con tres expedientes de ejemplo; sus menús; las vistas de vencimientos y agenda; los
    cuadros de grupo y de eje."""
    from informe_expedientes import seguimiento
    lista = app.lista_seguimiento
    for numero, alias in (("S-351/25", "Ley de Salud Mental"), ("CD-14/24", ""), ("PE-99/26", "Presupuesto 2027")):
        lista.agregar(numero, alias=alias, grupo="Salud" if numero == "S-351/25" else "Presupuesto")
    seguimiento.revisar(lista, ClienteFalso(), seguimiento.OpcionesSeguimiento(
        formatos=(), carpeta_salida=Path(tempfile.mkdtemp(prefix="seg_"))), hoy=hoy)
    app.var_seg_grupo.set("Todos")
    app._llenar_seguimiento()
    app.modos.select(2)
    capturar(app, "05_seguimiento", app.modos)
    mb = _boton_de_menu(app, "Acciones")
    app.arbol_seguimiento.selection_set(app.arbol_seguimiento.get_children()[0])
    app.update()
    _capturar_menu(app, "_acciones", mb, app.menu_acciones, 256, 262)
    app.update()
    mi = _boton_de_menu(app, "Informes")
    informes = mi.nametowidget(str(mi.cget("menu")))
    _capturar_menu(app, "_informes", mi, informes, 196, 164)
    app.update()
    mg = _boton_de_menu(app, "Grupos")
    grupos = mg.nametowidget(str(mg.cget("menu")))
    _capturar_menu(app, "_grupos", mg, grupos, 190, 128)
    _unir(["_acciones", "_informes", "_grupos"], "16_menus_seguimiento", vertical=False)
    # Las dos vistas que se abren en el navegador.
    (SALIDA / "vencimientos_ejemplo.html").write_text(seguimiento.html_vencimientos(lista, hoy=hoy), encoding="utf-8")
    (SALIDA / "agenda_ejemplo.html").write_text(seguimiento.html_agenda(lista, hoy=hoy), encoding="utf-8")
    # Cuadros que piden un texto.
    _con_ventana_de_tk(app, "_grupo", app._nuevo_grupo)
    app.var_palabras.set("universidad, financiamiento")
    app.modos.select(1)
    _con_ventana_de_tk(app, "_eje", app._guardar_eje)
    _unir(["_grupo", "_eje"], "17_cuadros_de_texto")
    app.modos.select(0)


def capturar_busqueda_masa(app) -> None:
    """La pestaña «Búsqueda en masa» con una búsqueda de reuniones de comisión (datos de prueba) ya hecha."""
    import pytest
    import test_reuniones_utiles as datos
    from informe_expedientes import busqueda_masa
    app.modos.select(1)
    app.var_masa.set(busqueda_masa.REUNIONES)
    app.var_mb_desde.set("01/01/2026")
    app.var_mb_hasta.set("30/10/2026")
    app.combo_masa.event_generate("<<ComboboxSelected>>")
    mp = pytest.MonkeyPatch()
    mp.setattr(datos.reuniones_anio, "nombres_de_comisiones", lambda: datos.COMISIONES)
    mp.setattr(datos.reuniones_anio, "actualizar_mapa_comisiones", lambda html: 0)
    mp.setattr(datos.reuniones_anio, "listar_reuniones", lambda c, cid, d, av=None: [
        datos.EntradaListado(e.nota_id, e.url, e.titulo, e.fecha, e.seccion) for e in datos.LISTADOS[cid]])
    mp.setattr(datos.comisiones, "nota_reunion", lambda c, u, f, h=None: datos.NOTAS[u.split("/")[-2]])
    try:
        res = busqueda_masa.buscar(ClienteFalso(), busqueda_masa.Filtros(
            busqueda_masa.REUNIONES, date(2026, 1, 1), date(2026, 10, 30)), hoy=HOY)
    finally:
        mp.undo()
    busqueda_masa.escribir(res, Path(tempfile.mkdtemp(prefix="masa_")))
    app.resultados = [res]
    app._mostrar(res)
    app.pestanias.select(app.txt_resumen.master)
    capturar(app, "23_busqueda_en_masa_resultado")
    app.pestanias.select(app.arbol_expedientes.master)
    capturar(app, "24_busqueda_en_masa_lista", app.pestanias)
    _recortar("24_busqueda_en_masa_lista", 230)
    app.modos.select(0)


def capturar_registro_y_lista(app) -> None:
    """La pestaña Registro con lo que anota el programa y la lista con casillas de un informe por tema."""
    from informe_expedientes.busqueda import Consulta
    from informe_expedientes.tematico import OpcionesTematicas, generar_tematico
    res = generar_tematico(Consulta(palabras=["universidad"], anio_desde=2023, anio_hasta=2026, tipos={"PL", "PR", "PC"}),
                           OpcionesTematicas(carpeta_salida=Path(tempfile.mkdtemp(prefix="tema_"))), ClienteFalso(),
                           hoy=HOY)
    app._mostrar_tematico(res)
    app.pestanias.select(app.arbol_expedientes.master)
    capturar(app, "18_lista_de_resultados", app.pestanias)
    _recortar("18_lista_de_resultados", 250)
    app._registro("— Informe de S-351/25")
    app._registro("Se leyó la ficha del Senado.")
    app._registro("Diputados: sin respuesta del sitio (reintento 1 de 3, espera de 3 segundos).")
    app._registro("Informe de S-351/25 guardado.")
    app.pestanias.select(app.txt_registro.master)
    capturar(app, "19_registro", app.pestanias)
    _recortar("19_registro", 170)


def capturar_avisos_de_windows(app) -> None:
    """Los cuadros de mensaje que usa el programa: Acerca del programa y Versión nueva."""
    from informe_expedientes import actualizaciones
    anulados = {n: getattr(gui.messagebox, n) for n in ORIGINALES}
    for n, f in ORIGINALES.items():                       # los cuadros reales, que capturar.py había anulado
        setattr(gui.messagebox, n, f)
    try:
        _ventana_nativa(app, "_acerca", app._acerca)
        _ventana_nativa(app, "_version", lambda: app._ofrecer_version(actualizaciones.Version(
            "1.8.0", "https://github.com/", None, "* Informe de votaciones más claro\n* Arreglo en el aviso diario"), True))
        _unir(["_acerca", "_version"], "20_avisos", vertical=False)
    finally:
        for n, f in anulados.items():
            setattr(gui.messagebox, n, f)


def principal() -> None:
    if sys.platform.startswith("win"):
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    SALIDA.mkdir(exist_ok=True)
    # Las capturas se toman siempre a escala 100 % (96 ppp), aunque la PC tenga Windows al 125 % o 150 %: si no,
    # las letras salen más grandes, no entran en la ventana de 1280 × 800 y las columnas quedan cortadas.
    iniciar = gui.tk.Tk.__init__

    def a_escala_100(ventana, *args, **kwargs):
        iniciar(ventana, *args, **kwargs)
        ventana.tk.call("tk", "scaling", 96 / 72)

    gui.tk.Tk.__init__ = a_escala_100
    # Sin nadie que conteste, un aviso o la consulta de versión nueva dejarían la captura esperando para siempre.
    gui.Aplicacion._buscar_version = lambda *_a, **_k: None
    gui.Aplicacion._lanzar_comprobacion = lambda *_a, **_k: None      # las luces no consultan los sitios de verdad
    for nombre in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel"):
        ORIGINALES[nombre] = getattr(gui.messagebox, nombre)
        setattr(gui.messagebox, nombre, lambda titulo="", texto="", *_a, _n=nombre, **_k:
                print(f"aviso omitido ({_n}): {titulo}", flush=True) or False)
    app = gui.Aplicacion()
    app.geometry("1280x800+0+0")
    app.attributes("-topmost", True)
    app.lift()
    app._estado_sitios.update({"HSN": True, "HCDN": True})
    capturar(app, "01_inicio")

    # Un informe real armado con las páginas de prueba.
    carpeta = Path(tempfile.mkdtemp(prefix="informes_"))
    app.txt_expedientes.delete("1.0", "end")
    app.txt_expedientes.insert("1.0", "S-351/25")
    r = generar("S-351/25", Opciones(carpeta_salida=carpeta, formatos=("html",), buscar_reuniones=False,
                                      buscar_agenda=False), ClienteFalso(), hoy=HOY)
    app.resultados = [r]
    app._mostrar(r)
    capturar(app, "02_resultado")
    app.pestanias.select(app.arbol_tramite.master)
    capturar(app, "03_tramite")
    app.pestanias.select(0)

    for i, nombre in enumerate(["busqueda_en_masa", "seguimiento", "sesion", "asuntos"], start=1):
        app.modos.select(i)
        capturar(app, f"{i + 3:02d}_{nombre}", app.modos)

    # La ventana del resumen diario por correo, con dos grupos de ejemplo.
    app.lista_seguimiento.crear_grupo("Presupuesto")
    app.lista_seguimiento.crear_grupo("Salud")
    from informe_expedientes import correo
    correo.cuenta_envio = lambda: ("resumen.parlamentario@ejemplo.gob.ar", "")     # como en una PC con la cuenta cargada
    app._config_correo()
    ventana = next(w for w in app.winfo_children() if isinstance(w, gui.tk.Toplevel))
    ventana.attributes("-topmost", True)
    capturar(app, "09_correo", ventana)
    ventana.destroy()

    capturar_busqueda_masa(app)
    capturar_luces(app)
    capturar_pausa(app)
    capturar_formatos(app)
    capturar_registro_y_lista(app)
    capturar_seguimiento(app, HOY)
    capturar_avisos_de_windows(app)
    capturar_alineamientos(app)
    informe_de_votaciones()
    capturar_aviso()

    html = r.archivos.get("html")
    if html:
        (SALIDA / "informe_ejemplo.html").write_bytes(Path(html).read_bytes())
    app.destroy()


if __name__ == "__main__":
    principal()
