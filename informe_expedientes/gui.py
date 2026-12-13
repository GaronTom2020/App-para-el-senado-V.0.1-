"""Interfaz gráfica del programa (Tkinter, incluida en Python)."""

from __future__ import annotations

import json
import math
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

import requests

from . import __version__, config
from .cliente import Cancelado, Cliente, ErrorRed
from .contenido import (
    comisiones_texto, datos_diputados, datos_diputados_hcdn, datos_generales, descripcion, sesiones_votadas,
    filas_relacionados, integrantes_od, lineas_mensaje, texto_od, texto_resumen, titulo_etapa_diputados,
)
from .ficha import ExpedienteNoEncontrado
from .orden_dia import OrdenDelDiaVacia, parsear_od
from .identificador import ErrorIdentificador, parsear, separar_lote
from .busqueda import OTROS, Consulta, separar_palabras
from .ejes import Eje, buscar_eje, cargar_ejes, guardar_ejes
from . import actualizaciones, alineamientos as alin_mod, asuntos_entrados, comunicaciones, plan_labor, seguimiento, senadores, votos_sesion
from . import calendario, estimacion
from . import busqueda_masa
from .seguimiento import (
    Lista, OpcionesSeguimiento, ResultadoSeguimiento, exportar_lista, markdown, revisar, situacion_breve, ultimo_movimiento,
)
from .sesion import OpcionesSesion, ResultadoSesion, etiqueta_referencias, generar_sesion
from .sesion import resumen as resumen_sesion
from .informe_votos import resumen as resumen_votos
from .votos_sesion import ResultadoVotos
from .seguimiento import resumen as resumen_seguimiento
from .servicio import Opciones, escribir_informes, generar
from .tematico import ETAPA, OpcionesTematicas, ResultadoTematico, generar_tematico, resumen, resumen_tipos
from .tematico import texto_resumen_tematico
from .tabla import ArbolFiltrable
from .util import fmt_fecha, nombre_comision, normalizar, parsear_fecha

P = {
    "cupula": "#1A64AB", "cupula_oscura": "#114E9A", "cupula_tenue": "#E6EEF9", "piedra": "#D8E4F7",
    "papel": "#FFFFFF", "tinta": "#292F3D", "suave": "#5A6478", "linea": "#B9C8DE", "lacre": "#8C2F2F",
    "ambar": "#8A5A10", "apagado": "#9BB3D4", "subtitulo": "#D6E4F5", "boton": "#114E9A", "boton_activo": "#0B3D7C",
}
ICONO = Path(__file__).resolve().parent / "recursos" / "icono.ico"
LOGO = Path(__file__).resolve().parent / "recursos" / "logo_hemiciclo.png"   # hemiciclo del logo del Senado (sin el texto)
TITULO = "Sistema de Información Parlamentaria"
# Cada pestaña guarda sus archivos en su propia subcarpeta de la carpeta de informes.
SUBCARPETAS = {"expedientes": "Expedientes", "tema": "Por tema", "seguimiento": "Seguimiento", "sesion": "Sesión",
               "asuntos": "Asuntos entrados", "votos": "Votaciones", "masa": "Búsqueda en masa"}
MASA = "Búsqueda en masa"      # nombre de la pestaña que antes se llamaba «Por tema»
PAD_FILA = 4            # separación entre renglones de los paneles
ANCHO_PANEL = 380       # ancho inicial de las explicaciones (después siguen el ancho del panel)
ENLACES = [
    ("Buscador de proyectos del Senado", config.URL_BUSCADOR),
    ("Buscador de proyectos de Diputados", "https://www.hcdn.gob.ar/proyectos/"),
    None,
    ("Constitución Nacional (Infoleg)",
     "https://servicios.infoleg.gob.ar/infolegInternet/anexos/0-4999/804/norma.htm"),
    ("Reglamento del Senado (PDF)", "https://www.senado.gob.ar/bundles/senadoportal/pdf/Reglamento_HSN.pdf"),
    ("Reglamento de Diputados", "https://www.hcdn.gob.ar/institucional/reglamento.html"),
    None,
    ("Versiones taquigráficas de las sesiones", "https://www.senado.gob.ar/parlamentario/sesiones/busquedaTac"),
    ("Votaciones nominales del Senado", "https://www.senado.gob.ar/votaciones/actas"),
    ("Planes de labor (Plenario de Labor)", "https://www.senado.gob.ar/parlamentario/parlamentaria/actas"),
]
TIPO_AUTOMATICO = "Detectar automáticamente"
OPCIONES_TIPO = [TIPO_AUTOMATICO] + [f"{codigo} — {nombre}" for codigo, nombre in config.TIPOS.items()]
COLOR_NIVEL = {"con_dictamen": "ambar", "vetado": "lacre", "caducado": "lacre", "rechazado": "lacre",
               "archivado": "lacre"}
MARCA_PASO = {"hecho": "✓", "actual": "●", "detenido": "×", "pendiente": "○"}
SIN_EJE = "(ninguno: escribir palabras)"
TODOS_ORIGENES = "Todos"
CUALQUIER_COMISION = "Cualquiera"
CUALQUIER_AUTOR = "Cualquier senador"
CUALQUIER_BLOQUE = "Cualquier bloque"
CARGANDO = "Cargando la lista del sitio…"
TODOS_LOS_SEGUIDOS = "Todos los expedientes"
MARCA_SI, MARCA_NO = "☑", "☐"
MARCA_GRUPO = "◆"            # delante del nombre: el expediente está en algún grupo
OPCIONES_ORIGEN = [TODOS_ORIGENES] + [f"{c} — {n}" for c, n in config.ORIGENES.items()]
TIPOS_TEMA = [("PL", "Ley"), ("PR", "Resolución"), ("PC", "Comunicación"), ("PD", "Declaración"), (OTROS, "Otros")]


# ============================================================== configuración

def _archivo_config() -> Path:
    return config.carpeta_app() / "config.json"


def cargar_config() -> dict:
    try:
        return json.loads(_archivo_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_config(datos: dict) -> None:
    try:
        _archivo_config().parent.mkdir(parents=True, exist_ok=True)
        _archivo_config().write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def abrir_en_sistema(ruta: Path | str) -> None:
    ruta = str(ruta)
    if sys.platform.startswith("win"):
        os.startfile(ruta)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", ruta])
    else:
        subprocess.Popen(["xdg-open", ruta])


def barra_automatica(contenedor, widget) -> ttk.Scrollbar:
    """Barra vertical que aparece solo cuando el contenido no entra (el widget va con pack)."""
    barra = ttk.Scrollbar(contenedor, orient="vertical", command=widget.yview)
    visible = False
    cambios: list[float] = []

    def fijar(primero, ultimo):
        nonlocal visible
        sobra = float(primero) <= 0.0 and float(ultimo) >= 1.0
        if sobra and visible:
            # Si el contenido queda justo en el límite, ocultar la barra lo reacomoda y la vuelve a pedir:
            # después de varios vaivenes seguidos, la barra se queda.
            ahora = time.monotonic()
            cambios[:] = [x for x in cambios if ahora - x < 1.0] + [ahora]
            if len(cambios) > 3:
                barra.set(primero, ultimo)
                return
            barra.pack_forget()
            visible = False
        elif not sobra and not visible:
            barra.pack(side="right", fill="y", before=widget)
            visible = True
        barra.set(primero, ultimo)

    widget.configure(yscrollcommand=fijar)
    return barra


def barra_horizontal_automatica(contenedor, widget) -> ttk.Scrollbar:
    """Barra horizontal que aparece solo cuando las columnas no entran (el widget va con pack)."""
    barra = ttk.Scrollbar(contenedor, orient="horizontal", command=widget.xview)
    visible = False
    cambios: list[float] = []

    def fijar(primero, ultimo):
        nonlocal visible
        sobra = float(primero) <= 0.0 and float(ultimo) >= 1.0
        if sobra and visible:
            # Si el contenido queda justo en el límite, ocultar la barra lo reacomoda y la vuelve a pedir:
            # después de varios vaivenes seguidos, la barra se queda.
            ahora = time.monotonic()
            cambios[:] = [x for x in cambios if ahora - x < 1.0] + [ahora]
            if len(cambios) > 3:
                barra.set(primero, ultimo)
                return
            barra.pack_forget()
            visible = False
        elif not sobra and not visible:
            barra.pack(side="bottom", fill="x", before=widget)
            visible = True
        barra.set(primero, ultimo)

    widget.configure(xscrollcommand=fijar)
    return barra


class Ayuda:
    """Texto de ayuda que aparece al dejar el mouse sobre un campo (en lugar de una explicación siempre visible)."""

    def __init__(self, widget, texto: str):
        self.widget, self.texto, self.ventana, self._espera = widget, texto, None, None
        widget.bind("<Enter>", self._programar, add="+")
        widget.bind("<Leave>", self._ocultar, add="+")
        widget.bind("<ButtonPress>", self._ocultar, add="+")

    def _programar(self, _e=None):
        self._espera = self.widget.after(500, self._mostrar)

    def _mostrar(self):
        if self.ventana:
            return
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.ventana = v = tk.Toplevel(self.widget)
        v.wm_overrideredirect(True)
        v.wm_geometry(f"+{x}+{y}")
        tk.Label(v, text=self.texto, justify="left", wraplength=340, bg="#FFFDF2", fg=P["tinta"],
                 relief="solid", borderwidth=1, padx=8, pady=5).pack()

    def _ocultar(self, _e=None):
        if self._espera:
            self.widget.after_cancel(self._espera)
            self._espera = None
        if self.ventana:
            self.ventana.destroy()
            self.ventana = None


def mensaje_de_error(error: Exception) -> str:
    if isinstance(error, (ErrorIdentificador, ExpedienteNoEncontrado, OrdenDelDiaVacia)):
        return str(error)
    if isinstance(error, ErrorRed):
        return ("No se pudo conectar con el sitio del Senado. Revisá la conexión a internet "
                f"o probá de nuevo en unos minutos.\nDetalle: {error}")
    if isinstance(error, PermissionError):
        return f"No se pudo guardar el archivo: {error}. Cerralo si está abierto en Word y probá de nuevo."
    return f"Error inesperado: {type(error).__name__}: {error}"


# ============================================================ indicadores LED

def sitio_disponible(codigo: int) -> bool:
    """¿Un sitio que respondió con este código HTTP se puede leer? Sí si respondió bien (o con «no encontrado»,
    que es una página del propio sitio); no si dio un error del servidor (5xx) o nos bloqueó (401, 403, 429)."""
    return codigo < 400 or codigo in (404, 410)


def _mezclar(a: str, b: str, t: float) -> str:
    """Color entre a (t=0) y b (t=1); Tk no tiene transparencia, así que el brillo se arma mezclando colores."""
    ra = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    rb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


# (borde oscuro, cuerpo, centro brillante) de la lente según el estado
LED_COLORES = {
    True: ("#0B5A22", "#1FC553", "#C9FFD9"),      # en línea: verde
    False: ("#6A0D0D", "#E02525", "#FFC9C9"),     # sin conexión: rojo
    "sin_red": ("#7A5A00", "#E6B800", "#FFF3B0"),  # sin internet en esta computadora: amarillo
    None: ("#3A3F47", "#6A717C", "#B8BEC8"),      # sin saber todavía: gris apagado
}


class Led:
    """Luz de estado en miniatura, dibujada pixel a pixel en una imagen (va como ícono de una entrada del menú).
    Aro metálico oscuro y fino, lente con degradado radial y un resplandor suave cuando está encendida.
    En línea: verde fijo. El sitio no responde: rojo con pulso lento. Sin internet en la computadora: amarillo
    fijo (no es culpa del sitio). Sin saber todavía: gris apagado."""

    TAM = 16                    # lado de la imagen; el resplandor llega casi hasta el borde
    RADIO = 4.0                 # radio de la lente
    FASES = 16                  # cuadros del pulso

    def __init__(self, fondo: str):
        self.fondo = fondo
        self.etiqueta: tk.Label | None = None            # la etiqueta que muestra la luz (la pone quien la arma)
        self.estado: bool | None = None
        self.fase = 0
        self._cache: dict = {}
        self.dibujar()

    def cambiar_fondo(self, fondo: str) -> None:
        self.fondo = fondo
        self._cache.clear()
        self.dibujar()

    def poner(self, estado: bool | None) -> bool:
        """Cambia el estado; devuelve True si hubo que redibujar."""
        if estado == self.estado:
            return False
        self.estado, self.fase = estado, 0
        self.dibujar()
        return True

    def pulsar(self) -> bool:
        """Un paso del pulso (solo sin conexión); devuelve True si redibujó."""
        if self.estado is not False:
            return False
        self.fase = (self.fase + 1) % self.FASES
        self.dibujar()
        return True

    def _intensidad(self) -> float:
        return 1.0 if self.estado is not False else 0.75 + 0.25 * math.sin(2 * math.pi * self.fase / self.FASES)

    @property
    def imagen(self) -> tk.PhotoImage:
        return self._cache[self._clave()]

    def _clave(self):
        return (self.estado, self.fase if self.estado is False else 0)

    def dibujar(self) -> None:
        clave = self._clave()
        if clave not in self._cache:
            self._cache[clave] = self._cuadro()
        if self.etiqueta is not None:
            self.etiqueta.configure(image=self._cache[clave])

    def _cuadro(self):
        borde, cuerpo, brillo = LED_COLORES[self.estado]
        k = self._intensidad()
        encendido = self.estado is not None
        c = (self.TAM - 1) / 2
        r = self.RADIO
        rb = r + 1.2                                   # aro: fino y sin canto claro
        filas, vacios = [], []
        for y in range(self.TAM):
            fila = []
            for x in range(self.TAM):
                d = math.hypot(x - c, y - c)
                col = None
                if encendido and d > rb:                # resplandor: se funde con el fondo
                    t = max(0.0, 1 - (d - rb) / (c + 0.5 - rb)) ** 2 * 0.55 * k
                    if t > 0.03:
                        col = _mezclar(self.fondo, cuerpo, t)
                cob = min(1.0, max(0.0, rb + 0.5 - d))
                if cob > 0:
                    col = _mezclar(col or self.fondo, "#3B4048", cob)
                cob = min(1.0, max(0.0, r + 0.5 - d))
                if cob > 0:
                    t = 1 - min(1.0, math.hypot(x - c, y - c + 0.7) / r)     # 0 en el borde, 1 en el centro
                    lente = _mezclar(borde, cuerpo, min(1.0, 0.35 + t * 1.3 * k))
                    if t > 0.6:
                        lente = _mezclar(lente, brillo, (t - 0.6) / 0.4 * 0.55 * k)
                    if self.estado is False:
                        lente = _mezclar("#2A0A0A", lente, 0.35 + 0.65 * k)
                    col = _mezclar(col or self.fondo, lente, cob)
                if col is None:
                    vacios.append((x, y))
                fila.append(col or self.fondo)
            filas.append("{" + " ".join(fila) + "}")
        imagen = tk.PhotoImage(width=self.TAM, height=self.TAM)
        imagen.put(" ".join(filas))
        for x, y in vacios:
            imagen.transparency_set(x, y, True)
        return imagen


def _esperar_decision(yo, que: str, motivo: str) -> str:
    """Avisa a la ventana que la búsqueda quedó en pausa en «que» y espera lo que elija el usuario:
    «continuar», «reintentar» o «cancelar» (también si se cancela la búsqueda mientras tanto)."""
    yo.cola.put(("pausa", "", {"texto": que, "motivo": motivo}))
    while True:
        try:
            return yo._decision.get(timeout=0.4)
        except queue.Empty:
            if yo.cancelar.is_set():
                return "cancelar"


class AsuntoOmitido(Exception):
    """El usuario eligió «Continuar» en la pausa: se salta este asunto y se sigue con el siguiente."""

    def __init__(self, texto: str, motivo: str):
        super().__init__(texto)
        self.texto, self.motivo = texto, motivo


# ================================================================== ventana

class DialogoAlineamientos(tk.Toplevel):
    """Quién es oficialismo, simpatizante u oposición: por bloque y, si hace falta, senador por senador.

    Trabaja sobre una copia: lo elegido solo se guarda con «Guardar»."""

    def __init__(self, padre, padron, alineamientos, al_guardar):
        super().__init__(padre)
        self.title("Oficialismo y oposición")
        self.transient(padre)
        ancho = min(1000, self.winfo_screenwidth() - 120)               # grande para que se lea todo, sin llegar a
        alto = min(700, self.winfo_screenheight() - 140)                # pantalla completa
        self.geometry(f"{ancho}x{alto}")
        self.minsize(min(900, ancho), min(560, alto))
        self.padron = padron
        self.alin = alin_mod.Alineamientos(dict(alineamientos.bloques), dict(alineamientos.senadores))
        self.al_guardar = al_guardar
        ttk.Label(self, wraplength=ancho - 50, justify="left",
                  text="Elegí a quiénes tratar como oficialismo, simpatizantes, oposición dialoguista u oposición. Marcá uno o varios y "
                       "tocá la categoría. Lo que definas por senador pisa lo de su bloque. Es tu clasificación: el "
                       "programa no decide quién es quién (solo parte con La Libertad Avanza como oficialismo)."
                  ).pack(anchor="w", padx=12, pady=(10, 6))
        self.cuaderno = ttk.Notebook(self)
        self.cuaderno.pack(fill="both", expand=True, padx=12)
        self.arbol_bloques = self._arbol((("bloque", "Bloque", 400), ("senadores", "Senadores", 100),
                                          ("categoria", "Categoría", 200)))
        self.arbol_senadores = self._arbol((("senador", "Senador", 280), ("bloque", "Bloque", 250),
                                            ("categoria", "Categoría", 170), ("ajuste", "Ajuste", 70)))
        self.cuaderno.add(self.arbol_bloques.master, text="Por bloque")
        self.cuaderno.add(self.arbol_senadores.master, text="Por senador")
        barra = ttk.Frame(self)
        barra.pack(fill="x", padx=12, pady=(8, 0))
        for categoria in alin_mod.OPCIONES:
            ttk.Button(barra, text=categoria, command=lambda c=categoria: self._asignar(c)).pack(side="left", padx=(0, 6))
        ttk.Button(barra, text="Que siga a su bloque", command=lambda: self._asignar("")).pack(side="left", padx=(12, 0))
        pie = ttk.Frame(self)
        pie.pack(fill="x", padx=12, pady=10)
        ttk.Button(pie, text="Guardar", command=self._guardar).pack(side="right")
        ttk.Button(pie, text="Cancelar", command=self.destroy).pack(side="right", padx=(0, 6))
        self._llenar()

    def _arbol(self, columnas) -> ttk.Treeview:
        marco = ttk.Frame(self.cuaderno)
        arbol = ttk.Treeview(marco, columns=[c[0] for c in columnas], show="headings", selectmode="extended")
        for clave, titulo, ancho in columnas:
            arbol.heading(clave, text=titulo)
            arbol.column(clave, width=ancho, anchor="w")
        barra = ttk.Scrollbar(marco, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=barra.set)
        arbol.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        return arbol

    def _llenar(self) -> None:
        elegidos = {a: set(a.selection()) for a in (self.arbol_bloques, self.arbol_senadores)}
        legisladores = self.padron.legisladores
        por_bloque: dict[str, int] = {}
        for x in legisladores:
            por_bloque[x.bloque] = por_bloque.get(x.bloque, 0) + 1
        self.arbol_bloques.delete(*self.arbol_bloques.get_children())
        for b, n in sorted(por_bloque.items(), key=lambda kv: (-kv[1], kv[0])):
            self.arbol_bloques.insert("", "end", iid=b, values=(b, n, self.alin.del_bloque(b)))
        self.arbol_senadores.delete(*self.arbol_senadores.get_children())
        for x in sorted(legisladores, key=lambda x: x.legible):
            self.arbol_senadores.insert("", "end", iid=str(x.id), values=(
                x.legible, x.bloque, self.alin.de(x), "•" if self.alin.ajuste(x) else ""))
        for arbol, iids in elegidos.items():
            presentes = [i for i in iids if arbol.exists(i)]
            if presentes:
                arbol.selection_set(presentes)

    def _asignar(self, categoria: str) -> None:
        if self.cuaderno.index(self.cuaderno.select()) == 0:
            if categoria:
                for b in self.arbol_bloques.selection():
                    self.alin.fijar_bloque(b, categoria)
        else:
            for iid in self.arbol_senadores.selection():
                self.alin.fijar_senador(int(iid), categoria)
        self._llenar()

    def _guardar(self) -> None:
        self.al_guardar(self.alin)
        self.destroy()


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{TITULO} ({__version__})")     # barra de título y de tareas: cada copia dice qué versión es
        self._icono()
        self.configure(bg=P["piedra"])
        self.minsize(940, 600)
        self.cfg = cargar_config()
        ancho = min(1400, self.winfo_screenwidth() - 40)
        alto = min(920, self.winfo_screenheight() - 70)
        self.geometry(f"{ancho}x{alto}+20+10")

        self.cola: queue.Queue = queue.Queue()
        self.cancelar = threading.Event()
        self._decision: queue.Queue = queue.Queue()      # respuesta de la ventana de pausa al hilo de trabajo
        self.hilo: threading.Thread | None = None
        self.resultados: list = []
        self.actual = None
        self._enlaces: dict[str, str] = {}
        self._contando = False

        self._fuentes()
        self._estilos()
        self._variables()
        self._menu()
        self._construir()
        self._atajos()
        self.after(800, self._refrescar_tiempos)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.after(120, self._procesar_cola)
        self.after(3000, self._buscar_version)
        actualizaciones.limpiar_restos()
        self.txt_expedientes.focus_set()

    # --------------------------------------------------------------- estilo
    def _icono(self) -> None:
        """Logo del Senado en la ventana y la barra de tareas (en el .exe viaja con --add-data)."""
        if ICONO.exists():
            try:
                self.iconbitmap(default=str(ICONO))
            except tk.TclError:
                pass                                   # fuera de Windows Tk puede no aceptar .ico

    def _fuentes(self) -> None:
        familias = set(tkfont.families(self))

        def elegir(*opciones):
            return next((f for f in opciones if f in familias), "TkDefaultFont")

        sans = elegir("Segoe UI", "Helvetica Neue", "Helvetica", "DejaVu Sans", "Arial")
        serif = elegir("Georgia", "Cambria", "DejaVu Serif", "Times New Roman")
        for nombre in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            tkfont.nametofont(nombre).configure(family=sans, size=10)
        self.f_normal = tkfont.Font(family=sans, size=10)
        self.f_chica = tkfont.Font(family=sans, size=9)
        self.f_negrita = tkfont.Font(family=sans, size=10, weight="bold")
        self.f_titulo = tkfont.Font(family=serif, size=26)
        self.f_numero = tkfont.Font(family=serif, size=22)
        self.f_situacion = tkfont.Font(family=serif, size=14)
        self.f_extracto = tkfont.Font(family=serif, size=11)
        self.option_add("*TCombobox*Listbox.font", self.f_normal)

    def _estilos(self) -> None:
        e = ttk.Style(self)
        e.theme_use("clam")
        e.configure(".", background=P["piedra"], foreground=P["tinta"], font=self.f_normal,
                    bordercolor=P["linea"], focuscolor=P["cupula_tenue"])
        e.configure("Tarjeta.TFrame", background=P["papel"])
        e.configure("TLabel", background=P["piedra"])
        e.configure("Tarjeta.TLabel", background=P["papel"])
        e.configure("Seccion.TLabel", background=P["papel"], font=self.f_negrita)
        e.configure("Rotulo.TLabel", background=P["papel"], foreground=P["suave"])
        e.configure("Revision.TLabel", background=P["papel"], foreground=P["cupula_oscura"], font=self.f_normal)
        e.configure("Chico.TMenubutton", background=P["boton"], foreground="#FFFFFF", arrowcolor="#FFFFFF",
                    bordercolor=P["boton"], lightcolor=P["boton"], darkcolor=P["boton"], padding=(8, 2),
                    font=self.f_chica)
        e.map("Chico.TMenubutton", background=[("active", P["boton_activo"]), ("pressed", P["boton_activo"])])
        e.configure("Ayuda.TLabel", background=P["papel"], foreground=P["suave"], font=self.f_chica)
        e.configure("Enlace.TLabel", background=P["papel"], foreground=P["cupula"], font=self.f_chica)
        e.configure("Estado.TLabel", background=P["piedra"], foreground=P["tinta"])
        e.configure("Tarjeta.TCheckbutton", background=P["papel"], indicatorbackground=P["papel"],
                    indicatorforeground=P["cupula_oscura"], indicatormargin=(0, 0, 6, 0))
        e.map("Tarjeta.TCheckbutton", background=[("active", P["papel"])],
              indicatorbackground=[("disabled", P["piedra"])],
              indicatorforeground=[("disabled", P["apagado"])])
        e.configure("Tarjeta.TRadiobutton", background=P["papel"], indicatorbackground=P["papel"],
                    indicatorforeground=P["cupula_oscura"])
        e.map("Tarjeta.TRadiobutton", background=[("active", P["papel"])])
        e.configure("TSpinbox", fieldbackground=P["papel"], padding=4, arrowsize=12)
        e.configure("TButton", padding=(12, 6), background=P["boton"], foreground="#FFFFFF", bordercolor=P["boton"],
                    lightcolor=P["boton"], darkcolor=P["boton"])
        e.map("TButton",
              background=[("disabled", P["apagado"]), ("pressed", P["boton_activo"]), ("active", P["boton_activo"])],
              foreground=[("disabled", "#F2F6FC")],
              lightcolor=[("active", P["boton_activo"])], darkcolor=[("active", P["boton_activo"])])
        e.configure("Chico.TButton", padding=(8, 2), font=self.f_chica, width=0)
        e.configure("Barra.TButton", padding=(10, 6), width=0)
        e.configure("Acento.TButton", padding=(18, 8), font=self.f_negrita)
        # El botón principal mientras se trabaja: «Cancelar», en el rojo lacre de la paleta.
        e.configure("Cancelar.TButton", padding=(18, 8), font=self.f_negrita, background=P["lacre"],
                    bordercolor=P["lacre"], lightcolor=P["lacre"], darkcolor=P["lacre"])
        e.map("Cancelar.TButton", background=[("disabled", P["apagado"]), ("active", "#6E2424")])
        e.configure("Vertical.TScrollbar", background=P["linea"], troughcolor=P["papel"], bordercolor=P["papel"],
                    arrowcolor=P["suave"], lightcolor=P["linea"], darkcolor=P["linea"], gripcount=0, arrowsize=11)
        e.map("Vertical.TScrollbar", background=[("active", P["apagado"])])
        e.configure("Horizontal.TScrollbar", background=P["linea"], troughcolor=P["papel"], bordercolor=P["papel"],
                    arrowcolor=P["suave"], lightcolor=P["linea"], darkcolor=P["linea"], gripcount=0, arrowsize=11)
        e.map("Horizontal.TScrollbar", background=[("active", P["apagado"])])
        e.configure("TEntry", fieldbackground=P["papel"], padding=5)
        e.configure("TCombobox", fieldbackground=P["papel"], padding=4)
        e.map("TCombobox", fieldbackground=[("readonly", P["papel"])])
        e.configure("Horizontal.TProgressbar", troughcolor=P["linea"], background=P["cupula"],
                    lightcolor=P["cupula"], darkcolor=P["cupula"], bordercolor=P["linea"], thickness=6)
        e.configure("TNotebook", background=P["piedra"], borderwidth=0, tabmargins=(0, 4, 0, 0))
        e.configure("TNotebook.Tab", padding=(16, 7), background=P["piedra"], foreground=P["suave"])
        e.map("TNotebook.Tab", background=[("selected", P["papel"])], foreground=[("selected", P["tinta"])])
        e.configure("Treeview", rowheight=26, background=P["papel"], fieldbackground=P["papel"], borderwidth=0)
        e.configure("Treeview.Heading", background=P["piedra"], foreground=P["suave"], font=self.f_negrita,
                    relief="flat", padding=(6, 6))
        e.map("Treeview", background=[("selected", "#BCD2F0")], foreground=[("selected", P["tinta"])])

    def _variables(self) -> None:
        c = self.cfg
        self.var_tipo = tk.StringVar(value=TIPO_AUTOMATICO)
        self.var_reuniones = tk.BooleanVar(value=c.get("reuniones", True))
        self.var_asesores = tk.BooleanVar(value=c.get("asesores", True))
        self.var_agenda = tk.BooleanVar(value=c.get("agenda", True))
        self.var_mensaje = tk.BooleanVar(value=c.get("mensaje_pe", False))   # notas del PE: el OCR es lento
        self.var_sumario = tk.BooleanVar(value=c.get("sumario", False))   # compartida por los tres informes
        self.var_docx = tk.BooleanVar(value=c.get("docx", True))
        self.var_html = tk.BooleanVar(value=c.get("html", True))
        self.var_pdf = tk.BooleanVar(value=c.get("pdf", False))
        self.var_carpeta = tk.StringVar(value=c.get("carpeta", str(config.carpeta_informes_por_defecto())))
        self.var_cache = tk.BooleanVar(value=c.get("usar_cache", True))
        self.var_diagnostico = tk.BooleanVar(value=c.get("diagnostico", False))
        anio = datetime.now().year
        self.ejes: list[Eje] = cargar_ejes()
        self.var_eje = tk.StringVar(value=SIN_EJE)
        self.var_palabras = tk.StringVar()
        self.var_modo = tk.StringVar(value="alguna")
        self.var_excluir = tk.StringVar()
        self.var_desde = tk.StringVar(value=str(anio - 1))
        self.var_hasta = tk.StringVar(value=str(anio))
        self.var_origen = tk.StringVar(value=TODOS_ORIGENES)
        self.var_comision = tk.StringVar(value=CUALQUIER_COMISION)
        self.var_autor = tk.StringVar(value=CUALQUIER_AUTOR)
        self.var_bloque = tk.StringVar(value=CUALQUIER_BLOQUE)
        self.lista_autores: list = []
        self.lista_bloques: dict = {}
        self._cargando_senadores = False
        tipos_guardados = c.get("tema_tipos", ["PL", "PR", "PC"])
        self.vars_tipos = {t: tk.BooleanVar(value=t in tipos_guardados) for t, _ in TIPOS_TEMA}
        self.var_detallar = tk.BooleanVar(value=c.get("tema_detallar", True))
        self.var_reuniones_tema = tk.BooleanVar(value=False)
        self.var_masa = tk.StringVar(value=c.get("masa_busqueda") if c.get("masa_busqueda") in self.BUSQUEDAS_MASA else self.TEMA)
        self.var_mb_desde = tk.StringVar(value=f"01/01/{anio}")
        self.var_mb_hasta = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.var_mb_palabras = tk.StringVar()
        self.var_mb_numero = tk.StringVar()
        self.var_mb_tipo = tk.StringVar(value=self.TODOS_MB)
        self.var_mb_ambito = tk.StringVar(value=self.TODOS_MB)
        self.var_mb_comision = tk.StringVar(value=CUALQUIER_COMISION)
        self.var_mb_asesores = tk.BooleanVar(value=c.get("masa_asesores", True))
        self.var_mb_juntar = tk.BooleanVar(value=c.get("masa_juntar", True))
        self.var_mb_texto = tk.BooleanVar(value=c.get("masa_texto", True))
        self.var_mb_vt = tk.BooleanVar(value=False)
        self.var_mb_nuevas = tk.BooleanVar(value=c.get("masa_nuevas", False))
        self.var_mb_resultado = tk.StringVar(value=self.TODOS_MB)
        self.var_mb_expediente = tk.StringVar()
        self.vars_masa_formatos = {f: tk.BooleanVar(value=f in c.get("masa_formatos", ["xlsx", "csv", "html"]))
                                   for f in busqueda_masa.FORMATOS}
        self.var_individuales = tk.BooleanVar(value=False)
        self.var_t_docx = tk.BooleanVar(value=c.get("tema_docx", True))
        self.var_t_html = tk.BooleanVar(value=c.get("tema_html", True))
        self.var_t_xlsx = tk.BooleanVar(value=c.get("tema_xlsx", True))
        self.var_t_pdf = tk.BooleanVar(value=c.get("tema_pdf", False))
        self.lista_seguimiento = Lista()
        self.var_seg_alias = tk.StringVar()
        self.registro_ae = asuntos_entrados.Registro.cargar()
        desde = date.fromisoformat(self.registro_ae.desde) if self.registro_ae.desde else date.today() - timedelta(days=7)
        self.var_ae_desde = tk.StringVar(value=f"{desde:%d/%m/%Y}")
        self.vars_ae_tipos = {t: tk.BooleanVar(value=True) for t, _ in TIPOS_TEMA}
        self.var_ae_origen = tk.StringVar(value=TODOS_ORIGENES)
        self.var_ae_texto = tk.StringVar()
        self.var_ae_info = tk.StringVar()
        self.var_ae_informe = tk.BooleanVar(value=c.get("asuntos_informe", False))
        origenes = asuntos_entrados.origenes_de(self.registro_ae.profundidad)
        self.var_ae_sin_dae = tk.BooleanVar(value="PE" in origenes)
        self.var_ae_ov_p = tk.BooleanVar(value="OV" in origenes)
        self._ae_lista: list = []
        self.var_seg_info = tk.StringVar()
        self.var_seg_ultima = tk.StringVar()
        self.var_seg_archivo = tk.BooleanVar(value=True)     # el resumen de cada revisión siempre se guarda
        self._principales: list = []                          # (botón principal de cada panel, su comando)
        self._textos_principales: dict = {}                   # su texto mientras dice «Cancelar»
        self._ancla_seguimiento = None
        self._marcados: set[str] = set()
        self._mensaje_fin = ""
        self.var_notas = tk.StringVar()
        self.var_seg_grupo = tk.StringVar(value=TODOS_LOS_SEGUIDOS)
        self.var_seg_reuniones = tk.BooleanVar(value=c.get("seguimiento_reuniones", True))
        self.var_seg_relacionados = tk.BooleanVar(value=c.get("seguimiento_relacionados", False))
        self.var_ses_fuente = tk.StringVar(value="Abrí un archivo, buscá el plan en el sitio o pegá el texto.")
        self.var_ses_plan = tk.StringVar()
        self.var_ses_reuniones = tk.BooleanVar(value=False)
        self.var_ses_relacionados = tk.BooleanVar(value=c.get("sesion_relacionados", False))
        self.var_ses_taquigrafica = tk.BooleanVar(value=c.get("sesion_taquigrafica", True))
        self.var_votos_particulares = tk.BooleanVar(value=c.get("votos_particulares", False))
        self.vars_ses_formatos = {f: tk.BooleanVar(value=f in c.get("sesion_formatos", ["docx", "html", "xlsx", "csv"]))
                                  for f in ("docx", "html", "xlsx", "csv", "pdf")}
        self.planes_publicados: list = []
        self.plan_publicado = None
        self.ses_fuente = ""
        self.comisiones_por_nombre = {nombre_comision(n): i for i, n in sorted(config.COMISIONES.items(),
                                                                              key=lambda kv: nombre_comision(kv[1]))}
        self.var_estado = tk.StringVar(value="Escribí uno o más expedientes y presioná «Generar informe».")
        self.var_resultado = tk.StringVar()
        self.var_tiempo = tk.StringVar()                      # «01:45», bajando, mientras se busca
        self._falta_mostrada: float | None = None
        self.var_cabecera = tk.StringVar()                    # número y situación fijos sobre el resultado
        self._tiempos: list = []                              # (botón principal, etiqueta, función que estima)
        self._t0 = None
        self._est_activo = 60.0
        self._avance = (0, 0)
        self._cal_ventana = None
        self._cal_lunes = calendario.lunes_de(date.today())
        self._cal_cache = None                                # (momento, reuniones, comisiones sin leer)
        self._cal_cargando = False
        # Formatos de cada panel (Herramientas → Formatos de los informes); debajo del botón principal, un resumen.
        self.formatos_paneles = {
            "expedientes": [("Word", self.var_docx), ("HTML", self.var_html), ("PDF", self.var_pdf)],
            "tema": [("Word", self.var_t_docx), ("HTML", self.var_t_html), ("Excel", self.var_t_xlsx),
                     ("PDF", self.var_t_pdf)],
            "sesion": [("Word", self.vars_ses_formatos["docx"]), ("HTML", self.vars_ses_formatos["html"]),
                       ("Excel", self.vars_ses_formatos["xlsx"]), ("CSV (Power BI)", self.vars_ses_formatos["csv"]),
                       ("PDF", self.vars_ses_formatos["pdf"])],
            "masa": [("Excel", self.vars_masa_formatos["xlsx"]), ("CSV (Power BI)", self.vars_masa_formatos["csv"]),
                     ("HTML", self.vars_masa_formatos["html"]), ("PDF", self.vars_masa_formatos["pdf"])],
        }
        self.vars_resumen_formatos = {panel: tk.StringVar() for panel in self.formatos_paneles}
        for panel, opciones in self.formatos_paneles.items():
            for _nombre, variable in opciones:
                variable.trace_add("write", lambda *_a, p=panel: self._resumir_formatos(p))
            self._resumir_formatos(panel)

    def _resumir_formatos(self, panel: str) -> None:
        """«Formatos: Word y HTML · cambiar»."""
        elegidos = [nombre for nombre, variable in self.formatos_paneles[panel] if variable.get()]
        texto = (", ".join(elegidos[:-1]) + " y " + elegidos[-1]) if len(elegidos) > 1 else \
            (elegidos[0] if elegidos else "ninguno")
        self.vars_resumen_formatos[panel].set(f"Formatos: {texto} · cambiar")

    def _elegir_formatos(self) -> None:
        """Herramientas → Formatos de los informes: qué archivos guarda cada panel."""
        v = tk.Toplevel(self)
        v.title("Formatos de los informes")
        v.transient(self)
        v.resizable(False, False)
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(18, 14, 18, 14))
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Qué archivos se guardan al generar cada informe.", style="Tarjeta.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        for fila, (panel, titulo) in enumerate((("expedientes", "Expedientes"), ("tema", "Por tema"),
                                                 ("masa", MASA), ("sesion", "Sesión")), 1):
            ttk.Label(marco, text=titulo, style="Rotulo.TLabel").grid(row=fila, column=0, sticky="w", padx=(0, 12),
                                                                     pady=4)
            caja = ttk.Frame(marco, style="Tarjeta.TFrame")
            caja.grid(row=fila, column=1, sticky="w", pady=4)
            for nombre, variable in self.formatos_paneles[panel]:
                ttk.Checkbutton(caja, text=nombre, variable=variable, style="Tarjeta.TCheckbutton").pack(
                    side="left", padx=(0, 10))
        ttk.Label(marco, text="Asuntos entrados tiene su propia casilla para el informe; el seguimiento guarda "
                              "siempre su resumen.", style="Ayuda.TLabel", wraplength=420, justify="left").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(marco, text="Listo", command=v.destroy).grid(row=5, column=1, sticky="e", pady=(12, 0))
        v.grab_set()

    # -------------------------------------------------------------- atajos
    ATAJOS = (
        ("Modos", (("Ctrl+1 … 5", "Cambiar de modo"),
                   ("Ctrl+L", "Ir al campo principal"),
                   ("Ctrl+Enter", "Generar o buscar"),
                   ("Esc", "Cancelar la consulta en curso"))),
        ("Resultados", (("Ctrl+R", "Alternar entre datos y resultados"),
                        ("Ctrl+Tab", "Pestaña siguiente (con Mayús, la anterior)"),
                        ("Ctrl+F", "Filtrar la lista (Esc la limpia)"),
                        ("Clic en encabezado", "Ordenar: ▲, ▼, sin orden"),
                        ("Ctrl+A · Espacio", "Marcar todas · marcar la fila"),
                        ("Ctrl+C", "Copiar las filas elegidas"),
                        ("Enter", "Abrir la fila elegida"))),
        ("Menús y ventanas", (("Alt+A · H · E · Y", "Archivo · Herramientas · Enlaces · Ayuda"),
                              ("F10", "Recorrer los menús con las flechas"),
                              ("F7", "Calendario de comisiones"),
                              ("Ctrl+← →  ·  Inicio", "En el calendario: semana anterior o siguiente · hoy"),
                              ("F1 (mantener)", "Ver esta tabla mientras se presiona"))),
    )

    def _tabla_atajos(self, padre) -> None:
        """La tabla de atajos: rejilla con líneas bien visibles, tecla a la izquierda y qué hace a la derecha."""
        rejilla = tk.Frame(padre, bg=P["cupula_oscura"], padx=1, pady=1)
        rejilla.pack(fill="x")
        fila = 0
        for titulo, atajos in self.ATAJOS:
            tk.Label(rejilla, text=titulo, bg=P["cupula"], fg="#FFFFFF", font=self.f_negrita, anchor="w",
                     padx=10, pady=4).grid(row=fila, column=0, columnspan=2, sticky="ew", pady=(0 if fila == 0 else 1, 1))
            fila += 1
            for tecla, que in atajos:
                tk.Label(rejilla, text=tecla, bg=P["cupula_tenue"], fg=P["tinta"], font=self.f_negrita, anchor="w",
                         padx=10, pady=4).grid(row=fila, column=0, sticky="nsew", padx=(0, 1), pady=(0, 1))
                tk.Label(rejilla, text=que, bg=P["papel"], fg=P["tinta"], font=self.f_normal, anchor="w",
                         padx=10, pady=4).grid(row=fila, column=1, sticky="nsew", pady=(0, 1))
                fila += 1
        rejilla.columnconfigure(0, minsize=190)
        rejilla.columnconfigure(1, weight=1, minsize=330)

    def _ver_atajos(self) -> None:
        v = tk.Toplevel(self)
        v.title("Atajos de teclado")
        v.transient(self)
        v.resizable(False, False)
        v.configure(bg=P["papel"])
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(16, 14, 16, 12))
        marco.pack(fill="both", expand=True)
        self._tabla_atajos(marco)
        ttk.Button(marco, text="Cerrar", command=v.destroy).pack(anchor="e", pady=(12, 0))
        v.bind("<Escape>", lambda _e: v.destroy())
        v.grab_set()

    def _atajos_pantallazo(self, abrir: bool) -> None:
        """Mantener F1: la tabla aparece mientras se presiona y se va al soltar. Windows repite la pulsación
        mientras la tecla sigue abajo, así que el cierre espera un instante por si llega otra."""
        if self._pantallazo_espera is not None:
            self.after_cancel(self._pantallazo_espera)
            self._pantallazo_espera = None
        if not abrir:
            self._pantallazo_espera = self.after(180, self._cerrar_pantallazo)
            return
        if self._pantallazo is not None and self._pantallazo.winfo_exists():
            return
        v = self._pantallazo = tk.Toplevel(self)
        v.overrideredirect(True)                          # sin marco ni foco: la tecla sigue llegando a la ventana
        v.attributes("-topmost", True)
        v.configure(bg=P["cupula_oscura"], padx=2, pady=2)
        interior = tk.Frame(v, bg=P["papel"], padx=14, pady=12)
        interior.pack()
        self._tabla_atajos(interior)
        tk.Label(interior, text="Suelta F1 para cerrar", bg=P["papel"], fg=P["suave"], font=self.f_chica).pack(
            anchor="e", pady=(8, 0))
        v.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - v.winfo_reqwidth()) // 2
        y = self.winfo_rooty() + max(10, (self.winfo_height() - v.winfo_reqheight()) // 2)
        v.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _cerrar_pantallazo(self) -> None:
        self._pantallazo_espera = None
        if self._pantallazo is not None and self._pantallazo.winfo_exists():
            self._pantallazo.destroy()
        self._pantallazo = None

    def _atajos(self) -> None:
        self._foco_entrada = self._foco_resultados = None
        self.bind_all("<Control-Return>", lambda _e: self._boton_principal() or "break")
        self.bind_all("<Escape>", self._escape_global)
        for n in range(1, 6):
            self.bind_all(f"<Control-Key-{n}>", lambda _e, i=n - 1: self._ir_a_modo(i) or "break")
        self.bind_all("<Control-l>", lambda _e: self._ir_a_campo() or "break")
        self.bind_all("<Control-L>", lambda _e: self._ir_a_campo() or "break")
        self.bind_all("<Control-r>", lambda _e: self._alternar_resultados() or "break")
        self.bind_all("<Control-R>", lambda _e: self._alternar_resultados() or "break")
        self.bind_all("<Control-f>", lambda _e: self._filtrar_lista() or "break")
        self.bind_all("<Control-F>", lambda _e: self._filtrar_lista() or "break")
        self.bind_all("<Control-c>", self._copiar_filas)
        self._pantallazo = self._pantallazo_espera = None
        self.bind_all("<KeyPress-F1>", lambda _e: self._atajos_pantallazo(True) or "break")
        self.bind_all("<KeyRelease-F1>", lambda _e: self._atajos_pantallazo(False) or "break")
        self.bind_all("<F7>", lambda _e: self._abrir_calendario())
        self.bind_all("<F10>", lambda _e: self._abrir_menu("Archivo") or "break")
        for titulo, letra in (("Archivo", "a"), ("Herramientas", "h"), ("Enlaces útiles", "e"), ("Ayuda", "y")):
            for forma in (letra, letra.upper()):
                self.bind_all(f"<Alt-{forma}>", lambda _e, t=titulo: self._abrir_menu(t) or "break")
        self.bind_all("<FocusIn>", self._recordar_foco, add="+")

    def _abrir_menu(self, titulo: str) -> None:
        self.cascadas[titulo][1]()

    def _dentro_de(self, widget, ancestro) -> bool:
        while widget is not None:
            if widget == ancestro:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _recordar_foco(self, evento) -> None:
        if self._dentro_de(evento.widget, self.modos):
            self._foco_entrada = evento.widget
        elif self._dentro_de(evento.widget, self.pestanias):
            self._foco_resultados = evento.widget

    def _modo_actual(self) -> int:
        return self.modos.index(self.modos.select())

    def _ir_a_modo(self, indice: int) -> None:
        self.modos.select(indice)
        self._ir_a_campo()

    def _campo_principal(self):
        modo = self._modo_actual()
        if modo == 0:
            return self.txt_expedientes
        if modo == 1:
            return self.campo_tema if self.var_masa.get() == self.TEMA else self.campo_masa
        if modo == 2:
            return self.txt_seg_nuevos
        if modo == 3:
            return self.txt_plan
        return self.campo_asuntos

    def _ir_a_campo(self) -> None:
        campo = self._campo_principal()
        campo.focus_set()
        if isinstance(campo, ttk.Entry):
            campo.selection_range(0, "end")

    def _boton_principal(self) -> None:
        """Ctrl+Enter: el botón principal del modo que se está viendo (si se está trabajando, no hace nada)."""
        if self.hilo and self.hilo.is_alive():
            return
        for boton, _comando in self._principales:
            if boton.winfo_viewable():
                boton.invoke()
                return

    def _escape_global(self, _evento=None) -> None:
        foco = self.focus_get()
        if foco is not None and foco.winfo_toplevel() is not self:       # una ventana de pausa o de diálogo
            return
        if self.hilo and self.hilo.is_alive():
            self._cancelar()

    def _tabla_actual(self):
        """La lista de resultados que se está viendo (o None si se ve un texto)."""
        pestania = self.pestanias.nametowidget(self.pestanias.select())
        for hijo in pestania.winfo_children():
            if isinstance(hijo, ArbolFiltrable):
                return hijo
        return None

    def _alternar_resultados(self) -> None:
        """Ctrl+R: del panel de datos a los resultados y de vuelta (cada lado recuerda dónde estaba el foco)."""
        foco = self.focus_get()
        if foco is not None and self._dentro_de(foco, self.pestanias):
            destino = self._foco_entrada if self._foco_entrada and self._foco_entrada.winfo_exists() else None
            (destino or self._campo_principal()).focus_set()
            return
        tabla = self._tabla_actual()
        if tabla is not None:
            tabla.focus_set()
            if not tabla.selection() and tabla.get_children():
                primero = tabla.get_children()[0]
                tabla.selection_set(primero)
                tabla.focus(primero)
        else:
            self.pestanias.nametowidget(self.pestanias.select()).winfo_children()[0].focus_set()

    def _filtrar_lista(self) -> None:
        tabla = self._tabla_actual()
        if tabla is None:                              # se ve un texto: se pasa a la lista, si la hay
            for i in range(self.pestanias.index("end")):
                if self.pestanias.tab(i, "state") != "hidden":
                    pagina = self.pestanias.nametowidget(self.pestanias.tabs()[i])
                    if any(isinstance(h, ArbolFiltrable) for h in pagina.winfo_children()):
                        self.pestanias.select(i)
                        tabla = self._tabla_actual()
                        break
        if tabla is not None:
            tabla.abrir_barra()

    def _copiar_filas(self, evento):
        """Ctrl+C en una lista: copia las filas elegidas (separadas por tabulaciones), para pegar en Excel."""
        arbol = evento.widget
        if not isinstance(arbol, ArbolFiltrable):
            return None
        filas = arbol.selection()
        if not filas:
            return None
        columnas = arbol.columnas_visibles()
        texto = "\n".join("\t".join(str(arbol.set(i, c)) for c in columnas) for i in filas)
        self.clipboard_clear()
        self.clipboard_append(texto)
        self.var_estado.set(f"{len(filas)} fila{'s' if len(filas) != 1 else ''} copiada{'s' if len(filas) != 1 else ''}.")
        return "break"

    # ---------------------------------------------------------------- menú
    def _menu(self) -> None:
        # Barra de menú propia (Tk no deja poner nada más en la nativa): cada título abre su menú de siempre
        # y las luces de conexión van a la derecha, en la misma fila.
        barra = tk.Frame(self, bg=P["papel"])
        barra.pack(fill="x")
        self.barra_menu = barra
        tk.Frame(self, bg=P["linea"], height=1).pack(fill="x")
        f_menu = tkfont.Font(family=self.f_chica.actual("family"), size=10)

        def cascada(titulo: str, menu: tk.Menu) -> None:
            etiqueta = tk.Label(barra, text=titulo, bg=P["papel"], fg=P["tinta"], font=f_menu, padx=11, pady=4)
            etiqueta.pack(side="left")

            def abrir(_e=None) -> None:
                etiqueta.configure(bg=P["piedra"])
                try:
                    menu.tk_popup(etiqueta.winfo_rootx(), etiqueta.winfo_rooty() + etiqueta.winfo_height())
                finally:
                    menu.grab_release()
                    etiqueta.configure(bg=P["papel"])
            etiqueta.bind("<Button-1>", abrir)
            etiqueta.bind("<Enter>", lambda _e: etiqueta.configure(bg=P["cupula_tenue"]))
            etiqueta.bind("<Leave>", lambda _e: etiqueta.configure(bg=P["papel"]))
            self.cascadas[titulo] = (etiqueta, abrir)
        self.cascadas: dict = {}
        archivo = tk.Menu(barra, tearoff=False)
        archivo.add_command(label="Generar informe / buscar", accelerator="Ctrl+Enter", command=self._boton_principal)
        archivo.add_command(label="Abrir carpeta de informes", command=self._abrir_carpeta)
        archivo.add_command(label="Cambiar carpeta de informes…", command=self._elegir_carpeta)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self._cerrar)
        cascada("Archivo", archivo)
        herramientas = tk.Menu(barra, tearoff=False)
        herramientas.add_command(label="Formatos de los informes…", command=self._elegir_formatos)
        herramientas.add_separator()
        herramientas.add_checkbutton(label="Usar caché (consultas repetidas más rápidas)", variable=self.var_cache)
        herramientas.add_checkbutton(label="Guardar las páginas descargadas (diagnóstico)",
                                     variable=self.var_diagnostico)
        herramientas.add_command(label="Abrir carpeta de diagnóstico", command=self._abrir_diagnostico)
        herramientas.add_command(label="Abrir carpeta de configuración", command=self._abrir_configuracion)
        herramientas.add_separator()
        herramientas.add_command(label="Calendario de comisiones…", accelerator="F7", command=self._abrir_calendario)
        herramientas.add_command(label="Resumen diario (correo y aviso)…", command=self._config_correo)
        herramientas.add_separator()
        herramientas.add_command(label="Vaciar caché", command=self._vaciar_cache)
        cascada("Herramientas", herramientas)
        enlaces = tk.Menu(barra, tearoff=False)
        for enlace in ENLACES:
            if enlace is None:
                enlaces.add_separator()
            else:
                enlaces.add_command(label=enlace[0], command=lambda u=enlace[1]: webbrowser.open(u))
        cascada("Enlaces útiles", enlaces)
        ayuda = tk.Menu(barra, tearoff=False)
        ayuda.add_command(label="Manual de usuario", command=self._manual)
        ayuda.add_command(label="Metodología de cálculo", command=self._metodologia)
        ayuda.add_separator()
        ayuda.add_command(label="Atajos de teclado", accelerator="F1 (mantener)", command=self._ver_atajos)
        ayuda.add_separator()
        ayuda.add_command(label="Buscar actualizaciones", command=lambda: self._buscar_version(manual=True))
        if actualizaciones.hay_anterior():
            ayuda.add_command(label="Volver a la versión anterior", command=self._volver_a_anterior)
        cascada("Ayuda", ayuda)
        self._luces_en_menu(barra)

    # ------------------------------------------------------------- armado
    def _construir(self) -> None:
        banda = tk.Frame(self, bg=P["cupula"])
        banda.pack(fill="x")
        try:
            self.logo = tk.PhotoImage(file=str(LOGO))          # 165 × 66, en su tamaño original: se ve nítido
            tk.Label(banda, image=self.logo, bg=P["cupula"]).pack(side="right", padx=(0, 24), pady=4)
        except tk.TclError:
            pass                                       # sin el logo, la banda queda solo con el título
        tk.Label(banda, text=TITULO, bg=P["cupula"], fg="#FFFFFF", font=self.f_titulo).pack(
            side="left", anchor="w", padx=22, pady=10)

        cuerpo = ttk.Frame(self, padding=(14, 12, 14, 12))
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(1, weight=1)
        cuerpo.rowconfigure(0, weight=1)
        self.modos = ttk.Notebook(cuerpo)
        self.modos.grid(row=0, column=0, sticky="nsw", padx=(0, 14))
        exterior, interior = self._desplazable(self.modos)
        self._panel_opciones(interior).pack(fill="both", expand=True)
        self.modos.add(exterior, text="Expedientes")
        exterior, interior = self._desplazable(self.modos)
        self._panel_tema(interior).pack(fill="both", expand=True)
        self.modos.add(exterior, text=MASA)
        exterior, interior = self._desplazable(self.modos)
        self._panel_seguimiento(interior).pack(fill="both", expand=True)
        self.modos.add(exterior, text="Seguimiento")
        exterior, interior = self._desplazable(self.modos)
        self._panel_sesion(interior).pack(fill="both", expand=True)
        self.modos.add(exterior, text="Sesión")
        exterior, interior = self._desplazable(self.modos)
        self._panel_asuntos(interior).pack(fill="both", expand=True)
        self.modos.add(exterior, text="Asuntos entrados")
        self._panel_resultados(cuerpo).grid(row=0, column=1, sticky="nsew")

    # ------------------------------------------------- luces de conexión
    SITIOS_LED = (("HSN", "Senado de la Nación", config.BASE),
                  ("HCDN", "Diputados de la Nación", "https://www.hcdn.gob.ar/"))
    SEGUNDOS_LED = 30            # cada cuánto se vuelve a comprobar

    def _luces_en_menu(self, barra) -> None:
        """Dos luces a la derecha de la barra de menú: verde si el sitio responde, roja si no."""
        fondo = P["papel"]
        self.leds: dict[str, Led] = {}
        self._estado_sitios: dict[str, bool | str] = {}
        fuente = tkfont.Font(family=self.f_chica.actual("family"), size=9)
        caja = tk.Frame(barra, bg=fondo)
        caja.pack(side="right", padx=(0, 12))
        for col, (sigla, _nombre, _url) in enumerate(self.SITIOS_LED):
            led = Led(fondo)
            self.leds[sigla] = led
            led.etiqueta = tk.Label(caja, image=led.imagen, bg=fondo, bd=0)
            led.etiqueta.grid(row=0, column=col * 2, padx=(0 if col == 0 else 14, 4))
            tk.Label(caja, text=sigla, bg=fondo, fg=P["tinta"], font=fuente, bd=0).grid(row=0, column=col * 2 + 1)
        self._ciclo_sitios()
        self._animar_luces()

    def _permitir_busqueda(self, usa_diputados: bool = True):
        """Mira las luces antes de arrancar una búsqueda. Devuelve None si no se puede (y explica por qué),
        True si se puede, y «sin_diputados» si se puede pero sin contrastar con la Cámara (el usuario lo aceptó)."""
        hsn, hcdn = self._estado_sitios.get("HSN"), self._estado_sitios.get("HCDN")
        if "sin_red" in (hsn, hcdn):
            self._lanzar_comprobacion()
            messagebox.showwarning("Sin conexión a internet", "Esta computadora no tiene conexión a internet, así "
                                   "que no se puede buscar nada. Revisá el wifi o el cable de red y probá de nuevo "
                                   "en unos segundos.")
            return None
        if hsn is False:
            self._lanzar_comprobacion()
            quien = "los sitios del Senado y de Diputados no responden" if hcdn is False else \
                "el sitio del Senado no responde"
            messagebox.showwarning("Sitio sin respuesta", f"Ahora mismo {quien}, y casi ningún informe se puede "
                                   "armar sin el Senado. Probá de nuevo en unos minutos; las luces de arriba a la "
                                   "derecha se ponen verdes cuando vuelven.")
            return None
        if hcdn is False and usa_diputados:
            self._lanzar_comprobacion()
            if not self._aviso_diputados_ya_aceptado and not self._preguntar_sin_diputados():
                return None
            self.var_estado.set("Diputados no responde: el informe se arma sin el contraste con esa Cámara.")
            return "sin_diputados"
        return True

    _aviso_diputados_ya_aceptado = False

    def _preguntar_sin_diputados(self) -> bool:
        """«Diputados no responde. ¿Seguir igual?», con una casilla para no volver a preguntar en esta sesión."""
        v = tk.Toplevel(self)
        v.title("Diputados no responde")
        v.transient(self)
        v.resizable(False, False)
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(20, 16, 20, 14))
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="El sitio de la Cámara de Diputados no responde: el contraste con Diputados no "
                              "estará disponible. El informe se arma con los datos del Senado y lo aclara en el "
                              "resumen.", style="Tarjeta.TLabel", wraplength=380, justify="left").pack(anchor="w")
        no_volver = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text="No volver a preguntar durante esta sesión", variable=no_volver,
                        style="Tarjeta.TCheckbutton").pack(anchor="w", pady=(12, 0))
        respuesta = {"seguir": False}

        def cerrar(seguir: bool) -> None:
            respuesta["seguir"] = seguir
            if seguir and no_volver.get():
                self._aviso_diputados_ya_aceptado = True
            v.destroy()

        botones = ttk.Frame(marco, style="Tarjeta.TFrame")
        botones.pack(anchor="e", pady=(14, 0))
        seguir = ttk.Button(botones, text="Seguir igual", command=lambda: cerrar(True))
        seguir.pack(side="left")
        ttk.Button(botones, text="Cancelar", command=lambda: cerrar(False)).pack(side="left", padx=(8, 0))
        v.bind("<Return>", lambda _e: cerrar(True))
        v.bind("<Escape>", lambda _e: cerrar(False))
        v.protocol("WM_DELETE_WINDOW", lambda: cerrar(False))
        seguir.focus_set()
        v.grab_set()
        self.wait_window(v)
        return respuesta["seguir"]

    def _ciclo_sitios(self) -> None:
        self._lanzar_comprobacion()
        self.after(self.SEGUNDOS_LED * 1000, self._ciclo_sitios)

    def _lanzar_comprobacion(self) -> None:
        """Pregunta en segundo plano si cada sitio responde y deja leerlo: una respuesta normal (o un aviso de
        «no encontrado») cuenta como en línea; sin respuesta, con error del servidor (5xx) o con un bloqueo
        (403, 429: por ejemplo la protección contra programas automáticos de Cloudflare) no, porque en ese caso
        el programa no puede leer nada aunque el sitio se abra en el navegador."""
        def hay_internet() -> bool:
            """¿Sale la computadora a internet? Se prueba contra servidores de DNS públicos, sin pedir ninguna
            página, para no confundir «sin wifi» con «el sitio del Senado o de Diputados está caído»."""
            for host, puerto in (("1.1.1.1", 443), ("8.8.8.8", 53)):
                try:
                    socket.create_connection((host, puerto), timeout=3).close()
                    return True
                except OSError:
                    continue
            return False

        def trabajo():
            internet = None
            for sigla, _nombre, url in self.SITIOS_LED:
                try:
                    r = requests.get(url, timeout=8, stream=True, headers={"User-Agent": "Mozilla/5.0"})
                    r.close()
                    self._estado_sitios[sigla] = sitio_disponible(r.status_code)
                except requests.RequestException:
                    if internet is None:
                        internet = hay_internet()
                    self._estado_sitios[sigla] = False if internet else "sin_red"
        threading.Thread(target=trabajo, daemon=True).start()

    def _animar_luces(self) -> None:
        for sigla, led in self.leds.items():
            led.poner(self._estado_sitios.get(sigla))
            if not (self.hilo and self.hilo.is_alive()):
                led.pulsar()
        self.after(90, self._animar_luces)

    def _desplazable(self, padre):
        """Marco con barra de desplazamiento vertical (para pantallas bajas)."""
        exterior = ttk.Frame(padre, style="Tarjeta.TFrame")
        lienzo = tk.Canvas(exterior, bg=P["papel"], highlightthickness=0, borderwidth=0)
        interior = ttk.Frame(lienzo, style="Tarjeta.TFrame")
        ventana = lienzo.create_window((0, 0), window=interior, anchor="nw")

        def ajustar(_e=None):
            # El ancho solo crece: si se achicara al aparecer la barra, el texto se reacomodaría y la barra
            # volvería a ocultarse, en un vaivén sin fin.
            ancho = max(lienzo.winfo_reqwidth() if lienzo.winfo_ismapped() else 0, interior.winfo_reqwidth())
            lienzo.configure(scrollregion=lienzo.bbox("all"), width=ancho)

        interior.bind("<Configure>", ajustar)
        lienzo.bind("<Configure>", lambda e: lienzo.itemconfigure(ventana, width=e.width))
        lienzo.pack(side="left", fill="both", expand=True)
        barra_automatica(exterior, lienzo)

        def rueda(evento):
            if interior.winfo_reqheight() <= lienzo.winfo_height():
                return
            arriba = getattr(evento, "num", 0) == 4 or getattr(evento, "delta", 0) > 0
            lienzo.yview_scroll(-1 if arriba else 1, "units")

        def activar(_e):
            for secuencia in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                lienzo.bind_all(secuencia, rueda)

        def desactivar(_e):
            for secuencia in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                lienzo.unbind_all(secuencia)

        exterior.bind("<Enter>", activar)
        exterior.bind("<Leave>", desactivar)
        return exterior, interior

    # ----------------------------------------------------- piezas de los paneles
    # Cada panel es una grilla de cuatro columnas: la primera lleva el rótulo del campo y las otras tres el
    # campo o varias opciones en el mismo renglón. Así entra en la pantalla sin barra de desplazamiento.
    def _rotulo(self, marco, texto: str, fila: int) -> None:
        ttk.Label(marco, text=texto, style="Rotulo.TLabel").grid(row=fila, column=0, sticky="nw", padx=(0, 10),
                                                                pady=(PAD_FILA + 3, 0))

    def _seccion(self, marco, texto: str, fila: int, arriba: int = 10) -> None:
        ttk.Label(marco, text=texto, style="Seccion.TLabel").grid(row=fila, column=0, columnspan=4, sticky="w",
                                                                 pady=(arriba, 2))

    def _explicacion(self, marco, texto: str, fila: int, columna: int = 0) -> ttk.Label:
        """Explicación a lo ancho del panel, debajo del campo (se reacomoda si cambia el ancho)."""
        etiqueta = ttk.Label(marco, text=texto, style="Ayuda.TLabel", justify="left", wraplength=ANCHO_PANEL)
        etiqueta.grid(row=fila, column=columna, columnspan=4 - columna, sticky="ew", pady=(2, 0))
        etiqueta.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(160, e.width - 2)))
        return etiqueta

    def _texto(self, marco, alto: int, ajuste: str = "word", fuente=None) -> tk.Text:
        return tk.Text(marco, height=alto, width=30, wrap=ajuste, font=fuente or self.f_normal, relief="flat",
                       bg=P["papel"], fg=P["tinta"], insertbackground=P["tinta"], highlightthickness=1,
                       highlightbackground=P["linea"], highlightcolor=P["cupula"], padx=8, pady=5, undo=True)

    def _casillas(self, marco, fila: int, opciones, columna: int = 1) -> ttk.Frame:
        """Varias casillas en un renglón: [(texto, variable), …]."""
        caja = ttk.Frame(marco, style="Tarjeta.TFrame")
        caja.grid(row=fila, column=columna, columnspan=4 - columna, sticky="w", pady=(PAD_FILA, 0))
        for texto, variable in opciones:
            ttk.Checkbutton(caja, text=texto, variable=variable, style="Tarjeta.TCheckbutton").pack(
                side="left", padx=(0, 12))
        return caja

    def _botones_generar(self, marco, fila: int, texto: str, comando, formatos: str | None = None, estimar=None):
        """El botón principal del panel: mientras se trabaja dice «Cancelar» y cancela.

        Con `formatos` («expedientes», «tema», «sesion»), debajo va un enlace con los formatos elegidos que abre
        Herramientas → Formatos de los informes."""
        boton = ttk.Button(marco, text=texto, style="Acento.TButton", command=comando)
        boton.grid(row=fila, column=0, columnspan=4, sticky="ew", pady=(14, 0))
        self._principales.append((boton, comando))
        if estimar is not None or formatos:
            # Debajo del botón, una sola columna: el enlace de formatos y, abajo, el tiempo estimado (sin amontonarse).
            pie = ttk.Frame(marco, style="Tarjeta.TFrame")
            pie.grid(row=fila + 1, column=0, columnspan=4, sticky="ew", pady=(4, 0))
            if formatos:
                enlace = ttk.Label(pie, textvariable=self.vars_resumen_formatos[formatos], style="Enlace.TLabel",
                                   cursor="hand2")
                enlace.pack(anchor="w")
                enlace.bind("<Button-1>", lambda _e: self._elegir_formatos())
            if estimar is not None:
                etiqueta = ttk.Label(pie, text="", style="Ayuda.TLabel")
                etiqueta.pack(anchor="w", pady=(2, 0))
                self._tiempos.append((boton, etiqueta, estimar))
        return boton

    def _mas_opciones(self, marco, fila: int, clave: str, titulo: str = "Más opciones") -> ttk.Frame:
        """Un «Más opciones ▸» que despliega lo que se usa de vez en cuando; recuerda si quedó abierto."""
        rotulo = tk.StringVar()
        caja = ttk.Frame(marco, style="Tarjeta.TFrame")
        caja.columnconfigure(1, weight=1)
        caja.columnconfigure(2, weight=1)
        caja.columnconfigure(3, weight=1)

        def mostrar(abierto: bool):
            self.cfg[clave] = abierto
            rotulo.set(("▾ " if abierto else "▸ ") + titulo)
            if abierto:
                caja.grid(row=fila + 1, column=0, columnspan=4, sticky="ew")
            else:
                caja.grid_remove()

        enlace = ttk.Label(marco, textvariable=rotulo, style="Enlace.TLabel", cursor="hand2")
        enlace.grid(row=fila, column=0, columnspan=4, sticky="w", pady=(PAD_FILA + 2, 0))
        enlace.bind("<Button-1>", lambda _e: mostrar(not self.cfg.get(clave, False)))
        mostrar(self.cfg.get(clave, False))
        return caja

    def _marco_panel(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre, style="Tarjeta.TFrame", padding=(16, 10, 16, 12))
        marco.columnconfigure(1, weight=1)
        marco.columnconfigure(2, weight=1)
        marco.columnconfigure(3, weight=1)
        return marco

    # ------------------------------------------------------------ paneles
    def _panel_opciones(self, padre) -> ttk.Frame:
        marco = self._marco_panel(padre)
        self._seccion(marco, "Expedientes u órdenes del día", 0, arriba=0)
        self.txt_expedientes = self._texto(marco, 3, ajuste="none")
        self.txt_expedientes.grid(row=1, column=0, columnspan=4, sticky="ew")
        self.txt_expedientes.bind("<Return>", self._enter_en_expedientes)
        Ayuda(self.txt_expedientes, "Uno por línea: S-1234/24, CD-14/24, PE-107/24, el enlace de la ficha o una orden "
                                    "del día, OD 413/26 (sus expedientes forman un único despacho).")
        self._explicacion(marco, "Uno por línea, p. ej. S-1234/24 u OD 413/26.", 2)

        self._rotulo(marco, "Buscar", 4)
        caja = self._casillas(marco, 4, [])
        ttk.Checkbutton(caja, text="Reuniones de comisión", variable=self.var_reuniones, style="Tarjeta.TCheckbutton",
                        command=self._sincronizar).pack(side="left", padx=(0, 12))
        self.chk_asesores = ttk.Checkbutton(caja, text="incluir las de asesores", variable=self.var_asesores,
                                            style="Tarjeta.TCheckbutton")
        self.chk_asesores.pack(side="left")
        self._casillas(marco, 5, [("Reuniones ya convocadas (agenda)", self.var_agenda),
                                  ("Sumario del proyecto (lee el PDF)", self.var_sumario)])
        self._casillas(marco, 6, [("Mensajes del Poder Ejecutivo (lee el PDF; el OCR es lento)", self.var_mensaje)])

        mas = self._mas_opciones(marco, 7, "expedientes_mas_opciones")
        self._rotulo(mas, "Tipo", 0)
        ttk.Combobox(mas, textvariable=self.var_tipo, values=OPCIONES_TIPO, state="readonly").grid(
            row=0, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(mas, "Comentario", 1)
        comentario = ttk.Entry(mas, textvariable=self.var_notas)
        comentario.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        Ayuda(comentario, "Opcional: un texto tuyo que se agrega al final del informe, en la sección «Notas» "
                          "(por ejemplo, una aclaración para quien lo recibe).")
        self.btn_generar = self._botones_generar(marco, 9, "Generar informe", self._generar, formatos="expedientes",
                                              estimar=self._est_expedientes)
        self._sincronizar()
        return marco

    TEMA = "Expedientes por tema"
    BUSQUEDAS_MASA = (TEMA,) + busqueda_masa.BUSQUEDAS
    TODOS_MB = "Todos"

    def _panel_tema(self, padre) -> ttk.Frame:
        """«Búsqueda en masa»: un selector arriba elige qué buscar. «Expedientes por tema» es la búsqueda de siempre;
        las otras listan reuniones de comisión, votaciones, sesiones u órdenes del día, con filtros y conteos."""
        exterior = self._marco_panel(padre)
        exterior.columnconfigure(0, weight=1)
        self._rotulo(exterior, "Qué buscar", 0)
        selector = self.combo_masa = ttk.Combobox(exterior, textvariable=self.var_masa, values=self.BUSQUEDAS_MASA,
                                                  state="readonly")
        selector.grid(row=0, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 6))
        marco = self._marco_panel(exterior)
        masa = self._marco_panel(exterior)
        for sub in (marco, masa):
            sub.configure(padding=0)
            sub.grid(row=1, column=0, columnspan=4, sticky="nsew")
        self._panel_masa(masa)
        self._panel_tema_interior(marco)

        def elegir(_e=None):
            en_tema = self.var_masa.get() == self.TEMA
            (masa if en_tema else marco).grid_remove()
            (marco if en_tema else masa).grid()
            if not en_tema:
                self._ajustar_masa(masa)

        selector.bind("<<ComboboxSelected>>", lambda _e: (self.var_mb_tipo.set(self.TODOS_MB), elegir()))
        elegir()
        return exterior

    def _panel_tema_interior(self, marco) -> None:
        self._rotulo(marco, "Eje", 0)
        self.combo_eje = ttk.Combobox(marco, textvariable=self.var_eje, state="readonly", width=20)
        self.combo_eje.grid(row=0, column=1, columnspan=2, sticky="ew", pady=(PAD_FILA, 0))
        self.combo_eje.bind("<<ComboboxSelected>>", self._eje_elegido)
        self._actualizar_combo_ejes()
        botones_eje = ttk.Frame(marco, style="Tarjeta.TFrame")
        botones_eje.grid(row=0, column=3, sticky="e", pady=(PAD_FILA, 0))
        ttk.Button(botones_eje, text="Guardar…", style="Chico.TButton", command=self._guardar_eje).pack(
            side="left", padx=(6, 0))
        ttk.Button(botones_eje, text="Borrar", style="Chico.TButton", command=self._borrar_eje).pack(
            side="left", padx=(4, 0))

        self._rotulo(marco, "Palabras", 1)
        palabras = self.campo_tema = ttk.Entry(marco, textvariable=self.var_palabras)
        palabras.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        Ayuda(palabras, "Separadas por coma. Se busca en el extracto el comienzo de cada palabra, sin importar tildes.")
        modos = ttk.Frame(marco, style="Tarjeta.TFrame")
        modos.grid(row=2, column=1, columnspan=3, sticky="w", pady=(2, 0))
        ttk.Radiobutton(modos, text="Que tenga alguna", value="alguna", variable=self.var_modo,
                        style="Tarjeta.TRadiobutton").pack(side="left")
        ttk.Radiobutton(modos, text="Que tenga todas", value="todas", variable=self.var_modo,
                        style="Tarjeta.TRadiobutton").pack(side="left", padx=(14, 0))
        self._rotulo(marco, "Excluir", 4)
        ttk.Entry(marco, textvariable=self.var_excluir).grid(row=4, column=1, columnspan=3, sticky="ew",
                                                             pady=(PAD_FILA, 0))

        self._rotulo(marco, "Años", 5)
        anios = ttk.Frame(marco, style="Tarjeta.TFrame")
        anios.grid(row=5, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        hoy = datetime.now().year
        ttk.Spinbox(anios, from_=1983, to=hoy, textvariable=self.var_desde, width=6).pack(side="left")
        ttk.Label(anios, text="a", style="Tarjeta.TLabel").pack(side="left", padx=6)
        ttk.Spinbox(anios, from_=1983, to=hoy, textvariable=self.var_hasta, width=6).pack(side="left")
        ttk.Label(anios, text="Origen", style="Rotulo.TLabel").pack(side="left", padx=(14, 6))
        ttk.Combobox(anios, textvariable=self.var_origen, values=OPCIONES_ORIGEN, state="readonly", width=12).pack(
            side="left", fill="x", expand=True)
        self._rotulo(marco, "Comisión", 6)
        ttk.Combobox(marco, textvariable=self.var_comision, state="readonly",
                     values=[CUALQUIER_COMISION] + list(self.comisiones_por_nombre)).grid(
            row=6, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(marco, "Autor / bloque", 7)
        firmas = ttk.Frame(marco, style="Tarjeta.TFrame")
        firmas.grid(row=7, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        firmas.columnconfigure(0, weight=3)
        firmas.columnconfigure(1, weight=2)
        self.combo_autor = ttk.Combobox(firmas, textvariable=self.var_autor, values=[CUALQUIER_AUTOR], width=14,
                                        postcommand=self._cargar_senadores)
        self.combo_autor.grid(row=0, column=0, sticky="ew")
        self.combo_bloque = ttk.Combobox(firmas, textvariable=self.var_bloque, values=[CUALQUIER_BLOQUE], width=10,
                                         state="readonly", postcommand=self._cargar_senadores)
        self.combo_bloque.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        firmantes = "Proyectos con su firma (autor o coautor). El bloque toma a sus integrantes actuales y tiene " \
                    "prioridad sobre el senador."
        Ayuda(self.combo_autor, firmantes)
        Ayuda(self.combo_bloque, firmantes)

        self._rotulo(marco, "Tipos", 10)
        tipos = ttk.Frame(marco, style="Tarjeta.TFrame")
        tipos.grid(row=10, column=1, columnspan=3, sticky="w", pady=(PAD_FILA, 0))
        for k, (codigo, nombre) in enumerate(TIPOS_TEMA):
            ttk.Checkbutton(tipos, text=nombre, variable=self.vars_tipos[codigo], style="Tarjeta.TCheckbutton").grid(
                row=k // 3, column=k % 3, sticky="w", padx=(0, 10))
        self._rotulo(marco, "Incluir", 11)
        self._casillas(marco, 11, [("Ficha", self.var_detallar), ("Reuniones (lento)", self.var_reuniones_tema),
                                   ("Informe completo", self.var_individuales),
                                   ("Sumario (lento)", self.var_sumario)])
        self.btn_generar_tema = self._botones_generar(marco, 14, "Generar informe temático", self._generar_tematico,
                                                      formatos="tema", estimar=self._est_tema)

    AYUDA_MASA = {
        busqueda_masa.REUNIONES: "Todas las reuniones de todas las comisiones (o de una) en el período, con las "
                                 "plenarias señaladas y las de asesores incluidas o no, aclarando cuál elegiste.",
        busqueda_masa.VOTACIONES: "Las actas de votación del recinto: en general, en particular, mociones, "
                                  "habilitaciones sobre tablas… con su resultado.",
        busqueda_masa.SESIONES: "Las sesiones del período con su tipo (ordinaria, especial, extraordinaria, "
                                "informativa…) y si tienen versión taquigráfica y diario de sesiones.",
        busqueda_masa.ORDENES: "El listado oficial de órdenes del día (dictámenes de comisión), por año, con los "
                               "expedientes que trata cada una. Filtra por año, número, palabra y tipo de proyecto.",
    }
    CAMPOS_MASA = {   # qué filas del panel usa cada búsqueda
        busqueda_masa.REUNIONES: {"fechas", "palabras", "tipo", "ambito", "comision", "expediente", "asesores",
                                  "juntar", "texto", "vt", "orden"},
        busqueda_masa.VOTACIONES: {"fechas", "palabras", "tipo", "resultado", "expediente", "vt", "orden"},
        busqueda_masa.SESIONES: {"fechas", "tipo", "vt", "orden"},
        busqueda_masa.ORDENES: {"fechas", "palabras", "numero", "tipo", "orden"},
    }
    FILAS_MASA = {"fechas": 1, "palabras": 2, "numero": 3, "tipo": 4, "ambito": 5, "comision": 6, "resultado": 7,
                  "expediente": 8, "asesores": 9, "juntar": 10, "texto": 11, "vt": 12, "orden": 13}

    def _tipos_masa(self, que: str) -> list[str]:
        if que == busqueda_masa.REUNIONES:
            return [self.TODOS_MB, *busqueda_masa.TIPOS_REUNION]
        if que == busqueda_masa.VOTACIONES:
            return [self.TODOS_MB, *busqueda_masa.TIPOS_VOTACION]
        if que == busqueda_masa.SESIONES:
            return [self.TODOS_MB, *busqueda_masa.TIPOS_SESION]
        return [self.TODOS_MB] + [f"{codigo} — {nombre}" for codigo, nombre in config.TIPOS.items()]

    def _panel_masa(self, marco) -> None:
        self.lbl_ayuda_masa = self._explicacion(marco, "", 0)
        self._rotulo(marco, "Período", 1)
        fechas = ttk.Frame(marco, style="Tarjeta.TFrame")
        fechas.grid(row=1, column=1, columnspan=3, sticky="w", pady=(PAD_FILA, 0))
        ttk.Entry(fechas, textvariable=self.var_mb_desde, width=11).pack(side="left")
        ttk.Label(fechas, text="a", style="Tarjeta.TLabel").pack(side="left", padx=6)
        hasta = ttk.Entry(fechas, textvariable=self.var_mb_hasta, width=11)
        hasta.pack(side="left")
        Ayuda(hasta, "dd/mm/aaaa. Por defecto, desde el 1 de enero hasta hoy. En órdenes del día cuenta solo el año.")
        self._rotulo(marco, "Palabras", 2)
        palabras = self.campo_masa = ttk.Entry(marco, textvariable=self.var_mb_palabras)
        palabras.grid(row=2, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        Ayuda(palabras, "En reuniones se buscan en el título, las comisiones y el texto de la nota (si se lee), sin "
                        "importar tildes ni mayúsculas; deben estar todas. En votaciones, en el título.")
        self._rotulo(marco, "Número", 3)
        ttk.Entry(marco, textvariable=self.var_mb_numero, width=10).grid(row=3, column=1, sticky="w",
                                                                         pady=(PAD_FILA, 0))
        self._rotulo(marco, "Tipo", 4)
        self.combo_mb_tipo = ttk.Combobox(marco, textvariable=self.var_mb_tipo, state="readonly")
        self.combo_mb_tipo.grid(row=4, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(marco, "Ámbito", 5)
        ttk.Combobox(marco, textvariable=self.var_mb_ambito, state="readonly",
                     values=[self.TODOS_MB, *busqueda_masa.AMBITOS]).grid(row=5, column=1, columnspan=3, sticky="ew",
                                                                          pady=(PAD_FILA, 0))
        self._rotulo(marco, "Comisión", 6)
        ttk.Combobox(marco, textvariable=self.var_mb_comision, state="readonly",
                     values=[CUALQUIER_COMISION] + list(self.comisiones_por_nombre)).grid(
            row=6, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(marco, "Resultado", 7)
        ttk.Combobox(marco, textvariable=self.var_mb_resultado, state="readonly",
                     values=[self.TODOS_MB, *busqueda_masa.RESULTADOS_VOTACION]).grid(
            row=7, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(marco, "Expediente", 8)
        exp = ttk.Entry(marco, textvariable=self.var_mb_expediente)
        exp.grid(row=8, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        Ayuda(exp, "Solo las que nombran este expediente, por ejemplo S-2239/24. En reuniones lo busca en el texto de "
                   "la nota (hace falta leer las notas).")
        casillas = [
            (9, "Incluir reuniones de asesores", self.var_mb_asesores,
             "Con la casilla marcada, las reuniones de asesores van en la lista con el tipo «Asesores»; el informe "
             "siempre aclara si se incluyeron o no."),
            (10, "Juntar las notas de una misma reunión", self.var_mb_juntar,
             "Una reunión suele tener varias notas (por ejemplo, la de la reunión y la de su dictamen, o la misma "
             "nota publicada dos veces). Marcada, una reunión es una versión taquigráfica distinta (hace falta leer el texto "
             "de cada nota); sin marcar, hay una fila por nota."),
            (11, "Leer el texto de cada nota (lento)", self.var_mb_texto,
             "Abre cada nota para traer lo que cuenta la reunión, los expedientes que nombra y los enlaces a la "
             "versión taquigráfica y al video, y para buscar en ese texto. Un año entero lleva unos minutos la "
             "primera vez; después es mucho más rápido."),
            (12, "Solo las que tienen versión taquigráfica", self.var_mb_vt, ""),
            (13, "Las más nuevas primero", self.var_mb_nuevas, "Sin marcar, de la más antigua a la más nueva."),
        ]
        for fila, texto_casilla, variable, ayuda in casillas:
            c = ttk.Checkbutton(marco, text=texto_casilla, variable=variable, style="Tarjeta.TCheckbutton")
            c.grid(row=fila, column=1, columnspan=3, sticky="w", pady=(PAD_FILA, 0))
            if ayuda:
                Ayuda(c, ayuda)
        self.btn_masa = self._botones_generar(marco, 14, "Buscar", self._buscar_masa, formatos="masa",
                                         estimar=self._est_masa)
        self._explicacion(marco, "Guarda el resultado y sus conteos en los formatos de arriba. Clic derecho en una fila: "
                                 "abrir la nota, la versión taquigráfica o el video, o leer el texto.", 16)
        # grid_slaves no devuelve lo que ya se ocultó: se guardan los controles de cada fila para poder mostrarlos de nuevo.
        self.controles_masa = {fila: marco.grid_slaves(row=fila) for fila in self.FILAS_MASA.values()}

    def _ajustar_masa(self, marco) -> None:
        """Muestra solo los controles que usa la búsqueda elegida y le pone sus tipos."""
        que = self.var_masa.get()
        usa = self.CAMPOS_MASA.get(que, set())
        for campo, fila in self.FILAS_MASA.items():
            for w in self.controles_masa[fila]:
                (w.grid if campo in usa else w.grid_remove)()
        self.lbl_ayuda_masa.configure(text=self.AYUDA_MASA.get(que, ""))
        valores = self._tipos_masa(que)
        self.combo_mb_tipo.configure(values=valores)
        if self.var_mb_tipo.get() not in valores:
            self.var_mb_tipo.set(self.TODOS_MB)

    def _panel_seguimiento(self, padre) -> ttk.Frame:
        marco = self._marco_panel(padre)
        self._rotulo(marco, "Grupo", 0)
        self.combo_grupo = ttk.Combobox(marco, textvariable=self.var_seg_grupo, state="readonly", width=16)
        self.combo_grupo.grid(row=0, column=1, columnspan=2, sticky="ew", pady=(PAD_FILA, 0))
        self.combo_grupo.bind("<<ComboboxSelected>>", lambda _e: self._llenar_seguimiento())
        menu_grupos = tk.Menu(self, tearoff=False)
        menu_grupos.add_command(label="Grupo nuevo…", command=self._nuevo_grupo)
        menu_grupos.add_command(label="Renombrar este grupo…", command=self._renombrar_grupo)
        menu_grupos.add_command(label="Borrar este grupo", command=self._borrar_grupo)
        ttk.Menubutton(marco, text="Grupos", menu=menu_grupos, style="Chico.TMenubutton").grid(
            row=0, column=3, sticky="e", padx=(6, 0), pady=(PAD_FILA, 0))

        contenedor = ttk.Frame(marco, style="Tarjeta.TFrame")
        contenedor.grid(row=1, column=0, columnspan=4, sticky="nsew", pady=(8, 0))
        # Solo se ordena (clic en el encabezado): la lista es corta y ya tiene sus grupos para recortarla.
        a = self.arbol_seguimiento = ArbolFiltrable(contenedor, filtro=False, conservar_orden=True,
                                                    columns=("marca", "exp", "situacion", "desde"),
                                                    show="headings", selectmode="browse", height=5)
        # Anchos mínimos: si el nombre o la situación no entran, aparece la barra horizontal.
        for clave, titulo, ancho in (("marca", MARCA_NO, 30), ("exp", "Expediente", 200),
                                     ("situacion", "Situación", 170), ("desde", "Desde", 92)):
            a.heading(clave, text=titulo, anchor="center" if clave == "marca" else "w")
            a.column(clave, width=ancho, minwidth=ancho, stretch=clave in ("exp", "situacion"),
                     anchor="center" if clave == "marca" else "w")
        a.heading("marca", command=self._elegir_todos)
        a.tag_configure("secundario", foreground=P["suave"])
        barra_horizontal_automatica(contenedor, a)
        a.pack(side="left", fill="both", expand=True)
        barra_automatica(contenedor, a)
        # El recuadro tiene alto fijo y toma el ancho del panel: si las columnas no entran, la tabla se desplaza
        # adentro (barra horizontal) en vez de ensanchar el panel.
        contenedor.configure(width=320, height=a.winfo_reqheight() + 18)
        contenedor.pack_propagate(False)
        a.bind("<Button-1>", self._clic_seguimiento)
        a.bind("<<TreeviewSelect>>", lambda _e: self._resumen_seguido())
        a.bind("<Control-a>", lambda _e: self._elegir_todos(True) or "break")
        a.bind("<space>", lambda _e: self._alternar_marca(a.focus()) or "break")
        a.bind("<Delete>", lambda _e: self._quitar_seguimiento())
        a.bind("<Double-1>", lambda _e: self._ficha_seguimiento())
        a.bind("<Button-3>", self._menu_seguimiento)

        acciones = ttk.Frame(marco, style="Tarjeta.TFrame")
        acciones.grid(row=2, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.menu_acciones = tk.Menu(self, tearoff=False,
                                     postcommand=lambda: self._llenar_menu_seguido(
                                         self.menu_acciones, bool(self._seguidos_elegidos())))
        ttk.Menubutton(acciones, text="Acciones", menu=self.menu_acciones, style="Chico.TMenubutton").pack(
            side="left", padx=(0, 4))
        menu_informes = tk.Menu(self, tearoff=False)
        menu_informes.add_command(label="Estado de la lista (Excel)", command=lambda: self._exportar_seguimiento("xlsx"))
        menu_informes.add_command(label="Estado de la lista (PDF)", command=lambda: self._exportar_seguimiento("pdf"))
        menu_informes.add_separator()
        menu_informes.add_command(label="Vencimientos", command=lambda: self._vista_seguimiento("vencimientos"))
        menu_informes.add_command(label="Agenda de la semana", command=lambda: self._vista_seguimiento("agenda"))
        ttk.Menubutton(acciones, text="Informes", menu=menu_informes, style="Chico.TMenubutton").pack(
            side="left", padx=(0, 4))
        self._explicacion(marco, "", 3).configure(textvariable=self.var_seg_info)

        self._seccion(marco, "Agregar expedientes", 4)
        self.menu_traer = tk.Menu(self, tearoff=False, postcommand=self._armar_menu_traer)
        ttk.Menubutton(marco, text="Traer de un tema", menu=self.menu_traer, style="Chico.TMenubutton").grid(
            row=4, column=3, sticky="e", pady=(10, 2))
        agregar = ttk.Frame(marco, style="Tarjeta.TFrame")
        agregar.grid(row=5, column=0, columnspan=4, sticky="ew")
        agregar.columnconfigure(0, weight=1)
        self.txt_seg_nuevos = self._texto(agregar, 1)
        self.txt_seg_nuevos.grid(row=0, column=0, sticky="ew")
        self.txt_seg_nuevos.bind("<Return>", lambda _e: self._agregar_seguimiento() or "break")
        Ayuda(self.txt_seg_nuevos, "Uno o varios, separados por coma (también órdenes del día, OD 413/26). Enter "
                                   "para agregar. Para ponerle un nombre: Acciones → Ponerle nombre…")
        ttk.Button(agregar, text="Agregar", command=self._agregar_seguimiento).grid(row=0, column=1, padx=(6, 0))

        self._rotulo(marco, "Al revisar", 8)
        self._casillas(marco, 8, [("Reuniones (lento)", self.var_seg_reuniones),
                                  ("Relacionados (lento)", self.var_seg_relacionados)])
        self.btn_revisar = self._botones_generar(marco, 10, "Revisar novedades", self._revisar_seguimiento,
                                          estimar=self._est_seguimiento)
        ttk.Label(marco, textvariable=self.var_seg_ultima, style="Revision.TLabel").grid(
            row=11, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.menu_seguido = tk.Menu(self, tearoff=False)
        self._llenar_seguimiento()
        return marco

    def _panel_asuntos(self, padre) -> ttk.Frame:
        marco = self._marco_panel(padre)
        self._rotulo(marco, "Desde", 0)
        campo_desde = ttk.Entry(marco, textvariable=self.var_ae_desde, width=12)
        campo_desde.grid(row=0, column=1, sticky="w", pady=(PAD_FILA, 0))
        Ayuda(campo_desde, "Fecha de Mesa de Entradas desde la que buscar (dd/mm/aaaa). Después solo se traen los "
                           "asuntos nuevos; si cambiás la fecha, la búsqueda empieza de nuevo.")
        self._explicacion(marco, "dd/mm/aaaa. Después, solo lo nuevo.", 1, columna=1)
        self._rotulo(marco, "Incluir", 2)
        caja = self._casillas(marco, 2, [("Los que aún no están en un DAE", self.var_ae_sin_dae),
                                         ("Oficiales Varios y Particulares", self.var_ae_ov_p)])
        sin_dae, ov_p = caja.winfo_children()
        Ayuda(sin_dae, "Lo que entró por Mesa de Entradas y aún no figura en un DAE (copias de cortesía y otros).")
        Ayuda(ov_p, "No salen en los DAE normales.")
        self._explicacion(marco, "Por defecto trae todo. Destildá para quedarte solo con los DAE.", 3, columna=1)
        self._seccion(marco, "Filtrar", 4)
        self._rotulo(marco, "Tipos", 5)
        tipos = ttk.Frame(marco, style="Tarjeta.TFrame")
        tipos.grid(row=5, column=1, columnspan=3, sticky="w", pady=(PAD_FILA, 0))
        for k, (codigo, nombre) in enumerate(TIPOS_TEMA):
            ttk.Checkbutton(tipos, text=nombre, variable=self.vars_ae_tipos[codigo],
                            style="Tarjeta.TCheckbutton").grid(row=k // 3, column=k % 3, sticky="w", padx=(0, 10))
        self._rotulo(marco, "Origen", 6)
        ttk.Combobox(marco, textvariable=self.var_ae_origen, values=OPCIONES_ORIGEN, state="readonly").grid(
            row=6, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        self._rotulo(marco, "Palabras", 7)
        palabras = self.campo_asuntos = ttk.Entry(marco, textvariable=self.var_ae_texto)
        palabras.grid(row=7, column=1, columnspan=3, sticky="ew", pady=(PAD_FILA, 0))
        Ayuda(palabras, "Busca en el extracto y en las comisiones del giro. Los filtros cambian la lista al "
                        "instante, sin volver a consultar el sitio.")
        self._explicacion(marco, "Filtra al instante, sin consultar el sitio.", 8, columna=1)
        acciones = ttk.Frame(marco, style="Tarjeta.TFrame")
        acciones.grid(row=9, column=0, columnspan=4, sticky="w", pady=(10, 0))
        ttk.Button(acciones, text="Sumar los elegidos al seguimiento", style="Chico.TButton",
                   command=lambda: self._accion_expediente("seguir")).pack(side="left")
        ttk.Button(acciones, text="Ver la última revisión", style="Chico.TButton",
                   command=self._ver_ultimos_asuntos).pack(side="left", padx=(6, 0))
        self._casillas(marco, 10, [("Generar un informe de los asuntos (Word, HTML y PDF)", self.var_ae_informe)],
                       columna=0)
        self.btn_asuntos = self._botones_generar(marco, 11, "Buscar asuntos nuevos", self._buscar_asuntos,
                                         estimar=self._est_asuntos)
        ttk.Label(marco, textvariable=self.var_ae_info, style="Revision.TLabel").grid(
            row=12, column=0, columnspan=4, sticky="w", pady=(6, 0))
        for variable in [self.var_ae_origen, self.var_ae_texto, *self.vars_ae_tipos.values()]:
            variable.trace_add("write", lambda *_: self._refiltrar_asuntos())
        self._estado_asuntos()
        return marco

    def _panel_sesion(self, padre) -> ttk.Frame:
        marco = self._marco_panel(padre)
        self._seccion(marco, "Plan de labor", 0, arriba=0)
        botones = ttk.Frame(marco, style="Tarjeta.TFrame")
        botones.grid(row=1, column=0, columnspan=4, sticky="w")
        ttk.Button(botones, text="Abrir archivo…", style="Chico.TButton", command=self._abrir_plan).pack(side="left")
        ttk.Button(botones, text="Buscar en el sitio", style="Chico.TButton",
                   command=self._buscar_planes).pack(side="left", padx=(6, 0))
        ttk.Button(botones, text="Ver los asuntos", style="Chico.TButton",
                   command=self._vista_previa_sesion).pack(side="left", padx=(6, 0))
        self.combo_planes = ttk.Combobox(marco, textvariable=self.var_ses_plan, state="disabled")
        self.combo_planes.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        self.combo_planes.bind("<<ComboboxSelected>>", self._elegir_plan_publicado)
        self._explicacion(marco, "O pegá el texto del plan (podés corregirlo antes de generar):", 3)
        self.txt_plan = self._texto(marco, 4, fuente=self.f_chica)
        self.txt_plan.grid(row=4, column=0, columnspan=4, sticky="ew")
        self._explicacion(marco, "", 5).configure(textvariable=self.var_ses_fuente)

        self._rotulo(marco, "Buscar", 6)
        self._casillas(marco, 6, [("Reuniones de comisión (lento)", self.var_ses_reuniones),
                                  ("Relacionados (lento)", self.var_ses_relacionados)])
        self._casillas(marco, 7, [("Versión taquigráfica (si la sesión ya se hizo)", self.var_ses_taquigrafica),
                                  ("Sumario de cada proyecto (lento)", self.var_sumario)])
        self.btn_generar_ses = self._botones_generar(marco, 9, "Generar informe de sesión", self._generar_sesion,
                                                     formatos="sesion", estimar=self._est_sesion)
        votos = self._mas_opciones(marco, 11, "mas_votos", "Votaciones de la sesión")
        self._explicacion(votos, "Cómo votó cada grupo de senadores (oficialismo y oposición, bloque y provincia) en "
                                 "las votaciones nominales. Usa la fecha del plan; la sesión ya tiene que haberse hecho.", 0)
        ttk.Button(votos, text="Oficialismo y oposición…", style="Chico.TButton",
                   command=self._definir_alineamientos).grid(row=1, column=0, columnspan=2, sticky="w",
                                                              pady=(PAD_FILA + 2, 0))
        self._casillas(votos, 2, [("Incluir las votaciones artículo por artículo", self.var_votos_particulares)],
                       columna=0)
        self.btn_generar_votos = self._botones_generar(votos, 3, "Generar informe de votaciones",
                                                       self._generar_votos, estimar=self._est_votos)
        return marco

    def _panel_resultados(self, padre) -> ttk.Frame:
        marco = ttk.Frame(padre)
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(2, weight=1)

        estado = ttk.Frame(marco)
        estado.grid(row=0, column=0, sticky="ew")
        estado.columnconfigure(0, weight=1)
        ttk.Label(estado, textvariable=self.var_estado, style="Estado.TLabel").grid(row=0, column=0, sticky="w")
        self.combo_resultado = ttk.Combobox(estado, textvariable=self.var_resultado, state="disabled", width=26)
        self.combo_resultado.grid(row=0, column=1, sticky="e")
        self.combo_resultado.bind("<<ComboboxSelected>>", self._elegir_resultado)
        Ayuda(self.combo_resultado, "Los informes de esta sesión: elegí uno para volver a verlo.")
        ttk.Label(estado, textvariable=self.var_tiempo, style="Estado.TLabel").grid(row=0, column=2, sticky="e",
                                                                                   padx=(10, 0))
        # Número y situación del expediente, siempre a la vista aunque se baje en el resumen.
        self.lbl_cabecera = tk.Label(estado, textvariable=self.var_cabecera, bg=P["piedra"], fg=P["cupula_oscura"],
                                     font=self.f_situacion, anchor="w", justify="left")
        self.lbl_cabecera.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        self.lbl_cabecera.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(200, e.width - 4)))
        self.lbl_cabecera.grid_remove()
        self.barra = ttk.Progressbar(marco, mode="determinate", style="Horizontal.TProgressbar")
        self.barra.grid(row=1, column=0, sticky="ew", pady=(8, 2))
        self.barra.grid_remove()                     # solo se ve mientras se trabaja
        marco.rowconfigure(1, minsize=12)

        self.pestanias = ttk.Notebook(marco)
        self.pestanias.grid(row=2, column=0, sticky="nsew")
        self.txt_resumen = self._texto_solo_lectura(self.pestanias)
        self.pestanias.add(self.txt_resumen.master, text="Resumen")
        self.arbol_expedientes = self._arbol(
            self.pestanias, [("marca", MARCA_NO, 30), ("exp", "Expediente", 120), ("tipo", "Tipo", 56),
                             ("etapa", "Situación", 210), ("giro", "Giro", 200), ("extracto", "Extracto", 300)],
            ayuda="☐ marca varios; el ☐ del encabezado, todos. Doble clic: abre la ficha. "
                  "Clic derecho: más acciones.",
            seleccion="extended")
        self._marcados_exp: set[str] = set()
        # Ancho y estiramiento original de las columnas de texto (asuntos entrados angosta la de «Situación»).
        self._cols_cortas: dict[str, tuple[int, bool]] = {
            c: (int(self.arbol_expedientes.column(c, "width")), bool(int(self.arbol_expedientes.column(c, "stretch"))))
            for c in self.COLUMNAS_LARGAS}
        self._ancla_exp = ""
        a = self.arbol_expedientes
        a._al_cambiar = self._pintar_marcas_exp          # al filtrar, las filas que vuelven repintan su casilla
        a.column("marca", width=30, minwidth=30, stretch=False, anchor="center")
        a.heading("marca", anchor="center", command=self._marcar_todos_exp)
        a.bind("<Button-1>", self._clic_expedientes)
        a.bind("<space>", lambda _e: self._alternar_marca_exp(a.focus()) or "break")
        a.bind("<Control-a>", lambda _e: self._marcar_todos_exp(True) or "break")
        self.pestanias.add(self.arbol_expedientes.master, text="Expedientes", state="hidden")
        self.arbol_reuniones = self._arbol(
            self.pestanias, [("fecha", "Fecha", 92), ("reunion", "Reunión", 300), ("tipo", "Tipo", 84),
                             ("docs", "Documentos", 120)],
            ayuda="Doble clic: abre la nota de la reunión. Clic derecho: versión taquigráfica, video o copiar enlace.")
        self.pestanias.add(self.arbol_reuniones.master, text="Reuniones")
        self.arbol_tramite = self._arbol(
            self.pestanias, [("detalle", "Detalle", 300), ("fecha", "Fecha", 100), ("estado", "Estado / egreso", 200)],
            con_arbol=True, ayuda="Doble clic en una orden del día, votación o convocatoria: la abre en el navegador.")
        self.pestanias.add(self.arbol_tramite.master, text="Trámite")
        self.txt_registro = self._texto_solo_lectura(self.pestanias, fuente=self.f_chica)
        self.pestanias.add(self.txt_registro.master, text="Registro")
        self._preparar_resumen()
        self._mostrar_bienvenida()
        self.menu_resumen = tk.Menu(self, tearoff=False)
        self.txt_resumen.bind("<Button-3>", self._menu_del_resumen)

        acciones = ttk.Frame(marco)
        acciones.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.lbl_abrir = ttk.Label(acciones, text="Abrir:")
        self.lbl_abrir.grid(row=0, column=0, padx=(0, 8))
        self.btn_word = ttk.Button(acciones, text="Word", command=lambda: self._abrir("docx"), state="disabled",
                                   style="Barra.TButton")
        self.btn_html = ttk.Button(acciones, text="HTML", command=lambda: self._abrir("html"), state="disabled",
                                   style="Barra.TButton")
        self.btn_excel = ttk.Button(acciones, text="Excel", command=lambda: self._abrir("xlsx"), state="disabled",
                                    style="Barra.TButton")
        self.btn_pdf = ttk.Button(acciones, text="PDF", command=lambda: self._abrir("pdf"), state="disabled",
                                  style="Barra.TButton")
        self.btn_ficha = ttk.Button(acciones, text="Ver ficha", command=self._ver_ficha, state="disabled",
                                    style="Barra.TButton")
        self.btn_copiar = ttk.Button(acciones, text="Copiar resumen", command=self._copiar, state="disabled",
                                     style="Barra.TButton")
        for i, b in enumerate((self.btn_word, self.btn_html, self.btn_excel, self.btn_pdf, self.btn_ficha,
                               self.btn_copiar), 1):
            b.grid(row=0, column=i, padx=(0, 6))
        ttk.Button(acciones, text="Carpeta", command=self._abrir_carpeta, style="Barra.TButton").grid(row=0, column=8, sticky="e")
        acciones.columnconfigure(7, weight=1)

        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Abrir la nota de la reunión", command=lambda: self._abrir_reunion("nota"))
        menu.add_command(label="Abrir versión taquigráfica", command=lambda: self._abrir_reunion("vt"))
        menu.add_command(label="Abrir video", command=lambda: self._abrir_reunion("video"))
        menu.add_separator()
        menu.add_command(label="Copiar enlace de la nota", command=lambda: self._abrir_reunion("copiar"))
        self.menu_reunion = menu
        self.arbol_reuniones.bind("<Double-1>", lambda _e: self._abrir_reunion("nota"))
        self.arbol_reuniones.bind("<Button-3>", self._menu_contextual)
        self.arbol_tramite.bind("<Double-1>", self._abrir_tramite)
        menu_exp = tk.Menu(self, tearoff=False)
        menu_exp.add_command(label="Ver la ficha en el sitio", command=lambda: self._accion_expediente("ficha"))
        menu_exp.add_command(label="Generar el informe completo de este expediente",
                             command=lambda: self._accion_expediente("informe"))
        menu_exp.add_command(label="Agregar los elegidos a la lista de seguimiento",
                             command=lambda: self._accion_expediente("seguir"))
        menu_exp.add_separator()
        menu_exp.add_command(label="Copiar el número", command=lambda: self._accion_expediente("copiar"))
        self.menu_expediente = menu_exp
        self.arbol_expedientes.bind("<Double-1>", lambda _e: self._accion_expediente("ficha"))
        self.arbol_expedientes.bind("<Button-3>", self._menu_expedientes)
        return marco

    def _texto_solo_lectura(self, padre, fuente=None) -> tk.Text:
        contenedor = ttk.Frame(padre, style="Tarjeta.TFrame")
        texto = tk.Text(contenedor, wrap="word", relief="flat", bg=P["papel"], fg=P["tinta"],
                        font=fuente or self.f_normal, padx=18, pady=14, cursor="arrow", highlightthickness=0,
                        spacing1=1, spacing3=2)
        texto.configure(state="disabled")
        texto.pack(side="left", fill="both", expand=True)
        barra_automatica(contenedor, texto)
        return texto

    def _arbol(self, padre, columnas, con_arbol=False, ayuda: str = "", seleccion: str = "browse") -> ttk.Treeview:
        contenedor = ttk.Frame(padre, style="Tarjeta.TFrame")
        if ayuda:
            ttk.Label(contenedor, text=ayuda, style="Ayuda.TLabel", padding=(10, 6)).pack(side="bottom", anchor="w")
        clase = ttk.Treeview if con_arbol else ArbolFiltrable       # las listas planas se ordenan y filtran
        arbol = clase(contenedor, columns=[c[0] for c in columnas],
                      show="tree headings" if con_arbol else "headings", selectmode=seleccion)
        if con_arbol:
            arbol.column("#0", width=24, stretch=False)
        for clave, titulo, ancho in columnas:
            arbol.heading(clave, text=titulo, anchor="w")
            arbol.column(clave, width=ancho, minwidth=44, anchor="w",
                         stretch=clave in ("reunion", "detalle", "extracto"))
        arbol.tag_configure("grupo", font=self.f_negrita)
        arbol.tag_configure("secundario", foreground=P["suave"])
        arbol.pack(side="left", fill="both", expand=True)
        barra_automatica(contenedor, arbol)
        return arbol

    COLUMNAS_LARGAS = ("etapa", "giro", "extracto")

    def _ajustar_columnas(self, arbol: ttk.Treeview, columnas=COLUMNAS_LARGAS) -> None:
        """Devuelve las columnas de texto a su ancho original (el texto que no entra queda recortado)."""
        for col in columnas:
            ancho, estira = self._cols_cortas[col]
            arbol.column(col, width=ancho, minwidth=44, stretch=estira)

    def _preparar_resumen(self) -> None:
        t = self.txt_resumen
        t.tag_configure("numero", font=self.f_numero, spacing3=2)
        t.tag_configure("suave", foreground=P["suave"])
        t.tag_configure("extracto", font=self.f_extracto, spacing3=8, lmargin1=0)
        t.tag_configure("rotulo", font=self.f_negrita, spacing1=12, spacing3=4)
        t.tag_configure("situacion", font=self.f_situacion, foreground=P["cupula_oscura"], spacing3=4)
        t.tag_configure("situacion_ambar", font=self.f_situacion, foreground=P["ambar"], spacing3=4)
        t.tag_configure("situacion_lacre", font=self.f_situacion, foreground=P["lacre"], spacing3=4)
        t.tag_configure("vineta", lmargin1=12, lmargin2=26)
        t.tag_configure("etiqueta", foreground=P["suave"])
        t.tag_configure("enlace", foreground=P["cupula_oscura"], underline=True)
        t.tag_bind("enlace", "<Enter>", lambda _e: t.configure(cursor="hand2"))
        t.tag_bind("enlace", "<Leave>", lambda _e: t.configure(cursor="arrow"))

    def _mostrar_bienvenida(self) -> None:
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", "Cómo usarlo\n", "rotulo")
        pasos = [
            "Escribí el número de expediente a la izquierda (uno por línea si son varios).",
            "Elegí qué buscar y en qué formato guardar el informe.",
            "Presioná «Generar informe». La búsqueda de reuniones puede tardar un minuto: "
            "el programa abre cada reunión publicada por las comisiones del giro.",
            "Cuando termine, el resumen aparece aquí y podés abrir el Word o el HTML.",
        ]
        for i, p in enumerate(pasos, 1):
            t.insert("end", f"{i}. {p}\n", "vineta")
        t.configure(state="disabled")

    # ----------------------------------------------------------- acciones
    def _sincronizar(self) -> None:
        self.chk_asesores.state(["!disabled"] if self.var_reuniones.get() else ["disabled"])

    def _enter_en_expedientes(self, evento):
        if evento.state & 0x4:      # Ctrl+Enter genera
            self._generar()
            return "break"
        return None

    def _elegir_carpeta(self) -> None:
        carpeta = filedialog.askdirectory(initialdir=self.var_carpeta.get() or str(Path.home()),
                                          title="Carpeta donde guardar los informes")
        if carpeta:
            self.var_carpeta.set(carpeta)

    def _opciones(self) -> Opciones:
        tipo = self.var_tipo.get()
        formatos = tuple(f for f, v in (("docx", self.var_docx), ("html", self.var_html), ("pdf", self.var_pdf))
                         if v.get())
        return Opciones(
            tipo=None if tipo == TIPO_AUTOMATICO else tipo.split(" ")[0],
            buscar_reuniones=self.var_reuniones.get(),
            incluir_asesores=self.var_asesores.get(),
            buscar_agenda=self.var_agenda.get(),
            incluir_sumario=self.var_sumario.get(),
            leer_mensaje=self.var_mensaje.get(),
            formatos=formatos,
            carpeta_salida=self._carpeta("expedientes"),
            notas_usuario=self.var_notas.get().strip(),
        )

    def _generar(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        textos = separar_lote(self.txt_expedientes.get("1.0", "end"))
        if not textos:
            messagebox.showinfo("Falta el expediente", "Escribí al menos un número de expediente o de orden del día, "
                                                       "por ejemplo S-1234/24 u OD 413/26.")
            self.txt_expedientes.focus_set()
            return
        opciones = self._opciones()
        errores = []
        for t in textos:
            if parsear_od(t):
                continue
            try:
                parsear(t, opciones.tipo)
            except ErrorIdentificador as e:
                errores.append(str(e))
        if errores:
            messagebox.showwarning("Revisá los números", "\n\n".join(errores))
            return
        if not opciones.formatos:
            messagebox.showinfo("Elegí un formato", "Marcá Word, HTML o ambos para guardar el informe.")
            return
        permiso = self._permitir_busqueda(usa_diputados=opciones.contrastar_diputados)
        if permiso is None:
            return
        if permiso == "sin_diputados":
            opciones.contrastar_diputados, opciones.diputados_no_disponible = False, True
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Nueva consulta: {', '.join(textos)}")
        self._ocupado(True)
        self.hilo = threading.Thread(target=self._trabajo, args=(textos, opciones), daemon=True)
        self.hilo.start()

    def _nuevo_cliente(self) -> Cliente:
        diagnostico = None
        if self.var_diagnostico.get():
            diagnostico = config.carpeta_app() / "diagnostico" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
        return Cliente(carpeta_cache=config.carpeta_app() / "cache", usar_cache=self.var_cache.get(),
                       cancelar=self.cancelar, carpeta_diagnostico=diagnostico)

    # -------------------------------------------- tiempo estimado y cuenta regresiva
    def _est_expedientes(self) -> float:
        n = len(separar_lote(self.txt_expedientes.get("1.0", "end")))
        return estimacion.expedientes(n, self.var_reuniones.get(), self.var_asesores.get(), self.var_agenda.get(),
                                      self.var_sumario.get(), self.var_mensaje.get())

    def _est_tema(self) -> float:
        try:
            anios = int(self.var_hasta.get()) - int(self.var_desde.get()) + 1
        except ValueError:
            anios = 1
        return estimacion.tema(anios, len(separar_palabras(self.var_palabras.get())), self.var_reuniones_tema.get(),
                               self.var_individuales.get(), self.var_sumario.get(), self.var_detallar.get())

    def _est_masa(self) -> float:
        que = {busqueda_masa.REUNIONES: "reuniones", busqueda_masa.VOTACIONES: "votaciones",
               busqueda_masa.SESIONES: "sesiones"}.get(self.var_masa.get(), "ordenes")
        desde, hasta = parsear_fecha(self.var_mb_desde.get()), parsear_fecha(self.var_mb_hasta.get())
        meses = ((hasta.year - desde.year) * 12 + hasta.month - desde.month + 1) if desde and hasta else 12
        return estimacion.masa(que, meses, self.var_mb_texto.get())

    def _est_seguimiento(self) -> float:
        n = len(self.lista_seguimiento.del_grupo(self._grupo_elegido()))
        return estimacion.seguimiento(n, self.var_seg_reuniones.get(), self.var_seg_relacionados.get())

    def _est_sesion(self) -> float:
        texto = self.txt_plan.get("1.0", "end")
        asuntos = min(60, len(re.findall(r"\b(?:OD|S|CD|PE)\s*-?\s*\d+", texto))) if texto.strip() else 10
        return estimacion.sesion(asuntos, self.var_ses_reuniones.get(), self.var_ses_relacionados.get(),
                                 self.var_ses_taquigrafica.get(), self.var_sumario.get())

    def _est_asuntos(self) -> float:
        return estimacion.asuntos(self.var_ae_sin_dae.get(), self.var_ae_ov_p.get())

    def _est_votos(self) -> float:
        return 45.0 + (60.0 if self.var_votos_particulares.get() else 0.0)

    def _refrescar_tiempos(self) -> None:
        """«Tiempo estimado: ~2 min» bajo el botón principal del modo que se ve; cambia al tildar o destildar."""
        ocupado = bool(self.hilo and self.hilo.is_alive())
        for boton, etiqueta, estimar in self._tiempos:
            texto = ""
            if not ocupado and boton.winfo_viewable():
                try:
                    texto = "Tiempo estimado " + estimacion.reloj(estimar(), 5)
                except Exception:  # noqa: BLE001 - un campo a medio escribir no debe romper la ventana
                    texto = ""
            if str(etiqueta.cget("text")) != texto:
                etiqueta.configure(text=texto)
        self.after(1500, self._refrescar_tiempos)

    def _arrancar_cuenta_regresiva(self) -> None:
        arrancada = self._t0 is not None
        self._est_activo = 60.0
        for boton, _etiqueta, estimar in self._tiempos:
            if boton.winfo_viewable():
                try:
                    self._est_activo = float(estimar())
                except Exception:  # noqa: BLE001
                    pass
                break
        self._t0 = time.monotonic()
        self._avance = (0, 0)
        self._falta_mostrada = None
        if not arrancada:
            self.after(0, self._tic_tiempo)

    def _tic_tiempo(self) -> None:
        if self._t0 is None:
            return
        pasado = time.monotonic() - self._t0
        falta = estimacion.restante(self._est_activo, pasado, *self._avance)
        previo = self._falta_mostrada
        # Baja de a un segundo; solo salta si el avance real corrige la estimación por más de unos segundos.
        mostrada = previo - 1 if previo is not None and abs(falta - (previo - 1)) <= 4 else falta
        self._falta_mostrada = max(0.0, mostrada)
        if pasado >= self._est_activo and falta < 5:
            self.var_tiempo.set("Terminando…")
        else:
            self.var_tiempo.set(estimacion.reloj(self._falta_mostrada))
        self.after(1000, self._tic_tiempo)

    # ---------------------------------------------- cabecera fija del resultado
    NIVELES_FINALES = ("sancionado", "caducado", "archivado", "rechazado", "vetado")

    def _poner_cabecera(self, r) -> None:
        """Sobre el resumen de un expediente: su número y su situación, que no se van al desplazar el texto."""
        s, f = getattr(r, "situacion", None), getattr(r, "ficha", None)
        if s is None or f is None or not hasattr(s, "titulo") or isinstance(r, ResultadoTematico):
            self.lbl_cabecera.grid_remove()
            return
        color = COLOR_NIVEL.get(s.nivel)
        texto = f"{f.id.corto}   {s.titulo}"
        c = getattr(s, "caducidad", None)
        if c and c.fecha and s.nivel not in self.NIVELES_FINALES and 0 <= (c.fecha - date.today()).days <= 60:
            texto += f"   ·   caduca el {fmt_fecha(c.fecha)}"
        self.lbl_cabecera.configure(fg=P[color] if color else P["cupula_oscura"])
        self.var_cabecera.set(texto)
        self.lbl_cabecera.grid()

    # ---------------------------------------------------- calendario de comisiones
    MINUTOS_CALENDARIO = 10

    def _abrir_calendario(self) -> None:
        """F7: reuniones de comisión ya convocadas, por semana. Una ventana aparte, que no se mete en los modos."""
        if self._cal_ventana is not None and self._cal_ventana.winfo_exists():
            self._cal_ventana.deiconify()
            self._cal_ventana.lift()
            self._cal_ventana.focus_force()
            return
        v = self._cal_ventana = tk.Toplevel(self)
        v.title("Calendario de comisiones")
        v.geometry("960x560")
        v.minsize(720, 380)
        v.configure(bg=P["papel"])
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(14, 10, 14, 8))
        marco.pack(fill="both", expand=True)
        barra = ttk.Frame(marco, style="Tarjeta.TFrame")
        barra.pack(fill="x")
        ttk.Button(barra, text="◀", width=3, style="Chico.TButton", command=lambda: self._cal_mover(-7)).pack(side="left")
        ttk.Button(barra, text="Hoy", style="Chico.TButton", command=self._cal_hoy).pack(side="left", padx=4)
        ttk.Button(barra, text="▶", width=3, style="Chico.TButton", command=lambda: self._cal_mover(7)).pack(side="left")
        self._cal_titulo = tk.StringVar()
        ttk.Label(barra, textvariable=self._cal_titulo, style="Seccion.TLabel").pack(side="left", padx=14)
        ttk.Button(barra, text="Actualizar", style="Chico.TButton",
                   command=lambda: self._cargar_calendario(True)).pack(side="right")
        filtros = ttk.Frame(marco, style="Tarjeta.TFrame")
        filtros.pack(fill="x", pady=(8, 6))
        ttk.Label(filtros, text="Comisión", style="Rotulo.TLabel").pack(side="left", padx=(0, 6))
        self._cal_comision = tk.StringVar(value=CUALQUIER_COMISION)
        combo = ttk.Combobox(filtros, textvariable=self._cal_comision, state="readonly", width=42,
                             values=[CUALQUIER_COMISION] + list(self.comisiones_por_nombre))
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _e: self._pintar_calendario())
        self._cal_solo = tk.BooleanVar(value=False)
        ttk.Checkbutton(filtros, text="Solo las de mi seguimiento", variable=self._cal_solo,
                        style="Tarjeta.TCheckbutton", command=self._pintar_calendario).pack(side="left", padx=14)
        busqueda = ttk.Frame(marco, style="Tarjeta.TFrame")
        busqueda.pack(fill="x", pady=(0, 6))
        ttk.Label(busqueda, text="Buscar en los temarios", style="Rotulo.TLabel").pack(side="left", padx=(0, 6))
        self._cal_buscar = tk.StringVar()
        caja = ttk.Entry(busqueda, textvariable=self._cal_buscar, width=34)
        caja.pack(side="left")
        ttk.Label(busqueda, text="un expediente (S-478/26) o una palabra; busca en todas las semanas",
                  style="Ayuda.TLabel").pack(side="left", padx=10)
        self._cal_buscar.trace_add("write", lambda *_a: self._cal_buscar_pendiente())
        caja.bind("<Escape>", lambda _e: (self._cal_buscar.set(""), "break")[1] if self._cal_buscar.get() else None)
        cuerpo = ttk.Frame(marco, style="Tarjeta.TFrame")
        cuerpo.pack(fill="both", expand=True)
        arbol = self._cal_arbol = ttk.Treeview(cuerpo, columns=("hora", "comision", "lugar", "exps"),
                                               show="tree headings", selectmode="browse")
        arbol.heading("#0", text="")
        arbol.column("#0", width=30, stretch=False)
        for clave, titulo, ancho, estira in (("hora", "Hora", 70, False), ("comision", "Comisión", 380, True),
                                             ("lugar", "Lugar", 200, False), ("exps", "Expedientes", 190, False)):
            arbol.heading(clave, text=titulo, anchor="w")
            arbol.column(clave, width=ancho, minwidth=50, anchor="w", stretch=estira)
        arbol.tag_configure("dia", font=self.f_negrita, background=P["cupula_tenue"])
        arbol.tag_configure("seguido", foreground=P["cupula_oscura"], font=self.f_negrita)
        arbol.tag_configure("asesores", foreground=P["suave"])
        arbol.pack(side="left", fill="both", expand=True)
        barra_automatica(cuerpo, arbol)
        self._cal_info = tk.StringVar()
        ttk.Label(marco, textvariable=self._cal_info, style="Ayuda.TLabel").pack(anchor="w", pady=(6, 0))
        arbol.bind("<Double-1>", self._cal_abrir)
        arbol.bind("<Return>", self._cal_abrir)
        arbol.bind("<Button-3>", self._cal_menu)
        self._cal_menu_w = tk.Menu(v, tearoff=False)
        v.bind("<Control-f>", lambda _e: caja.focus_set() or "break")
        v.bind("<Escape>", lambda _e: v.destroy())
        v.bind("<Control-Left>", lambda _e: self._cal_mover(-7))
        v.bind("<Control-Right>", lambda _e: self._cal_mover(7))
        v.bind("<Home>", lambda _e: self._cal_hoy())
        v.bind("<F5>", lambda _e: self._cargar_calendario(True))
        self._cal_filas: dict[str, calendario.ReunionAgenda] = {}
        self._cal_lunes = calendario.lunes_de(date.today())
        self._cargar_calendario(False)

    def _cal_mover(self, dias: int) -> None:
        self._cal_lunes += timedelta(days=dias)
        self._pintar_calendario()

    def _cal_hoy(self) -> None:
        self._cal_lunes = calendario.lunes_de(date.today())
        self._pintar_calendario()

    def _cargar_calendario(self, forzar: bool) -> None:
        if self._cal_cargando:
            return
        cache = self._cal_cache
        if cache and not forzar and time.monotonic() - cache[0] < self.MINUTOS_CALENDARIO * 60:
            self._pintar_calendario()
            return
        if self._permitir_busqueda(usa_diputados=False) is None:
            self._cal_info.set("No se pudo leer: el sitio del Senado no responde.")
            return
        self._cal_cargando = True
        self._cal_info.set("Leyendo las agendas de las comisiones…")

        def trabajo():
            try:
                cliente = Cliente(carpeta_cache=config.carpeta_app() / "cache", usar_cache=self.var_cache.get(),
                                  cancelar=threading.Event())

                def avisar(evento, mensaje="", **datos):
                    if evento == "progreso":
                        self.cola.put(("cal_progreso", "", datos))
                reuniones, fallidas = calendario.cargar(cliente, avisar=avisar)
                self.cola.put(("calendario", "", {"reuniones": reuniones, "fallidas": fallidas}))
            except Exception as e:  # noqa: BLE001 - se muestra en la ventana
                self.cola.put(("calendario", "", {"error": f"No se pudo leer el calendario: {mensaje_de_error(e)}"}))
        threading.Thread(target=trabajo, daemon=True).start()

    def _cal_buscar_pendiente(self) -> None:
        """Repinta al dejar de escribir (no en cada tecla)."""
        if getattr(self, "_cal_espera", None):
            self.after_cancel(self._cal_espera)
        self._cal_espera = self.after(250, self._pintar_calendario)

    def _pintar_calendario(self) -> None:
        v = self._cal_ventana
        if v is None or not v.winfo_exists() or not self._cal_cache:
            return
        _momento, reuniones, fallidas = self._cal_cache
        comision = "" if self._cal_comision.get() == CUALQUIER_COMISION else self._cal_comision.get()
        seguidos = {s.expediente for s in self.lista_seguimiento.seguidos}
        consulta = self._cal_buscar.get().strip()
        a = self._cal_arbol
        a.delete(*a.get_children())
        self._cal_filas = {}
        hoy = date.today()
        if consulta:
            self._cal_titulo.set(f"Resultados para «{consulta}»")
            hallazgos = calendario.buscar_en_temarios(reuniones, consulta)
            hallazgos = calendario.de_la_semana(hallazgos, date.min, comision, seguidos, self._cal_solo.get(),
                                                hasta=date.max)
            grupos: dict[date, list] = {}
            for r in hallazgos:
                grupos.setdefault(r.fecha, []).append(r)
            for dia in sorted(grupos):
                rotulo = f"{calendario.titulo_dia(dia)} de {dia.year}" + ("   (hoy)" if dia == hoy else "")
                nodo = a.insert("", "end", text="", values=("", rotulo, "", ""), tags=("dia",), open=True)
                for r in grupos[dia]:
                    self._cal_fila(nodo, r, seguidos, consulta)
            n = len(hallazgos)
            partes = [f"{n} reunion{'es' if n != 1 else ''} con «{consulta}» en el temario" if n
                      else f"Ningún temario menciona «{consulta}»"]
        else:
            self._cal_titulo.set(calendario.titulo_semana(self._cal_lunes))
            semana = calendario.de_la_semana(reuniones, self._cal_lunes, comision, seguidos, self._cal_solo.get())
            for k in range(7):
                dia = self._cal_lunes + timedelta(days=k)
                del_dia = [r for r in semana if r.fecha == dia]
                if not del_dia and dia.weekday() >= 5:
                    continue                                       # sábado y domingo vacíos no hacen falta
                rotulo = calendario.titulo_dia(dia) + ("   (hoy)" if dia == hoy else "")
                nodo = a.insert("", "end", text="", values=("", rotulo, "", ""), tags=("dia",), open=True)
                if not del_dia:
                    a.insert(nodo, "end", text="", values=("", "Sin reuniones convocadas", "", ""), tags=("asesores",))
                for r in del_dia:
                    self._cal_fila(nodo, r, seguidos, "")
            n = len(semana)
            partes = [f"{n} reunion{'es' if n != 1 else ''} esta semana" if n else "Sin reuniones convocadas esta semana"]
        partes.append("★ trata expedientes de tu seguimiento")
        partes.append("Doble clic: ver el temario")
        if fallidas:
            partes.append(f"No se pudo leer la agenda de {len(fallidas)} comisión(es): " + ", ".join(fallidas[:3])
                          + ("…" if len(fallidas) > 3 else ""))
        self._cal_info.set(" · ".join(partes))

    def _cal_fila(self, nodo: str, r, seguidos: set, consulta: str) -> None:
        a = self._cal_arbol
        coincide = sorted(set(r.expedientes) & seguidos)
        if consulta and calendario.clave_de(consulta):
            exps = calendario.clave_de(consulta)
        elif coincide:
            exps = ", ".join(coincide[:3])
        else:
            exps = f"{len(r.expedientes)} en el temario" if r.expedientes else ""
        nombre = r.comision + ("   (asesores)" if r.asesores else "")
        iid = a.insert(nodo, "end", text="★" if coincide else "", values=(r.hora, nombre, r.lugar, exps),
                       tags=("seguido",) if coincide else (("asesores",) if r.asesores else ()))
        self._cal_filas[iid] = r

    def _cal_elegida(self):
        elegido = self._cal_arbol.selection()
        return self._cal_filas.get(elegido[0]) if elegido else None

    def _cal_menu(self, evento) -> None:
        fila = self._cal_arbol.identify_row(evento.y)
        if not fila or fila not in self._cal_filas:
            return
        self._cal_arbol.selection_set(fila)
        m = self._cal_menu_w
        m.delete(0, "end")
        r = self._cal_filas[fila]
        m.add_command(label="Ver el temario", command=self._cal_abrir)
        if r.expedientes:
            m.add_command(label=f"Sumar sus {len(r.expedientes)} expedientes al seguimiento…",
                          command=lambda: self._cal_sumar(r, r.expedientes))
        if r.url:
            m.add_command(label="Abrir la agenda en el sitio", command=lambda: webbrowser.open(r.url))
        m.tk_popup(evento.x_root, evento.y_root)

    def _cal_sumar(self, r, expedientes: list[str]) -> None:
        if len(expedientes) > 1 and not messagebox.askyesno(
                "Sumar al seguimiento", f"¿Sumar {len(expedientes)} expedientes del temario de {r.comision} "
                                        f"({r.fecha:%d/%m}) a la lista de seguimiento?"):
            return
        self._sumar_a_seguimiento(expedientes)
        self._pintar_calendario()

    def _cal_abrir(self, _evento=None) -> None:
        r = self._cal_elegida()
        if r is not None:
            self._ver_temario(r)

    def _ver_temario(self, r) -> None:
        """Vista previa del temario de una reunión, con búsqueda y enlace a cada expediente."""
        v = tk.Toplevel(self._cal_ventana or self)
        v.title(f"Temario · {r.comision} · {r.fecha:%d/%m/%Y} {r.hora}")
        v.geometry("860x560")
        v.minsize(560, 320)
        v.configure(bg=P["papel"])
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(14, 10, 14, 10))
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=r.comision + ("  (asesores)" if r.asesores else ""), style="Seccion.TLabel",
                  wraplength=800).pack(anchor="w")
        ttk.Label(marco, text=f"{calendario.titulo_dia(r.fecha)} de {r.fecha.year}, {r.hora} h"
                              + (f" · {r.lugar}" if r.lugar else "") + f" · {len(r.expedientes)} expediente(s)",
                  style="Ayuda.TLabel").pack(anchor="w", pady=(2, 6))
        barra = ttk.Frame(marco, style="Tarjeta.TFrame")
        barra.pack(fill="x", pady=(0, 6))
        ttk.Label(barra, text="Filtrar", style="Rotulo.TLabel").pack(side="left", padx=(0, 6))
        filtro = tk.StringVar(value=self._cal_buscar.get().strip())
        caja = ttk.Entry(barra, textvariable=filtro, width=30)
        caja.pack(side="left")
        cuerpo = ttk.Frame(marco, style="Tarjeta.TFrame")
        cuerpo.pack(fill="both", expand=True)
        t = tk.Text(cuerpo, wrap="word", relief="flat", bg=P["papel"], fg=P["tinta"], font=self.f_normal, padx=12,
                    pady=8, highlightthickness=0, spacing1=2, spacing3=3, cursor="arrow")
        t.pack(side="left", fill="both", expand=True)
        barra_automatica(cuerpo, t)
        t.tag_configure("titulo", font=self.f_negrita, spacing1=10)
        t.tag_configure("exp", foreground=P["cupula_oscura"], underline=True, font=self.f_negrita)
        t.tag_configure("seguido", background=P["cupula_tenue"])
        t.tag_configure("hallado", background="#fff2a8")
        t.tag_bind("exp", "<Enter>", lambda _e: t.configure(cursor="hand2"))
        t.tag_bind("exp", "<Leave>", lambda _e: t.configure(cursor="arrow"))
        seguidos = {x.expediente for x in self.lista_seguimiento.seguidos}
        enlaces: dict[str, str] = {}

        def pintar(*_a):
            q = normalizar(filtro.get().strip())
            t.configure(state="normal")
            t.delete("1.0", "end")
            enlaces.clear()
            lineas = r.temario
            pendiente = None
            for l in lineas:
                if l.titulo:
                    pendiente = l                                  # el título solo sale si algo de su apartado coincide
                    if not q:
                        t.insert("end", l.texto + "\n", "titulo")
                        pendiente = None
                    continue
                if q and q not in normalizar(l.texto) and q not in normalizar(l.expediente):
                    continue
                if pendiente is not None:
                    t.insert("end", pendiente.texto + "\n", "titulo")
                    pendiente = None
                inicio = t.index("end-1c")
                marca = "seguido" if l.expediente in seguidos else ""
                resto = l.texto[len(l.expediente):] if l.texto.upper().startswith(l.expediente.upper()) else "  " + l.texto
                t.insert("end", l.expediente, ("exp", f"e{len(enlaces)}"))
                enlaces[f"e{len(enlaces)}"] = l.url or l.expediente
                t.insert("end", resto + ("   ★ en tu seguimiento" if marca else "") + "\n", marca)
            if not r.temario:
                t.insert("end", "Esta reunión no publica temario.\n")
            for nombre in list(enlaces):
                t.tag_bind(nombre, "<Button-1>", lambda _e, n=nombre: abrir(enlaces[n]))
            t.configure(state="disabled")

        def abrir(destino: str) -> None:
            webbrowser.open(destino if destino.startswith("http") else config.URL_BUSCADOR)

        filtro.trace_add("write", pintar)
        pintar()
        pie = ttk.Frame(marco, style="Tarjeta.TFrame")
        pie.pack(fill="x", pady=(8, 0))
        ttk.Button(pie, text="Sumar los expedientes al seguimiento", style="Chico.TButton",
                   command=lambda: self._cal_sumar(r, r.expedientes), state="normal" if r.expedientes else "disabled"
                   ).pack(side="left")
        if r.url:
            ttk.Button(pie, text="Abrir en el sitio", style="Chico.TButton",
                       command=lambda: webbrowser.open(r.url)).pack(side="left", padx=6)
        ttk.Button(pie, text="Cerrar", style="Chico.TButton", command=v.destroy).pack(side="right")
        v.bind("<Escape>", lambda _e: v.destroy())
        v.bind("<Control-f>", lambda _e: caja.focus_set() or "break")
        v.focus_set()

    def _ocupado(self, si: bool) -> None:
        """Mientras se trabaja, el botón principal de cada panel dice «Cancelar» y la barra de avance se ve."""
        for boton, comando in self._principales:
            if si:
                self._textos_principales[boton] = boton.cget("text")
                boton.configure(text="Cancelar", command=self._cancelar, style="Cancelar.TButton")
            else:
                boton.configure(text=self._textos_principales.pop(boton, boton.cget("text")), command=comando,
                                style="Acento.TButton")
            boton.state(["!disabled"])
        if si:
            self.lbl_cabecera.grid_remove()                  # el número y la situación de la búsqueda anterior ya no valen
            self.barra.grid()
            self._arrancar_cuenta_regresiva()
        else:
            self.barra.grid_remove()
            self._t0 = None
            self.var_tiempo.set("")

    ESPERAS_REINTENTO = (3, 8, 15)        # segundos entre reintentos: un pico de lag no frena la búsqueda

    def _generar_con_reintentos(self, texto, opciones, cliente, avisar, prefijo):
        """Genera un expediente. Si la red falla (error o pasos incompletos) lo reintenta unas veces con espera
        creciente; si sigue sin salir, pausa y deja elegir: continuar (se omite este asunto y se sigue con el
        siguiente), reintentar (otra tanda de reintentos) o cancelar (se corta la búsqueda). Los que ya salieron
        bien no se tocan. Devuelve el resultado ya escrito."""
        while True:
            error, resultado = None, None
            for intento, espera in enumerate((0,) + self.ESPERAS_REINTENTO):
                if espera:
                    avisar("etapa", f"{prefijo}Sin respuesta; reintentando en {espera} s…")
                    if self.cancelar.wait(espera):
                        raise Cancelado()
                try:
                    resultado = generar(texto, opciones, cliente, avisar, escribir=False)
                    error = None
                    if not resultado.fallas_red:
                        break
                    error = "; ".join(resultado.fallas_red)
                except ErrorRed as e:
                    error, resultado = str(e), None
                if intento < len(self.ESPERAS_REINTENTO):
                    self.cola.put(("log", f"{texto}: falló la red ({error}). Se reintenta.", {}))
            if resultado is not None and not error:
                escribir_informes(resultado, opciones, avisar)
                return resultado
            # No hubo caso: pausa. La decisión vuelve por self._decision (la toma la ventana).
            decision = _esperar_decision(self, f"el informe de {texto}", error)
            if decision == "continuar":
                raise AsuntoOmitido(texto, error)
            if decision != "reintentar":
                raise Cancelado()
            # «reintentar»: vuelve al principio del while, con otra tanda completa de reintentos

    def _ejecutar_con_pausa(self, accion, que: str, avisar):
        """Lo mismo para las búsquedas de una sola operación (por tema, sesión, seguimiento, asuntos entrados):
        si la red falla la reintenta con espera creciente y, si sigue sin salir, pausa y deja elegir continuar
        (se omite), reintentar o cancelar. Los pedidos ya hechos quedan en la caché, así que reintentar no
        empieza de cero."""
        while True:
            error = ""
            for espera in (0,) + self.ESPERAS_REINTENTO:
                if espera:
                    avisar("etapa", f"Sin respuesta; reintentando en {espera} s…")
                    if self.cancelar.wait(espera):
                        raise Cancelado()
                try:
                    return accion()
                except ErrorRed as e:
                    error = str(e)
                    self.cola.put(("log", f"Falló la red ({error}). Se reintenta.", {}))
            decision = _esperar_decision(self, que, error)
            if decision == "continuar":
                raise AsuntoOmitido(que, error)
            if decision != "reintentar":
                raise Cancelado()

    def _trabajo_simple(self, accion, que: str, carpeta, cliente, texto_cancelado: str) -> None:
        """Cuerpo común de los hilos de una sola operación: resultado, omitido, cancelado o error, y el «fin»."""
        hechos, fallidos, omitidos, no_generados = 0, [], [], []

        def avisar(evento, mensaje="", **datos):
            self.cola.put((evento, mensaje, datos))

        try:
            res = self._ejecutar_con_pausa(lambda: accion(avisar), que, avisar)
            self.cola.put(("resultado", "", {"resultado": res}))
            hechos = 1
        except AsuntoOmitido as e:
            omitidos.append((e.texto, e.motivo))
            self.cola.put(("log", f"Se omitió {e.texto}: no se pudo definir ({e.motivo}).", {}))
        except Cancelado:
            self.cancelar.set()
            no_generados = [que]
            self.cola.put(("log", texto_cancelado, {}))
        except Exception as e:  # noqa: BLE001
            fallidos.append(mensaje_de_error(e))
            self.cola.put(("log", traceback.format_exc(), {}))
        self.cola.put(("fin", "", {"hechos": hechos, "fallidos": fallidos, "carpeta": str(carpeta),
                                   "pedidos": cliente.pedidos_red, "cache": cliente.pedidos_cache,
                                   "omitidos": omitidos, "no_generados": no_generados}))

    def _trabajo(self, textos: list[str], opciones: Opciones) -> None:
        cliente = self._nuevo_cliente()
        hechos, fallidos, omitidos, no_generados = 0, [], [], []
        for i, texto in enumerate(textos, 1):
            prefijo = f"({i}/{len(textos)}) " if len(textos) > 1 else ""

            def avisar(evento, mensaje="", **datos):
                if evento == "etapa":
                    mensaje = prefijo + mensaje
                self.cola.put((evento, mensaje, datos))

            try:
                resultado = self._generar_con_reintentos(texto, opciones, cliente, avisar, prefijo)
                self.cola.put(("resultado", "", {"resultado": resultado}))
                hechos += 1
            except AsuntoOmitido as e:
                omitidos.append((f"el informe de {e.texto}", e.motivo))
                self.cola.put(("log", f"Se omitió el informe de {e.texto}: no se pudo definir ({e.motivo}).", {}))
            except Cancelado:
                self.cancelar.set()
                no_generados = [f"el informe de {t}" for t in textos[i - 1:]]    # el asunto en curso y los que faltaban
                self.cola.put(("log", "Consulta cancelada.", {}))
                break
            except Exception as e:  # noqa: BLE001 - se muestra al usuario
                fallidos.append(f"{texto}: {mensaje_de_error(e)}")
                self.cola.put(("log", f"Error con {texto}: {mensaje_de_error(e)}", {}))
                self.cola.put(("log", traceback.format_exc(), {}))
        self.cola.put(("fin", "", {"hechos": hechos, "fallidos": fallidos, "carpeta": str(opciones.carpeta_salida),
                                   "pedidos": cliente.pedidos_red, "cache": cliente.pedidos_cache,
                                   "omitidos": omitidos, "no_generados": no_generados}))

    def _cancelar(self) -> None:
        self.cancelar.set()
        self.var_estado.set("Cancelando…")
        for boton, _comando in self._principales:
            boton.state(["disabled"])

    def _notas_de_fin(self, omitidos: list, no_generados: list) -> None:
        """Deja a la vista, arriba del Resumen y en el Registro, lo que NO se generó: lo que el usuario eligió
        omitir y, si se canceló, lo que no llegó a generarse. (La línea de estado queda como siempre.)"""
        lineas = [f"Se omitió {que}: no se pudo definir por un problema con el sitio, y no se generó. "
                  f"({motivo[:200]})" for que, motivo in omitidos]
        if no_generados:
            lista = ", ".join(no_generados)
            lineas.append(f"Búsqueda cancelada: {lista} no llegó a generarse." if len(no_generados) == 1
                          else f"Búsqueda cancelada: {lista} no llegaron a generarse.")
        if not lineas:
            return
        for linea in lineas:
            self._registro(linea)
        t = self.txt_resumen
        t.configure(state="normal")
        t.insert("1.0", "Atención\n" + "\n".join(lineas) + "\n\n", "situacion_lacre")
        t.configure(state="disabled")

    def _preguntar_pausa(self, texto: str, motivo: str) -> str:
        """Ventana de pausa, breve (el detalle del error queda en el Registro): devuelve «continuar» (omitir),
        «reintentar» o «cancelar»."""
        v = tk.Toplevel(self)
        v.title("Búsqueda en pausa")
        v.configure(bg=P["papel"])
        v.transient(self)
        v.resizable(False, False)
        elegido = {"valor": "cancelar"}                  # cerrar la ventana equivale a cancelar

        def elegir(valor: str) -> None:
            elegido["valor"] = valor
            v.destroy()
        marco = ttk.Frame(v, style="Tarjeta.TFrame", padding=(18, 14, 18, 14))
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=f"No se pudo completar {texto}", style="Rotulo.TLabel").pack(anchor="w")
        ttk.Label(marco, text="El sitio no responde. Lo que ya salió bien está guardado.",
                  style="Tarjeta.TLabel", wraplength=420, justify="left").pack(anchor="w", pady=(4, 12))
        botones = ttk.Frame(marco, style="Tarjeta.TFrame")
        botones.pack(anchor="e")
        for texto_boton, valor in (("Continuar", "continuar"), ("Reintentar", "reintentar"), ("Cancelar", "cancelar")):
            ttk.Button(botones, text=texto_boton, command=lambda v=valor: elegir(v)).pack(side="left", padx=(0, 8))
        v.protocol("WM_DELETE_WINDOW", lambda: elegir("cancelar"))
        v.update_idletasks()
        v.geometry("+%d+%d" % (self.winfo_rootx() + max(0, (self.winfo_width() - v.winfo_reqwidth()) // 2),
                               self.winfo_rooty() + max(0, (self.winfo_height() - v.winfo_reqheight()) // 3)))
        v.grab_set()
        self.wait_window(v)
        return elegido["valor"]

    def _procesar_cola(self) -> None:
        try:
            for _ in range(200):
                evento, mensaje, datos = self.cola.get_nowait()
                self._atender(evento, mensaje, datos)
        except queue.Empty:
            pass
        self._ocultar_lo_que_no_aplica()
        self.after(120, self._procesar_cola)

    def _ocultar_lo_que_no_aplica(self) -> None:
        """Debajo del informe solo se ven los botones que sirven para el que se está viendo (en vez de grises), y
        la lista de informes anteriores solo cuando hay más de uno."""
        botones = (self.btn_word, self.btn_html, self.btn_excel, self.btn_pdf, self.btn_ficha, self.btn_copiar)
        hay = False
        for boton in botones:
            activo = not boton.instate(["disabled"])
            hay |= activo
            if activo != bool(boton.winfo_manager()):
                boton.grid() if activo else boton.grid_remove()
        if hay != bool(self.lbl_abrir.winfo_manager()):
            self.lbl_abrir.grid() if hay else self.lbl_abrir.grid_remove()
        combo = not self.combo_resultado.instate(["disabled"])
        if combo != bool(self.combo_resultado.winfo_manager()):
            self.combo_resultado.grid() if combo else self.combo_resultado.grid_remove()

    def _atender(self, evento: str, mensaje: str, datos: dict) -> None:
        if evento == "etapa":
            self.var_estado.set(mensaje)
            self._registro(mensaje)
            if not self._contando and str(self.barra.cget("mode")) != "indeterminate":
                self.barra.configure(mode="indeterminate")
                self.barra.start(14)
        elif evento == "progreso":
            self._avance = (datos.get("actual", 0), datos.get("total", 0))
            self._contando = True
            self.barra.stop()
            self.barra.configure(mode="determinate", maximum=max(1, datos.get("total", 1)),
                                 value=datos.get("actual", 0))
            if datos.get("actual", 0) >= datos.get("total", 1):
                self._contando = False
        elif evento == "pausa":
            self.var_estado.set(f"En pausa: no se pudo definir {datos['texto']}.")
            self._registro(f"En pausa en {datos['texto']}: {datos['motivo']}")
            self._decision.put(self._preguntar_pausa(datos["texto"], datos["motivo"]))
        elif evento in ("log", "advertencia"):
            self._registro(("Aviso: " if evento == "advertencia" else "") + mensaje)
        elif evento == "version":
            self._ofrecer_version(datos["version"], datos["manual"])
        elif evento == "cal_progreso":
            self._cal_info.set(f"Leyendo las agendas de las comisiones… {datos['actual']} de {datos['total']}")
        elif evento == "calendario":
            self._cal_cargando = False
            if datos.get("error"):
                self._cal_info.set(datos["error"])
            else:
                self._cal_cache = (time.monotonic(), datos["reuniones"], datos["fallidas"])
                self._pintar_calendario()
        elif evento == "traer":
            idents = datos["idents"]
            if idents:
                nuevos = self._sumar_a_seguimiento([x.corto for x in idents], {x.corto: x.tipo for x in idents},
                                                   grupo=datos["grupo"])
                self.var_seg_grupo.set(datos["grupo"])
                self._llenar_seguimiento()
                self._mensaje_fin = (f"Eje «{datos['eje']}»: {len(idents)} proyectos encontrados, {nuevos} nuevos en "
                                     f"el grupo «{datos['grupo']}».")
            else:
                self._mensaje_fin = f"El eje «{datos['eje']}» no encontró proyectos en esos años."
        elif evento == "senadores":
            self._cargando_senadores = False
            self.lista_autores, self.lista_bloques = datos["autores"], datos["bloques"]
            self.combo_autor.configure(values=[CUALQUIER_AUTOR] + [f"{s.legible} ({s.id})" for s in self.lista_autores])
            self.combo_bloque.configure(values=[CUALQUIER_BLOQUE] + list(self.lista_bloques))
        elif evento == "planes":
            self.planes_publicados = datos["planes"]
            self.combo_planes.configure(values=[x.etiqueta for x in self.planes_publicados[:60]],
                                        state="readonly" if self.planes_publicados else "disabled")
            self.var_ses_fuente.set(f"Elegí un plan de la lista ({len(self.planes_publicados)} publicados)."
                                    if self.planes_publicados else "El sitio no devolvió planes de labor.")
        elif evento == "padron":
            self._abrir_alineamientos(datos)
        elif evento == "plan_texto":
            self.txt_plan.delete("1.0", "end")
            self.txt_plan.insert("1.0", datos["texto"])
            self.ses_fuente = datos["fuente"]
            self.var_ses_fuente.set(datos["etiqueta"])
        elif evento == "resultado":
            resultado = datos["resultado"]
            if isinstance(resultado, asuntos_entrados.ResultadoAsuntos) and self.var_ae_informe.get():
                self._informe_asuntos(resultado)
            self.resultados.append(resultado)
            nombres = [self._nombre_resultado(r) + f" ({r.generado:%H:%M})" for r in self.resultados]
            self.combo_resultado.configure(values=nombres, state="readonly" if len(nombres) > 1 else "disabled")
            self.var_resultado.set(nombres[-1])
            self._mostrar(resultado)
        elif evento == "fin":
            self._contando = False
            self.barra.stop()
            self.barra.configure(mode="determinate", value=0)
            self._ocupado(False)
            hechos, fallidos = datos["hechos"], datos["fallidos"]
            if self.cancelar.is_set():
                self.var_estado.set("Consulta cancelada.")
            elif hechos:
                self.var_estado.set(f"Listo: {hechos} informe{'s' if hechos != 1 else ''} en {datos['carpeta']}")
                if self.resultados and isinstance(self.resultados[-1], ResultadoTematico):
                    self.var_estado.set(f"Listo: informe temático en {datos['carpeta']}")
                if self.resultados and isinstance(self.resultados[-1], ResultadoSesion):
                    self.var_estado.set(f"Listo: informe de sesión en {datos['carpeta']}")
                if self.resultados and isinstance(self.resultados[-1], ResultadoVotos):
                    self.var_estado.set(f"Listo: informe de votaciones en {datos['carpeta']}")
                if self.resultados and isinstance(self.resultados[-1], asuntos_entrados.ResultadoAsuntos):
                    self.var_estado.set("Listo: " + asuntos_entrados.resumen(self.resultados[-1]))
                if self.resultados and isinstance(self.resultados[-1], busqueda_masa.ResultadoMasa):
                    self.var_estado.set("Listo: " + self.resultados[-1].texto)
                if self.resultados and isinstance(self.resultados[-1], ResultadoSeguimiento):
                    self.var_estado.set(f"Listo: {resumen_seguimiento(self.resultados[-1])}")
                    self._llenar_seguimiento()
                    if not self.cfg.get("consejo_informes"):        # una sola vez: dónde están las vistas nuevas
                        self.cfg["consejo_informes"] = True
                        messagebox.showinfo("Consejo", "Con la lista revisada, «Informes» (arriba de la lista) "
                                            "muestra los Vencimientos y la Agenda de la semana de tus expedientes.",
                                            parent=self)
            else:
                self.var_estado.set("No se pudo generar el informe. Mirá el detalle en «Registro».")
            self._registro(f"Pedidos al sitio: {datos['pedidos']} · desde caché: {datos['cache']}")
            if self._mensaje_fin:
                self.var_estado.set(self._mensaje_fin)
                self._mensaje_fin = ""
            self._notas_de_fin(datos.get("omitidos", []), datos.get("no_generados", []))
            if fallidos:
                messagebox.showwarning("Algunos informes no se generaron", "\n\n".join(fallidos))

    # ---------------------------------------------------- mostrar resultado
    def _elegir_resultado(self, _evento=None) -> None:
        i = self.combo_resultado.current()
        if 0 <= i < len(self.resultados):
            self._mostrar(self.resultados[i])

    def _pestanias_visibles(self, tematico: bool) -> None:
        self.pestanias.tab(self.arbol_expedientes.master, state="normal" if tematico else "hidden")
        for widget in (self.arbol_reuniones.master, self.arbol_tramite.master):
            self.pestanias.tab(widget, state="hidden" if tematico else "normal")

    def _mostrar(self, r) -> None:
        self.actual = r
        self._poner_cabecera(r)
        self.btn_pdf.state(["!disabled"] if "pdf" in getattr(r, "archivos", {}) else ["disabled"])
        if isinstance(r, ResultadoTematico):
            self._mostrar_tematico(r)
            return
        if isinstance(r, ResultadoSeguimiento):
            self._mostrar_seguimiento(r)
            return
        if isinstance(r, ResultadoSesion):
            self._mostrar_sesion(r)
            return
        if isinstance(r, ResultadoVotos):
            self._mostrar_votos(r)
            return
        if isinstance(r, asuntos_entrados.ResultadoAsuntos):
            self._mostrar_asuntos(r)
            return
        if isinstance(r, busqueda_masa.ResultadoMasa):
            self._mostrar_masa(r)
            return
        self._pestanias_visibles(False)
        self.btn_excel.state(["disabled"])
        self._escribir_resumen(r)
        self._llenar_reuniones(r)
        self._llenar_tramite(r)
        self.btn_word.state(["!disabled"] if "docx" in r.archivos else ["disabled"])
        self.btn_html.state(["!disabled"] if "html" in r.archivos else ["disabled"])
        self.btn_ficha.state(["!disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(0)

    def _mostrar_tematico(self, r: ResultadoTematico) -> None:
        self._pestanias_visibles(True)
        self.arbol_expedientes.heading("etapa", text="Situación")
        self._encabezados_exp()
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Informe temático\n", "suave")
        t.insert("end", r.consulta.titulo() + "\n", "numero")
        t.insert("end", resumen(r) + "\n", "extracto")
        if r.items:
            t.insert("end", resumen_tipos(r) + "\n", "suave")
        if r.detallados:
            t.insert("end", "Por etapa\n", "rotulo")
            for nivel, k in r.conteo_etapas():
                t.insert("end", f"• {ETAPA[nivel]}: {k}\n", "vineta")
        t.insert("end", "Criterios de búsqueda\n", "rotulo")
        for clave, valor in r.consulta.criterios():
            t.insert("end", f"{clave}: ", ("vineta", "etiqueta"))
            t.insert("end", valor + "\n")
        if r.items:
            t.insert("end", "\nLa lista completa está en la pestaña «Expedientes».\n", ("vineta", "suave"))
        if r.advertencias:
            t.insert("end", "Avisos\n", "rotulo")
            for a in r.advertencias:
                t.insert("end", f"• {a}\n", ("vineta", "suave"))
        t.configure(state="disabled")
        a = self.arbol_expedientes
        a.delete(*a.get_children())
        for i, it in enumerate(r.items):
            ident = it.hallazgo.ident
            situacion = it.situacion.titulo if it.situacion else ETAPA[it.nivel]
            a.insert("", "end", iid=str(i), values=(MARCA_NO, ident.corto, ident.tipo or "—", situacion, "",
                                                    it.hallazgo.extracto))
        a.configure(displaycolumns=("marca", "exp", "tipo", "etapa", "extracto"))   # sin giro
        self._ajustar_columnas(a, ("etapa", "extracto"))
        self._marcados_exp = set()
        self._pintar_marcas_exp()
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(self.arbol_expedientes.master if r.items else 0)

    @staticmethod
    def _nombre_resultado(r) -> str:
        if isinstance(r, ResultadoTematico):
            return f"Tema: {r.consulta.titulo()[:24]}"
        if isinstance(r, ResultadoSeguimiento):
            return f"Seguimiento: {r.grupo}" if r.grupo else "Seguimiento"
        if isinstance(r, ResultadoSesion):
            return f"Sesión {r.fecha:%d/%m}" if r.fecha else "Sesión"
        if isinstance(r, ResultadoVotos):
            return f"Votaciones {r.fecha:%d/%m}"
        if isinstance(r, asuntos_entrados.ResultadoAsuntos):
            return "Asuntos entrados"
        if isinstance(r, busqueda_masa.ResultadoMasa):
            return r.que
        return r.titulo

    def _mostrar_seguimiento(self, r: ResultadoSeguimiento) -> None:
        self._pestanias_visibles(True)
        self.pestanias.tab(self.arbol_expedientes.master, state="hidden")
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", f"Revisión del {r.generado:%d/%m/%Y, %H:%M} h\n", "suave")
        t.insert("end", (f"Seguimiento: {r.grupo}" if r.grupo else "Seguimiento de expedientes") + "\n", "numero")
        t.insert("end", resumen_seguimiento(r) + "\n", "extracto")
        for rev in r.con_novedades:
            self._enlace(rev.seguido.nombre, rev.url, "rotulo")
            t.insert("end", "\n", "rotulo")
            if rev.situacion:
                t.insert("end", rev.situacion + "\n", "suave")
            for n in rev.novedades:
                t.insert("end", "• " + n.texto, "vineta")
                if n.url:
                    t.insert("end", "  ")
                    self._enlace("ver", n.url)
                t.insert("end", "\n")
        sin = [rev for rev in r.revisiones if not rev.novedades]
        if sin:
            t.insert("end", "Sin novedades\n", "rotulo")
            for rev in sin:
                t.insert("end", f"{rev.seguido.nombre}: ", ("vineta", "etiqueta"))
                t.insert("end", rev.situacion + "\n")
        t.configure(state="disabled")
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(0)

    # ------------------------------------------------------------ sesión
    def _abrir_plan(self) -> None:
        ruta = filedialog.askopenfilename(title="Plan de labor", filetypes=[
            ("Plan de labor", "*.docx *.pdf *.txt"), ("Word", "*.docx"), ("PDF", "*.pdf"), ("Texto", "*.txt"),
            ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            texto = plan_labor.texto_de_archivo(Path(ruta))
            if ruta.lower().endswith(".pdf"):
                texto = plan_labor.texto_legible(texto)
        except (plan_labor.ErrorPlan, OSError) as e:
            messagebox.showwarning("No se pudo leer el plan", str(e))
            return
        self.plan_publicado = None
        self._atender("plan_texto", "", {"texto": texto, "fuente": ruta, "etiqueta": f"Archivo: {Path(ruta).name}"})

    def _buscar_planes(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        self.var_ses_fuente.set("Buscando los planes publicados en el sitio del Senado…")

        def trabajo():
            try:
                self.cola.put(("planes", "", {"planes": plan_labor.planes_publicados(self._nuevo_cliente())}))
            except Exception as e:  # noqa: BLE001
                self.cola.put(("log", f"No se pudo leer el Plenario de Labor: {mensaje_de_error(e)}", {}))
                self.cola.put(("planes", "", {"planes": []}))

        self.hilo = threading.Thread(target=trabajo, daemon=True)
        self.hilo.start()

    def _elegir_plan_publicado(self, _evento=None) -> None:
        i = self.combo_planes.current()
        if not 0 <= i < len(self.planes_publicados) or (self.hilo and self.hilo.is_alive()):
            return
        elegido = self.planes_publicados[i]
        self.var_ses_fuente.set("Descargando el plan de labor…")

        def trabajo():
            try:
                r = self._nuevo_cliente().get(elegido.url, binario=True)
                texto = plan_labor.texto_legible(plan_labor.texto_de_pdf(r.contenido or b""))
                self.plan_publicado = elegido
                self.cola.put(("plan_texto", "", {"texto": texto, "fuente": elegido.url,
                                                  "etiqueta": f"Del sitio: {elegido.etiqueta}"}))
            except Exception as e:  # noqa: BLE001
                self.cola.put(("log", f"No se pudo bajar el plan: {mensaje_de_error(e)}", {}))
                self.var_ses_fuente.set("No se pudo bajar el plan: mirá el detalle en «Registro».")

        self.hilo = threading.Thread(target=trabajo, daemon=True)
        self.hilo.start()

    def _plan_actual(self):
        texto = self.txt_plan.get("1.0", "end").strip()
        if not texto:
            messagebox.showinfo("Falta el plan", "Abrí el plan de labor, buscalo en el sitio o pegá su texto.")
            return None
        plan = plan_labor.leer(texto, self.ses_fuente)
        if self.plan_publicado is not None and self.ses_fuente == self.plan_publicado.url:
            plan.fecha_reunion = plan.fecha_reunion or self.plan_publicado.fecha_reunion
            plan.fecha_sesion = plan.fecha_sesion or self.plan_publicado.fecha_sesion
        if not plan.asuntos:
            messagebox.showinfo("Sin asuntos", "No se encontraron asuntos en el texto del plan.")
            return None
        return plan

    def _vista_previa_sesion(self) -> None:
        plan = self._plan_actual()
        if plan is None:
            return
        self._pestanias_visibles(True)
        self.pestanias.tab(self.arbol_expedientes.master, state="hidden")
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Vista previa del plan de labor\n", "suave")
        fecha = plan.fecha_sesion or plan.fecha_reunion
        t.insert("end", (f"Sesión del {fecha:%d/%m/%Y}" if fecha else "Sesión") + "\n", "numero")
        t.insert("end", f"{len(plan.asuntos)} asuntos, en el orden de tratamiento:\n", "extracto")
        for a in plan.asuntos:
            refs = ", ".join(r.clave for r in a.referencias[:8]) + (" …" if len(a.referencias) > 8 else "")
            t.insert("end", f"{a.orden}. ", ("vineta", "etiqueta"))
            t.insert("end", (a.titulo or "(sin título en el plan)") + (f"  —  {refs}" if refs else ""), "vineta")
            if a.seccion != "Temas acordados":
                t.insert("end", f"  ({a.seccion.lower()})", ("vineta", "suave"))
            t.insert("end", "\n")
        t.insert("end", "\nSi falta o sobra algo, corregí el texto del plan y volvé a mirar.\n", ("vineta", "suave"))
        t.configure(state="disabled")
        self.pestanias.select(0)

    def _generar_sesion(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        plan = self._plan_actual()
        if plan is None or self._permitir_busqueda(usa_diputados=False) is None:
            return
        formatos = tuple(f for f, v in self.vars_ses_formatos.items() if v.get())
        if not formatos:
            messagebox.showinfo("Formato", "Marcá al menos un formato.")
            return
        opciones = OpcionesSesion(buscar_reuniones=self.var_ses_reuniones.get(),
                                  buscar_relacionados=self.var_ses_relacionados.get(), incluir_asesores=self.var_asesores.get(),
                                  buscar_taquigrafica=self.var_ses_taquigrafica.get(),
                                  incluir_sumario=self.var_sumario.get(),
                                  formatos=formatos, carpeta_salida=self._carpeta("sesion"))
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Informe de sesión: {len(plan.asuntos)} asuntos")
        self._ocupado(True)
        self.hilo = threading.Thread(target=self._trabajo_sesion, args=(plan, opciones), daemon=True)
        self.hilo.start()

    def _trabajo_sesion(self, plan, opciones: OpcionesSesion) -> None:
        cliente = self._nuevo_cliente()
        self._trabajo_simple(lambda av: generar_sesion(plan, opciones, cliente, av), "el informe de sesión",
                             opciones.carpeta_salida, cliente, "Informe de sesión cancelado.")

    def _definir_alineamientos(self) -> None:
        """Abre el diálogo para decir quién es oficialismo, simpatizante u oposición (lee antes el listado de senadores)."""
        if getattr(self, "_leyendo_padron", False):
            return
        self._leyendo_padron = True
        self.var_estado.set("Leyendo el listado de senadores…")

        def trabajo():
            try:
                self.cola.put(("padron", "", {"padron": senadores.padron(self._nuevo_cliente())}))
            except Exception as e:  # noqa: BLE001
                self.cola.put(("log", traceback.format_exc(), {}))
                self.cola.put(("padron", "", {"error": mensaje_de_error(e)}))

        threading.Thread(target=trabajo, daemon=True).start()

    def _abrir_alineamientos(self, datos: dict) -> None:
        self._leyendo_padron = False
        if "error" in datos:
            self.var_estado.set("No se pudo leer el listado de senadores.")
            messagebox.showwarning("Senadores", "No se pudo leer el listado de senadores:\n\n" + datos["error"],
                                   parent=self)
            return
        self.var_estado.set("Elegí quién es oficialismo, simpatizante u oposición y guardá.")
        DialogoAlineamientos(self, datos["padron"], alin_mod.cargar(), alin_mod.guardar)

    def _generar_votos(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        plan = self._plan_actual()
        if plan is None:
            return
        fecha = plan.fecha_sesion
        if fecha is None:
            texto = simpledialog.askstring("Fecha de la sesión", "El plan no indica la fecha de la sesión.\n"
                                           "Escribila (dd/mm/aaaa):", parent=self)
            fecha = parsear_fecha(texto)
            if fecha is None:
                return
        formatos = tuple(f for f, v in self.vars_ses_formatos.items() if v.get())
        if not formatos:
            messagebox.showinfo("Formato", "Marcá al menos un formato.")
            return
        opciones = votos_sesion.OpcionesVotos(
            incluir_particulares=self.var_votos_particulares.get(), formatos=formatos,
            carpeta_salida=self._carpeta("votos"))
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Votaciones de la sesión del {fecha:%d/%m/%Y}")
        self._ocupado(True)
        self.hilo = threading.Thread(target=self._trabajo_votos, args=(fecha, opciones), daemon=True)
        self.hilo.start()

    def _trabajo_votos(self, fecha: date, opciones) -> None:
        cliente = self._nuevo_cliente()
        hechos, fallidos = 0, []

        def avisar(evento, mensaje="", **datos):
            self.cola.put((evento, mensaje, datos))

        try:
            res = votos_sesion.generar_votos(cliente, fecha, opciones, avisar)
            self.cola.put(("resultado", "", {"resultado": res}))
            hechos = 1
        except Cancelado:
            self.cola.put(("log", "Informe de votaciones cancelado.", {}))
        except Exception as e:  # noqa: BLE001
            fallidos.append(mensaje_de_error(e))
            self.cola.put(("log", traceback.format_exc(), {}))
        self.cola.put(("fin", "", {"hechos": hechos, "fallidos": fallidos, "carpeta": str(opciones.carpeta_salida),
                                   "pedidos": cliente.pedidos_red, "cache": cliente.pedidos_cache}))

    def _mostrar_votos(self, r: ResultadoVotos) -> None:
        self._pestanias_visibles(True)
        self.pestanias.tab(self.arbol_expedientes.master, state="hidden")
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Informe de votaciones\n", "suave")
        t.insert("end", f"{r.fecha:%d/%m/%Y}\n", "numero")
        t.insert("end", resumen_votos(r) + "\n", "extracto")
        ajustadas = votos_sesion.mas_ajustadas(r)
        if ajustadas:
            t.insert("end", "Votaciones más ajustadas\n", "rotulo")
            for v in ajustadas:
                t.insert("end", f"• {v.titulo}: {v.afirmativos} a {v.negativos}\n", "vineta")
        sen = [x for x in votos_sesion.por_senador(r) if x.disidencias][:5]
        if sen:
            t.insert("end", "Quienes más se apartaron de su bloque\n", "rotulo")
            for x in sen:
                t.insert("end", f"• {x.senador.legible} ({x.senador.bloque}): {x.disidencias} veces\n", "vineta")
        if r.advertencias:
            t.insert("end", "Avisos\n", "rotulo")
            for a in r.advertencias:
                t.insert("end", f"• {a}\n", ("vineta", "suave"))
        t.configure(state="disabled")
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(0)

    def _mostrar_sesion(self, r: ResultadoSesion) -> None:
        self._pestanias_visibles(True)
        self.pestanias.tab(self.arbol_expedientes.master, state="hidden")
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Informe de sesión\n", "suave")
        t.insert("end", (f"{r.fecha:%d/%m/%Y}" if r.fecha else "Sesión") + "\n", "numero")
        t.insert("end", resumen_sesion(r) + "\n", "extracto")
        t.insert("end", "Asuntos en el orden de tratamiento\n", "rotulo")
        for tema in r.temas:
            t.insert("end", f"{tema.asunto.orden}. ", ("vineta", "etiqueta"))
            t.insert("end", tema.titulo, "vineta")
            if etiqueta_referencias(tema):
                t.insert("end", f"  ({etiqueta_referencias(tema)})", ("vineta", "suave"))
            t.insert("end", "\n")
            for res in tema.resultados:
                t.insert("end", "      ")
                self._enlace(res.ficha.id.corto, res.ficha.url)
                t.insert("end", f": {res.situacion.titulo}\n", "vineta")
            if tema.debate is not None:
                d = tema.debate
                partes = [d.desenlace or f"{len(d.votaciones)} votaciones"]
                if d.modificaciones:
                    partes.append(f"{len(d.modificaciones)} modificaciones aprobadas en el recinto")
                t.insert("end", "      Recinto: " + ". ".join(p.rstrip(".") for p in partes) + ".\n", ("vineta", "suave"))
            for error in tema.errores:
                t.insert("end", f"      {error}\n", ("vineta", "suave"))
        if r.advertencias:
            t.insert("end", "Avisos\n", "rotulo")
            for a in r.advertencias:
                t.insert("end", f"• {a}\n", ("vineta", "suave"))
        t.configure(state="disabled")
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(0)

    # ------------------------------------------------------- seguimiento
    def _grupo_elegido(self) -> str | None:
        grupo = self.var_seg_grupo.get()
        return grupo if grupo in self.lista_seguimiento.grupos else None

    def _llenar_seguimiento(self) -> None:
        lista = self.lista_seguimiento
        self.combo_grupo.configure(values=[TODOS_LOS_SEGUIDOS] + lista.grupos)
        if self.var_seg_grupo.get() not in lista.grupos:
            self.var_seg_grupo.set(TODOS_LOS_SEGUIDOS)
        grupo = self._grupo_elegido()
        a = self.arbol_seguimiento
        a.delete(*a.get_children())
        elegidos = lista.del_grupo(grupo)
        self._marcados &= {s.expediente for s in elegidos}
        for s in elegidos:
            nombre = (f"{MARCA_GRUPO} " if any(g != grupo for g in s.grupos) else "") + s.nombre
            foto = s.foto or {}
            situacion = situacion_breve(foto["situacion"]) if foto.get("situacion") else "sin revisar todavía"
            fecha, _que = ultimo_movimiento(foto)
            a.insert("", "end", iid=s.expediente, values=(MARCA_NO, nombre, situacion, fmt_fecha(fecha, "")),
                     tags=() if s.foto else ("secundario",))
        # Cada columna toma el ancho de su texto más largo: si no entra en el recuadro, aparece la barra horizontal.
        for columna in ("exp", "situacion", "desde"):
            textos = [str(a.heading(columna, "text"))] + [str(a.set(i, columna)) for i in a.get_children()]
            ancho = max(self.f_normal.measure(x) for x in textos) + 20
            a.column(columna, width=ancho, minwidth=ancho)
        texto = f"Revisar novedades ({len(elegidos)})" if grupo else "Revisar novedades"
        if self.btn_revisar in self._textos_principales:       # trabajando: el botón dice «Cancelar»
            self._textos_principales[self.btn_revisar] = texto
        else:
            self.btn_revisar.configure(text=texto)
        revisados = [s.revisado for s in elegidos if s.revisado]
        if revisados:
            ultima = datetime.fromisoformat(max(revisados))
            pendientes = len(elegidos) - len(revisados)
            self.var_seg_ultima.set(f"⟳  Última revisión: {ultima:%d/%m/%Y, %H:%M} h"
                                    + (f" · {pendientes} sin revisar todavía" if pendientes else ""))
        else:
            self.var_seg_ultima.set("⟳  Todavía no se revisó." if elegidos else "")
        self._marcar_elegidos()

    def _seguidos_elegidos(self) -> list:
        """Los marcados con la casilla o, si no hay ninguno, la fila que se está mirando."""
        claves = self._marcados or set(self.arbol_seguimiento.selection())
        return [s for s in self.lista_seguimiento.seguidos if s.expediente in claves]

    def _marcar_elegidos(self) -> None:
        """Casillas de las filas y explicación según lo marcado."""
        a = self.arbol_seguimiento
        filas = a.get_children()
        for iid in filas:
            a.set(iid, "marca", MARCA_SI if iid in self._marcados else MARCA_NO)
        a.heading("marca", text=MARCA_SI if filas and len(self._marcados) == len(filas) else MARCA_NO)
        n = len(self._marcados)
        con_grupo = any(MARCA_GRUPO in str(a.set(i, "exp")) for i in filas)
        if not filas:
            texto = "La lista está vacía: agregá expedientes abajo."
        elif n and self._grupo_elegido():
            texto = (f"{n} marcado{'s' if n != 1 else ''}. «Sacar del grupo» los saca de «{self._grupo_elegido()}» "
                     "pero siguen en la lista.")
        elif n:
            texto = f"{n} marcado{'s' if n != 1 else ''}. Los botones y el clic derecho actúan sobre ellos."
        else:
            texto = "Clic en una fila: su resumen a la derecha. ☐ marca varios; el ☐ del encabezado, todos."
        if con_grupo and not n:
            texto += f" {MARCA_GRUPO} = está en un grupo."
        self.var_seg_info.set(texto)

    def _alternar_marca(self, fila: str) -> None:
        if fila:
            self._marcados ^= {fila}
            self._marcar_elegidos()

    def _clic_seguimiento(self, evento):
        """Clic en la casilla: marca o desmarca. En el resto de la fila: la elige y muestra su resumen."""
        a = self.arbol_seguimiento
        if a.identify_region(evento.x, evento.y) != "cell" or a.identify_column(evento.x) != "#1":
            return None
        fila = a.identify_row(evento.y)
        filas = list(a.get_children())
        if evento.state & 0x1 and self._ancla_seguimiento in filas and fila:   # Mayús: un tramo
            i, j = sorted((filas.index(self._ancla_seguimiento), filas.index(fila)))
            self._marcados |= set(filas[i:j + 1])
            self._marcar_elegidos()
        else:
            self._alternar_marca(fila)
            self._ancla_seguimiento = fila
        return "break"

    def _resumen_seguido(self) -> None:
        """Resumen del expediente elegido en la pestaña «Resumen» de la derecha."""
        sel = self.arbol_seguimiento.selection()
        s = next((x for x in self.lista_seguimiento.seguidos if sel and x.expediente == sel[0]), None)
        if s is None:
            return
        foto = s.foto or {}
        self.actual = None
        self._pestanias_visibles(True)
        self.pestanias.tab(self.arbol_expedientes.master, state="hidden")
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Seguimiento\n", "suave")
        t.insert("end", (s.alias or s.expediente) + "\n", "numero")
        if s.alias:
            t.insert("end", s.expediente + "\n", "suave")
        if foto.get("extracto"):
            t.insert("end", foto["extracto"] + "\n", "extracto")
        if foto.get("situacion"):
            t.insert("end", "Situación\n", "rotulo")
            t.insert("end", foto["situacion"] + "\n", "situacion")
            fecha, que = ultimo_movimiento(foto)
            if fecha:
                t.insert("end", f"Desde el {fmt_fecha(fecha)}: {que}.\n", "vineta")
            if foto.get("caducidad"):
                t.insert("end", f"Caducidad estimada: {fmt_fecha(datetime.fromisoformat(foto['caducidad']).date())}.\n",
                         ("vineta", "suave"))
        else:
            t.insert("end", "Todavía no se revisó: presioná «Revisar novedades» para traer su situación.\n",
                     ("vineta", "suave"))
        t.insert("end", "Datos del seguimiento\n", "rotulo")
        t.insert("end", "Grupos: ", ("vineta", "etiqueta"))
        t.insert("end", (", ".join(s.grupos) or "ninguno") + "\n")
        t.insert("end", "Agregado: ", ("vineta", "etiqueta"))
        t.insert("end", (fmt_fecha(datetime.fromisoformat(s.agregado).date()) if s.agregado else "") + "\n")
        t.insert("end", "Última revisión: ", ("vineta", "etiqueta"))
        t.insert("end", (f"{datetime.fromisoformat(s.revisado):%d/%m/%Y, %H:%M} h" if s.revisado else "nunca") + "\n")
        if foto.get("url"):
            t.insert("end", "\n")
            self._enlace("Ver la ficha en el sitio del Senado", foto["url"], "vineta")
            t.insert("end", "\n")
        t.configure(state="disabled")
        for boton in (self.btn_word, self.btn_html, self.btn_excel, self.btn_ficha):
            boton.state(["disabled"])
        self.btn_copiar.state(["disabled"])
        self.pestanias.select(0)

    def _elegir_todos(self, todos: bool | None = None) -> None:
        filas = set(self.arbol_seguimiento.get_children())
        if todos is None:
            todos = self._marcados != filas
        self._marcados = filas if todos else set()
        self._marcar_elegidos()

    def _vaciar_seguimiento(self) -> None:
        lista = self.lista_seguimiento
        if not lista.seguidos:
            return
        if not messagebox.askyesno("Vaciar la lista", f"¿Quitar los {len(lista.seguidos)} expedientes de la lista de "
                                                      "seguimiento? Los grupos quedan creados, vacíos."):
            return
        lista.seguidos.clear()
        self._guardar_seguimiento()

    def _armar_menu_traer(self) -> None:
        """Menú «Traer de un tema»: los ejes temáticos guardados y la última búsqueda por tema."""
        m = self.menu_traer
        m.delete(0, "end")
        for eje in self.ejes:
            m.add_command(label=f"Eje «{eje.nombre}»", command=lambda e=eje: self._traer_de_eje(e))
        if not self.ejes:
            m.add_command(label="(no hay ejes guardados: crealos en «Búsqueda en masa»)", state="disabled")
        m.add_separator()
        m.add_command(label="Resultados de la última búsqueda por tema", command=self._traer_de_tema)

    def _traer_de_eje(self, eje) -> None:
        if self.hilo and self.hilo.is_alive():
            messagebox.showinfo("Consulta en curso", "Esperá a que termine la consulta actual.")
            return
        try:
            desde, hasta = int(self.var_desde.get()), int(self.var_hasta.get())
        except ValueError:
            desde = hasta = datetime.now().year
        grupo = self._grupo_elegido() or eje.nombre
        if not messagebox.askyesno("Traer de un tema", f"Se buscan los proyectos del eje «{eje.nombre}» "
                                                       f"({desde} a {hasta}) y se suman al seguimiento, en el grupo "
                                                       f"«{grupo}». ¿Continuar?"):
            return
        consulta = Consulta(palabras=list(eje.palabras), modo=eje.modo, excluir=list(eje.excluir), anio_desde=desde,
                            anio_hasta=hasta, comision_id=eje.comision_id, eje=eje.nombre)
        opciones = OpcionesTematicas(detallar=False, formatos=(), carpeta_salida=Path(self.var_carpeta.get()))
        self.cancelar.clear()
        self._registro(f"— Traer al seguimiento el eje «{eje.nombre}»")
        self._ocupado(True)

        def trabajo():
            cliente = self._nuevo_cliente()
            hechos, fallidos = 0, []
            try:
                res = generar_tematico(consulta, opciones, cliente, lambda ev, msg="", **d: self.cola.put((ev, msg, d)),
                                       escribir=False)
                idents = [it.hallazgo.ident for it in res.items]
                self.cola.put(("traer", "", {"idents": idents, "grupo": grupo, "eje": eje.nombre}))
                hechos = 1
            except Cancelado:
                self.cola.put(("log", "Consulta cancelada.", {}))
            except Exception as e:  # noqa: BLE001
                fallidos.append(mensaje_de_error(e))
                self.cola.put(("log", traceback.format_exc(), {}))
            self.cola.put(("fin", "", {"hechos": hechos, "fallidos": fallidos, "carpeta": str(opciones.carpeta_salida),
                                       "pedidos": cliente.pedidos_red, "cache": cliente.pedidos_cache}))

        self.hilo = threading.Thread(target=trabajo, daemon=True)
        self.hilo.start()

    def _guardar_seguimiento(self) -> bool:
        try:
            self.lista_seguimiento.guardar()
        except OSError as e:
            messagebox.showerror("No se pudo guardar la lista", str(e))
            return False
        self._llenar_seguimiento()
        return True

    def _sumar_a_seguimiento(self, textos: list[str], tipos: dict | None = None, alias: str = "",
                             grupo: str | None = None) -> int:
        """Suma los expedientes a la lista (y al grupo elegido). Devuelve cuántos eran nuevos."""
        grupo = grupo or self._grupo_elegido()
        nuevos, errores = 0, []
        for texto in textos:
            try:
                _s, nuevo = self.lista_seguimiento.agregar(texto, (tipos or {}).get(texto),
                                                           alias=alias if len(textos) == 1 else "", grupo=grupo)
                nuevos += nuevo
            except ErrorIdentificador as e:
                errores.append(str(e))
        if errores:
            messagebox.showwarning("Revisá los números", "\n\n".join(errores))
        if not self._guardar_seguimiento():
            return 0
        repetidos = len(textos) - len(errores) - nuevos
        partes = [f"{nuevos} agregado{'s' if nuevos != 1 else ''}"]
        if repetidos:
            partes.append(f"{repetidos} ya estaba{'n' if repetidos != 1 else ''}")
        self.var_estado.set("Seguimiento: " + ", ".join(partes) + (f" (grupo «{grupo}»)." if grupo else "."))
        return nuevos

    def _agregar_seguimiento(self) -> None:
        textos = separar_lote(self.txt_seg_nuevos.get("1.0", "end").replace(",", "\n").replace(";", "\n"))
        if not textos:
            messagebox.showinfo("Falta el expediente", "Escribí uno o más expedientes, por ejemplo S-1234/24, o una "
                                                       "orden del día, por ejemplo OD 413/26.")
            return
        self._sumar_a_seguimiento(textos, alias=self.var_seg_alias.get().strip())
        self.txt_seg_nuevos.delete("1.0", "end")
        self.var_seg_alias.set("")

    def _menu_del_resumen(self, evento) -> None:
        """Clic derecho sobre el resumen: sumar al seguimiento (si es una comunicación dispositiva) o copiar."""
        m = self.menu_resumen
        m.delete(0, "end")
        if comunicaciones.es_dispositiva(self.actual):
            m.add_command(label="Sumar la comunicación y sus expedientes al seguimiento…", command=self._sumar_comunicacion)
            m.add_separator()
        m.add_command(label="Copiar resumen", command=self._copiar)
        try:
            m.tk_popup(evento.x_root, evento.y_root)
        finally:
            m.grab_release()

    def _sumar_comunicacion(self) -> None:
        """Suma a la lista de seguimiento los expedientes de la comunicación del PE que se está viendo."""
        r = self.actual
        if not comunicaciones.es_dispositiva(r):
            return
        plan = comunicaciones.plan(r)
        if not messagebox.askyesno("Sumar al seguimiento", plan.texto() + "\n\n¿Sumarlos?"):
            return
        nuevos, repetidos, errores = comunicaciones.aplicar(self.lista_seguimiento, plan)
        if errores:
            messagebox.showwarning("Revisá los números", "\n".join(errores))
        if not self._guardar_seguimiento():
            return
        self.var_estado.set(f"Seguimiento, grupo «{plan.grupo}»: {nuevos} agregado(s)"
                            + (f", {repetidos} ya estaba(n)" if repetidos else "")
                            + (f"; {len(plan.sin_sumar) + len(plan.pendientes)} sin sumar." if plan.sin_sumar or plan.pendientes else "."))

    def _traer_de_tema(self) -> None:
        """Suma los expedientes elegidos (o todos) del último informe temático."""
        tematico = self.actual if isinstance(self.actual, ResultadoTematico) else next(
            (r for r in reversed(self.resultados) if isinstance(r, ResultadoTematico)), None)
        if tematico is None or not tematico.items:
            messagebox.showinfo("Sin búsqueda por tema", "Primero hacé una búsqueda en la pestaña «Búsqueda en masa». Después "
                                                         "podés traer acá todos sus expedientes o solo los que elijas "
                                                         "en la lista de resultados.")
            return
        sel = sorted(self._filas_exp_elegidas(), key=int) if tematico is self.actual else ()
        items = [tematico.items[int(i)] for i in sel] or tematico.items
        que = f"los {len(items)} expedientes elegidos" if sel else f"los {len(items)} expedientes de la búsqueda"
        if len(items) > 1 and not messagebox.askyesno("Traer de «Búsqueda en masa»", f"¿Sumar al seguimiento {que} "
                                                                             f"«{tematico.consulta.titulo()}»?"):
            return
        idents = [it.hallazgo.ident for it in items]
        self._sumar_a_seguimiento([x.corto for x in idents], {x.corto: x.tipo for x in idents})

    def _quitar_seguimiento(self) -> None:
        elegidos = self._seguidos_elegidos()
        if not elegidos:
            return
        que = elegidos[0].nombre if len(elegidos) == 1 else f"los {len(elegidos)} expedientes elegidos"
        if not messagebox.askyesno("Quitar del seguimiento", f"¿Quitar {que} de la lista de seguimiento?"):
            return
        for s in elegidos:
            self.lista_seguimiento.seguidos.remove(s)
        self._guardar_seguimiento()

    def _nombrar_seguido(self) -> None:
        elegidos = self._seguidos_elegidos()
        if len(elegidos) != 1:
            messagebox.showinfo("Ponerle nombre", "Elegí un expediente de la lista.")
            return
        s = elegidos[0]
        nombre = simpledialog.askstring("Nombre del expediente", f"Nombre o tema con que conocen {s.expediente} "
                                        "(dejalo vacío para quitarlo):", initialvalue=s.alias, parent=self)
        if nombre is None:
            return
        s.alias = " ".join(nombre.split())
        self._guardar_seguimiento()

    def _agrupar_elegidos(self, grupo: str | None = None) -> None:
        elegidos = self._seguidos_elegidos()
        if not elegidos:
            messagebox.showinfo("Agrupar", "Elegí uno o más expedientes de la lista.")
            return
        if grupo is None:
            existentes = ", ".join(self.lista_seguimiento.grupos)
            grupo = simpledialog.askstring("Agrupar", "Grupo al que se suman (uno existente o uno nuevo):"
                                           + (f"\n\nGrupos: {existentes}" if existentes else ""), parent=self)
        if not grupo or not grupo.strip():
            return
        for s in elegidos:
            self.lista_seguimiento.sumar_a_grupo(s, grupo)
        self._guardar_seguimiento()

    def _sacar_del_grupo(self) -> None:
        grupo = self._grupo_elegido()
        if not grupo:
            return
        for s in self._seguidos_elegidos():
            self.lista_seguimiento.sacar_de_grupo(s, grupo)
        self._guardar_seguimiento()

    def _menu_seguimiento(self, evento) -> None:
        fila = self.arbol_seguimiento.identify_row(evento.y)
        if fila and fila not in self._marcados:
            self._marcados = set()
            self.arbol_seguimiento.selection_set(fila)
            self._marcar_elegidos()
        self._llenar_menu_seguido(self.menu_seguido, bool(fila))
        self.menu_seguido.tk_popup(evento.x_root, evento.y_root)

    def _llenar_menu_seguido(self, m: tk.Menu, con_elegidos: bool) -> None:
        """El menú de acciones sobre los expedientes elegidos: el del clic derecho y el del botón «Acciones»."""
        m.delete(0, "end")
        if not con_elegidos:
            m.add_command(label="Marcar todos", command=lambda: self._elegir_todos(True))
            m.add_separator()
            m.add_command(label="Vaciar la lista de seguimiento…", command=self._vaciar_seguimiento)
            return
        m.add_command(label="Ponerle nombre…", command=self._nombrar_seguido)
        sub = tk.Menu(m, tearoff=False)
        for g in self.lista_seguimiento.grupos:
            sub.add_command(label=g, command=lambda g=g: self._agrupar_elegidos(g))
        if self.lista_seguimiento.grupos:
            sub.add_separator()
        sub.add_command(label="Grupo nuevo…", command=self._agrupar_elegidos)
        m.add_cascade(label="Agregar al grupo", menu=sub)
        if self._grupo_elegido():
            m.add_command(label=f"Sacar del grupo «{self._grupo_elegido()}»", command=self._sacar_del_grupo)
        m.add_separator()
        m.add_command(label="Ver la ficha", command=self._ficha_seguimiento)
        m.add_command(label="Generar el informe completo", command=self._informe_seguido)
        m.add_command(label="Quitar de la lista", command=self._quitar_seguimiento)
        m.add_separator()
        m.add_command(label="Marcar todos", command=lambda: self._elegir_todos(True))
        m.add_command(label="Vaciar la lista de seguimiento…", command=self._vaciar_seguimiento)

    def _vista_seguimiento(self, vista: str) -> None:
        """Vencimientos o agenda de la semana de la lista (o del grupo que se está viendo), en el navegador."""
        grupo = self._grupo_elegido()
        if not self.lista_seguimiento.del_grupo(grupo):
            messagebox.showinfo("Lista vacía", "Agregá expedientes a la lista para ver sus vencimientos y su agenda.")
            return
        try:
            destino = seguimiento.guardar_vista(self.lista_seguimiento, self._carpeta("seguimiento"), vista, grupo)
        except OSError as e:
            messagebox.showwarning("No se pudo guardar", str(e))
            return
        self._registro(f"{'Vencimientos' if vista == 'vencimientos' else 'Agenda de la semana'}: {destino}")
        abrir_en_sistema(destino)

    def _informe_seguido(self) -> None:
        elegidos = self._seguidos_elegidos()
        if not elegidos or (self.hilo and self.hilo.is_alive()):
            return
        self.modos.select(0)
        self.txt_expedientes.delete("1.0", "end")
        self.txt_expedientes.insert("1.0", "\n".join(s.expediente for s in elegidos))
        self.var_tipo.set(TIPO_AUTOMATICO)
        self._generar()

    def _nuevo_grupo(self) -> None:
        nombre = simpledialog.askstring("Grupo nuevo", "Nombre del grupo (p. ej. «Universidades»):", parent=self)
        if not nombre or not nombre.strip():
            return
        self.var_seg_grupo.set(self.lista_seguimiento.crear_grupo(nombre))
        self._guardar_seguimiento()

    def _renombrar_grupo(self) -> None:
        grupo = self._grupo_elegido()
        if not grupo:
            messagebox.showinfo("Renombrar grupo", "Elegí arriba el grupo que querés renombrar.")
            return
        nuevo = simpledialog.askstring("Renombrar grupo", "Nombre nuevo:", initialvalue=grupo, parent=self)
        if not nuevo or nuevo.strip() == grupo:
            return
        try:
            self.var_seg_grupo.set(self.lista_seguimiento.renombrar_grupo(grupo, nuevo))
        except ValueError as e:
            messagebox.showwarning("Renombrar grupo", str(e))
            return
        self._guardar_seguimiento()

    def _borrar_grupo(self) -> None:
        grupo = self._grupo_elegido()
        if not grupo:
            messagebox.showinfo("Borrar grupo", "Elegí arriba el grupo que querés borrar.")
            return
        if messagebox.askyesno("Borrar grupo", f"¿Borrar el grupo «{grupo}»? Sus expedientes siguen en la lista."):
            self.lista_seguimiento.borrar_grupo(grupo)
            self.var_seg_grupo.set(TODOS_LOS_SEGUIDOS)
            self._guardar_seguimiento()

    def _ficha_seguimiento(self) -> None:
        elegidos = self._seguidos_elegidos()
        s = elegidos[0] if elegidos else None
        if s and s.foto and s.foto.get("url"):
            webbrowser.open(s.foto["url"])
        elif s:
            messagebox.showinfo("Sin revisar", "Todavía no se revisó este expediente: presioná «Revisar novedades».")

    def _revisar_seguimiento(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        if self._permitir_busqueda(usa_diputados=True) is None:
            return
        grupo = self._grupo_elegido()
        elegidos = self.lista_seguimiento.del_grupo(grupo)
        if not elegidos:
            messagebox.showinfo("Lista vacía", f"El grupo «{grupo}» no tiene expedientes." if grupo else
                                "Agregá al menos un expediente a la lista de seguimiento.")
            return
        opciones = OpcionesSeguimiento(buscar_reuniones=self.var_seg_reuniones.get(),
                                       buscar_relacionados=self.var_seg_relacionados.get(),
                                       incluir_asesores=self.var_asesores.get(),
                                       formatos=("html", "md") if self.var_seg_archivo.get() else (),
                                       carpeta_salida=self._carpeta("seguimiento"))
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Revisión de seguimiento ({len(elegidos)} expedientes"
                       + (f", grupo «{grupo}»)" if grupo else ")"))
        self._ocupado(True)
        self.hilo = threading.Thread(target=self._trabajo_seguimiento, args=(opciones, grupo), daemon=True)
        self.hilo.start()

    def _trabajo_seguimiento(self, opciones: OpcionesSeguimiento, grupo: str | None = None) -> None:
        cliente = self._nuevo_cliente()
        self._trabajo_simple(lambda av: revisar(self.lista_seguimiento, cliente, opciones, av, grupo=grupo),
                             "la revisión del seguimiento", opciones.carpeta_salida, cliente, "Revisión cancelada.")

    def _filas_elegidas(self) -> list[tuple]:
        """(ident, enlace a la ficha) de las filas elegidas en «Expedientes» (búsqueda por tema o asuntos entrados)."""
        sel = sorted(int(i) for i in self._filas_exp_elegidas())
        if isinstance(self.actual, ResultadoTematico):
            return [(self.actual.items[i].hallazgo.ident, self.actual.items[i].url) for i in sel]
        if isinstance(self.actual, asuntos_entrados.ResultadoAsuntos):
            return [(self._ae_lista[i].ident, self._ae_lista[i].url_ficha) for i in sel if i < len(self._ae_lista)]
        return []

    def _filas_exp_elegidas(self) -> list[str]:
        """Las filas marcadas con la casilla o, si no hay ninguna, las elegidas con el mouse."""
        visibles = set(self.arbol_expedientes.get_children())     # lo que el filtro esconde no cuenta
        return [i for i in self._marcados_exp if i in visibles] or list(self.arbol_expedientes.selection())

    def _pintar_marcas_exp(self) -> None:
        a = self.arbol_expedientes
        filas = a.get_children()
        for iid in filas:
            a.set(iid, "marca", MARCA_SI if iid in self._marcados_exp else MARCA_NO)
        a.heading("marca", text=MARCA_SI if filas and all(i in self._marcados_exp for i in filas) else MARCA_NO)

    def _alternar_marca_exp(self, fila: str) -> None:
        if fila:
            self._marcados_exp ^= {fila}
            self._pintar_marcas_exp()

    def _marcar_todos_exp(self, todos: bool | None = None) -> None:
        filas = set(self.arbol_expedientes.get_children())
        if todos is None:
            todos = self._marcados_exp != filas
        self._marcados_exp = filas if todos else set()
        self._pintar_marcas_exp()

    def _clic_expedientes(self, evento):
        """Clic en la casilla: marca o desmarca (con Mayús, un tramo). En el resto de la fila, la elige."""
        a = self.arbol_expedientes
        if a.identify_region(evento.x, evento.y) != "cell" or a.identify_column(evento.x) != "#1":
            return None
        fila = a.identify_row(evento.y)
        filas = list(a.get_children())
        if evento.state & 0x1 and self._ancla_exp in filas and fila:
            i, j = sorted((filas.index(self._ancla_exp), filas.index(fila)))
            self._marcados_exp |= set(filas[i:j + 1])
            self._pintar_marcas_exp()
        else:
            self._alternar_marca_exp(fila)
            self._ancla_exp = fila
        return "break"

    def _menu_masa(self, evento, fila: str) -> None:
        """Clic derecho en una fila de la búsqueda en masa: abrir cada enlace de la fila, leer el texto, copiar."""
        res = self.actual
        item = res.filas[int(fila)]
        menu = tk.Menu(self, tearoff=False)
        for nombre in res.enlaces:
            urls = item.enlaces.get(nombre) or ([item.url] if nombre == "Enlace" and item.url else [])
            for k, url in enumerate(urls, 1):
                etiqueta = f"Abrir {nombre.lower()}" + (f" ({k} de {len(urls)})" if len(urls) > 1 else "")
                menu.add_command(label=etiqueta, command=lambda u=url: webbrowser.open(u))
        if not menu.index("end") is None:
            menu.add_separator()
        menu.add_command(label="Ver el texto de la reunión…", command=lambda: self._ver_texto_masa(item),
                         state="normal" if item.detalle else "disabled")
        todos = [u for nombre in res.enlaces for u in (item.enlaces.get(nombre) or [])] or ([item.url] if item.url else [])
        menu.add_command(label="Copiar los enlaces", state="normal" if todos else "disabled",
                         command=lambda: (self.clipboard_clear(), self.clipboard_append("\n".join(todos))))
        menu.tk_popup(evento.x_root, evento.y_root)

    def _ver_texto_masa(self, item) -> None:
        """El texto completo de la nota (o de las notas) de la reunión, en una ventana."""
        v = tk.Toplevel(self)
        v.title("Texto de la reunión")
        v.transient(self)
        v.geometry("720x460")
        marco = ttk.Frame(v, padding=10)
        marco.pack(fill="both", expand=True)
        cabecera = " · ".join(x for x in (item.valores[0], item.valores[4] if len(item.valores) > 4 else "") if x)
        ttk.Label(marco, text=cabecera, style="Rotulo.TLabel", wraplength=680).pack(anchor="w")
        caja = tk.Text(marco, wrap="word", font=self.f_normal, relief="flat", bg=P["papel"], fg=P["tinta"], padx=10,
                       pady=8, highlightthickness=1, highlightbackground=P["linea"])
        caja.pack(fill="both", expand=True, pady=(6, 6))
        caja.insert("1.0", item.detalle)
        caja.configure(state="disabled")
        ttk.Button(marco, text="Cerrar", command=v.destroy).pack(anchor="e")

    def _menu_expedientes(self, evento) -> None:
        fila = self.arbol_expedientes.identify_row(evento.y)
        if fila and isinstance(self.actual, busqueda_masa.ResultadoMasa):
            self.arbol_expedientes.selection_set(fila)
            self._menu_masa(evento, fila)
            return
        if fila:
            if not self._marcados_exp and fila not in self.arbol_expedientes.selection():
                self.arbol_expedientes.selection_set(fila)
            self.menu_expediente.tk_popup(evento.x_root, evento.y_root)

    def _accion_expediente(self, que: str) -> None:
        if isinstance(self.actual, busqueda_masa.ResultadoMasa):       # la lista no son expedientes: se abre el enlace
            elegidas = [self.actual.filas[int(i)] for i in sorted(self.arbol_expedientes.selection(), key=int)]
            if elegidas and que == "ficha" and elegidas[0].url:
                webbrowser.open(elegidas[0].url)
            elif elegidas and que == "copiar":
                self.clipboard_clear()
                self.clipboard_append("\n".join(x.url for x in elegidas if x.url))
            return
        filas = self._filas_elegidas()
        if not filas:
            if que == "seguir":
                messagebox.showinfo("Elegí expedientes", "Marcá con la casilla ☐ uno o más expedientes de la lista "
                                                         "«Expedientes» de la derecha.")
            return
        ident, url = filas[0]
        if que == "ficha":
            webbrowser.open(url)
        elif que == "copiar":
            self.clipboard_clear()
            self.clipboard_append("\n".join(x.corto for x, _u in filas))
        elif que == "seguir":
            idents = [x for x, _u in filas]
            self._sumar_a_seguimiento([x.corto for x in idents], {x.corto: x.tipo for x in idents})
        elif que == "informe":
            if self.hilo and self.hilo.is_alive():
                messagebox.showinfo("Consulta en curso", "Esperá a que termine la consulta actual.")
                return
            self.modos.select(0)
            self.txt_expedientes.delete("1.0", "end")
            self.txt_expedientes.insert("1.0", ident.corto)
            opcion = next((o for o in OPCIONES_TIPO if ident.tipo and o.startswith(ident.tipo + " ")), TIPO_AUTOMATICO)
            self.var_tipo.set(opcion)
            self._generar()

    # ---------------------------------------------------- asuntos entrados
    def _estado_asuntos(self) -> None:
        r = self.registro_ae
        if r.iniciado:
            cuando = f"{datetime.fromisoformat(r.revisado):%d/%m/%Y, %H:%M} h" if r.revisado else ""
            self.var_ae_info.set(f"⟳  Última revisión: {cuando} · DAE {r.ultimo_dae[0]}/{r.ultimo_dae[1]}")
        else:
            self.var_ae_info.set("")

    def _buscar_asuntos(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        if self._permitir_busqueda(usa_diputados=False) is None:
            return
        from .util import parsear_fecha
        desde = parsear_fecha(self.var_ae_desde.get().strip())
        if desde is None:
            messagebox.showinfo("Fecha", "Escribí la fecha de partida como dd/mm/aaaa, por ejemplo 01/10/2026.")
            return
        r = self.registro_ae
        if r.iniciado and r.desde and desde.isoformat() != r.desde:
            if not messagebox.askyesno("Empezar de nuevo", f"La revisión venía desde el {fmt_fecha(date.fromisoformat(r.desde))}. "
                                                           f"¿Empezar de nuevo desde el {fmt_fecha(desde)}?"):
                return
            r.ultimo_dae, r.desde = None, None
        profundidad = asuntos_entrados.profundidad_de(self.var_ae_sin_dae.get(), self.var_ae_ov_p.get())
        self.cancelar.clear()
        self._registro("— Asuntos entrados")
        self._ocupado(True)

        def trabajo():
            cliente = self._nuevo_cliente()
            self._trabajo_simple(
                lambda av: asuntos_entrados.revisar(cliente, r, None if r.iniciado else desde, av,
                                                    profundidad=profundidad),
                "la búsqueda de asuntos entrados", self._carpeta("asuntos"), cliente, "Consulta cancelada.")

        self.hilo = threading.Thread(target=trabajo, daemon=True)
        self.hilo.start()

    def _ver_ultimos_asuntos(self) -> None:
        r = self.registro_ae
        if not r.iniciado:
            messagebox.showinfo("Sin revisiones", "Todavía no se buscaron asuntos entrados.")
            return
        daes = [f"{r.ultimo_dae[0]}/{r.ultimo_dae[1]}"]
        self._mostrar(asuntos_entrados.ResultadoAsuntos(list(r.ultimos_asuntos), daes, r.desde))

    def _filtro_asuntos(self, asuntos: list | None = None) -> list:
        tipos = {codigo for codigo, var in self.vars_ae_tipos.items() if var.get()}
        origen = self.var_ae_origen.get()
        return asuntos_entrados.filtrar(self.actual.asuntos if asuntos is None else asuntos,
                                        None if len(tipos) == len(TIPOS_TEMA) else tipos,
                                        None if origen == TODOS_ORIGENES else origen.split(" ")[0],
                                        self.var_ae_texto.get())

    def _texto_filtros_asuntos(self) -> str:
        partes = []
        tipos = [nombre for codigo, nombre in TIPOS_TEMA if self.vars_ae_tipos[codigo].get()]
        if len(tipos) != len(TIPOS_TEMA):
            partes.append("tipos: " + ", ".join(tipos).lower())
        if self.var_ae_origen.get() != TODOS_ORIGENES:
            partes.append("origen: " + self.var_ae_origen.get())
        if self.var_ae_texto.get().strip():
            partes.append(f"palabras: {self.var_ae_texto.get().strip()}")
        return "; ".join(partes)

    def _informe_asuntos(self, res) -> None:
        """Con la casilla marcada, guarda el informe de lo que muestran los filtros (Word y HTML)."""
        from . import informe_asuntos
        try:
            informe_asuntos.escribir(res, self._filtro_asuntos(res.asuntos), self._carpeta("asuntos"),
                                     formatos=("docx", "html", "pdf"), filtros=self._texto_filtros_asuntos())
            self._registro("Informe de asuntos entrados: " + ", ".join(str(p) for p in res.archivos.values()))
            self.btn_pdf.state(["!disabled"] if "pdf" in res.archivos else ["disabled"])
        except OSError as e:
            messagebox.showwarning("No se pudo guardar el informe", str(e))

    def _refiltrar_asuntos(self) -> None:
        if isinstance(self.actual, asuntos_entrados.ResultadoAsuntos):
            self._mostrar_asuntos(self.actual)

    def _mostrar_asuntos(self, r) -> None:
        self._estado_asuntos()
        self._pestanias_visibles(True)
        lista = self._ae_lista = self._filtro_asuntos()
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Asuntos entrados\n", "suave")
        t.insert("end", (f"Desde el {fmt_fecha(date.fromisoformat(r.desde))}" if r.desde else "Asuntos nuevos") + "\n",
                 "numero")
        t.insert("end", asuntos_entrados.resumen(r, len(lista)) + "\n", "extracto")
        if lista:
            t.insert("end", "Por tipo\n", "rotulo")
            conteo: dict[str, int] = {}
            for a in lista:
                nombre = asuntos_entrados.TIPOS.get(a.tipo, "Otros")
                conteo[nombre] = conteo.get(nombre, 0) + 1
            for nombre, k in sorted(conteo.items(), key=lambda x: -x[1]):
                t.insert("end", f"• {nombre}: {k}\n", "vineta")
            t.insert("end", "\nLa lista está en la pestaña «Expedientes»: marcá con ☐ los que quieras y sumalos "
                            "al seguimiento con el clic derecho.\n", ("vineta", "suave"))
        for aviso in r.advertencias:
            t.insert("end", f"• {aviso}\n", ("vineta", "suave"))
        t.configure(state="disabled")
        a = self.arbol_expedientes
        self._encabezados_exp()
        a.heading("etapa", text="Entrada")
        a.configure(displaycolumns=("marca", "exp", "tipo", "etapa", "giro", "extracto"))
        a.delete(*a.get_children())
        for i, x in enumerate(lista):
            a.insert("", "end", iid=str(i), values=(MARCA_NO, x.expediente, x.tipo, fmt_fecha(x.fecha_d),
                                                    ", ".join(x.giros) or "—", x.extracto))
        # La fecha de Mesa de Entradas siempre entera: el ancho se mide con la fuente real (no se recorta).
        from tkinter import font as tkfont
        ancho_fecha = max(tkfont.nametofont("TkDefaultFont").measure(t) for t in ("00/00/0000", "Entrada")) + 24
        a.column("etapa", width=ancho_fecha, minwidth=ancho_fecha, stretch=False)       # solo la fecha: no hace falta colapsarla
        a.heading("etapa", text="Entrada")
        self._ajustar_columnas(a, ("giro", "extracto"))
        self._marcados_exp = set()
        self._pintar_marcas_exp()
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(self.arbol_expedientes.master if lista else 0)

    # ------------------------------------------------------- modo temático
    def _actualizar_combo_ejes(self) -> None:
        self.combo_eje.configure(values=[SIN_EJE] + [e.nombre for e in self.ejes])

    def _eje_elegido(self, _evento=None) -> None:
        eje = buscar_eje(self.var_eje.get(), self.ejes)
        if not eje:
            return
        self.var_palabras.set(", ".join(eje.palabras))
        self.var_excluir.set(", ".join(eje.excluir))
        self.var_modo.set(eje.modo)
        nombre = nombre_comision(config.COMISIONES.get(eje.comision_id, "")) if eje.comision_id else ""
        self.var_comision.set(nombre if nombre in self.comisiones_por_nombre else CUALQUIER_COMISION)

    def _guardar_eje(self) -> None:
        palabras = separar_palabras(self.var_palabras.get())
        if not palabras:
            messagebox.showinfo("Sin palabras", "Escribí las palabras clave del eje antes de guardarlo.")
            return
        actual = self.var_eje.get()
        nombre = simpledialog.askstring("Guardar eje temático", "Nombre del eje:", parent=self,
                                        initialvalue="" if actual == SIN_EJE else actual)
        if not nombre or not nombre.strip():
            return
        nombre = nombre.strip()
        nuevo = Eje(nombre, palabras, self.var_modo.get(), separar_palabras(self.var_excluir.get()),
                    self.comisiones_por_nombre.get(self.var_comision.get()))
        existente = buscar_eje(nombre, self.ejes)
        if existente and not messagebox.askyesno("Reemplazar eje", f"Ya existe el eje «{nombre}». ¿Reemplazarlo?"):
            return
        self.ejes = [e for e in self.ejes if e is not existente] + [nuevo]
        guardar_ejes(self.ejes)
        self._actualizar_combo_ejes()
        self.var_eje.set(nombre)

    def _borrar_eje(self) -> None:
        eje = buscar_eje(self.var_eje.get(), self.ejes)
        if not eje:
            return
        if messagebox.askyesno("Borrar eje", f"¿Borrar el eje «{eje.nombre}»?"):
            self.ejes = [e for e in self.ejes if e is not eje]
            guardar_ejes(self.ejes)
            self._actualizar_combo_ejes()
            self.var_eje.set(SIN_EJE)

    def _cargar_senadores(self) -> None:
        """Al abrir la lista de autores o de bloques, la trae del sitio (una vez por sesión)."""
        if self.lista_autores or self._cargando_senadores:
            return
        self._cargando_senadores = True
        self.combo_autor.configure(values=[CARGANDO])
        self.combo_bloque.configure(values=[CARGANDO])

        def trabajo():
            try:
                cliente = self._nuevo_cliente()
                todos = senadores.bloques(cliente)
                self.cola.put(("senadores", "", {"autores": senadores.con_integrantes(senadores.autores(cliente), todos),
                                                 "bloques": todos}))
            except Exception as e:  # noqa: BLE001
                self.cola.put(("log", f"No se pudo traer la lista de senadores: {mensaje_de_error(e)}", {}))
                self.cola.put(("senadores", "", {"autores": [], "bloques": {}}))

        threading.Thread(target=trabajo, daemon=True).start()

    def _autores_elegidos(self):
        """(autores, bloque) elegidos; (None, None) si lo escrito no se puede resolver."""
        bloque = self.var_bloque.get()
        if bloque and bloque not in (CUALQUIER_BLOQUE, CARGANDO) and bloque in self.lista_bloques:
            return list(self.lista_bloques[bloque]), bloque
        texto = self.var_autor.get().strip()
        if not texto or texto in (CUALQUIER_AUTOR, CARGANDO):
            return [], None
        if not self.lista_autores:
            messagebox.showinfo("Autor", "Abrí la lista de autores para traerla del sitio y elegí el senador.")
            return None, None
        elegido = next((s for s in self.lista_autores if f"{s.legible} ({s.id})" == texto), None)
        hallados = [elegido] if elegido else senadores.buscar_senador(texto, self.lista_autores)
        if len(hallados) != 1:
            opciones = "\n".join(f"{s.legible} ({s.id})" for s in hallados[:12])
            messagebox.showinfo("Autor", f"«{texto}» coincide con {len(hallados)} senadores."
                                         + (f"\n\n{opciones}\n\nElegí uno de la lista." if hallados else
                                            " Revisá el apellido."))
            return None, None
        return hallados, None

    def _generar_tematico(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        if self._permitir_busqueda(usa_diputados=False) is None:
            return
        palabras = separar_palabras(self.var_palabras.get())
        comision_id = self.comisiones_por_nombre.get(self.var_comision.get())
        autores, bloque = self._autores_elegidos()
        if autores is None:
            return
        if not palabras and not comision_id and not autores:
            messagebox.showinfo("Falta el tema", "Elegí un eje, escribí al menos una palabra clave, o elegí una "
                                                 "comisión, un senador o un bloque.")
            return
        try:
            desde, hasta = int(self.var_desde.get()), int(self.var_hasta.get())
        except ValueError:
            messagebox.showwarning("Años", "Los años tienen que ser números, por ejemplo 2025 y 2026.")
            return
        hoy = datetime.now().year
        if not 1983 <= desde <= hasta <= hoy:
            messagebox.showwarning("Años", f"Revisá los años: entre 1983 y {hoy}, y el primero no mayor que el segundo.")
            return
        tipos = {codigo for codigo, var in self.vars_tipos.items() if var.get()}
        if not tipos:
            messagebox.showinfo("Tipos", "Marcá al menos un tipo de proyecto.")
            return
        formatos = tuple(f for f, v in (("docx", self.var_t_docx), ("html", self.var_t_html),
                                        ("xlsx", self.var_t_xlsx), ("pdf", self.var_t_pdf)) if v.get())
        if not formatos:
            messagebox.showinfo("Formato", "Marcá Word, HTML o Excel.")
            return
        consultas = (hasta - desde + 1) * max(1, len(palabras) if self.var_modo.get() == "alguna" else 1)
        if consultas > 24 and not messagebox.askyesno(
                "Búsqueda amplia", f"La búsqueda hace unas {consultas} consultas al sitio y puede tardar varios "
                                   "minutos. ¿Continuar?"):
            return
        origen = self.var_origen.get()
        eje = self.var_eje.get()
        consulta = Consulta(
            palabras=palabras, modo=self.var_modo.get(), excluir=separar_palabras(self.var_excluir.get()),
            anio_desde=desde, anio_hasta=hasta, origen=None if origen == TODOS_ORIGENES else origen.split(" ")[0],
            tipos=None if tipos == {c for c, _ in TIPOS_TEMA} else tipos, comision_id=comision_id,
            eje=None if eje == SIN_EJE or not buscar_eje(eje, self.ejes) else eje,
            autores=autores, bloque=bloque,
        )
        opciones = OpcionesTematicas(
            detallar=(self.var_detallar.get() or self.var_reuniones_tema.get() or self.var_individuales.get()
                      or self.var_sumario.get()),
            buscar_reuniones=self.var_reuniones_tema.get(), informes_individuales=self.var_individuales.get(),
            incluir_sumario=self.var_sumario.get(),
            formatos=formatos, carpeta_salida=self._carpeta("tema"),
        )
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Nueva búsqueda temática: {consulta.titulo()}")
        self._ocupado(True)
        self.hilo = threading.Thread(target=self._trabajo_tematico, args=(consulta, opciones), daemon=True)
        self.hilo.start()

    def _trabajo_tematico(self, consulta: Consulta, opciones: OpcionesTematicas) -> None:
        cliente = self._nuevo_cliente()
        self._trabajo_simple(lambda av: generar_tematico(consulta, opciones, cliente, av), "el informe temático",
                             opciones.carpeta_salida, cliente, "Consulta cancelada.")

    # --------------------------------------------------------- búsqueda en masa
    def _buscar_masa(self) -> None:
        if self.hilo and self.hilo.is_alive():
            return
        if self._permitir_busqueda(usa_diputados=False) is None:
            return
        hoy = date.today()
        desde = parsear_fecha(self.var_mb_desde.get().strip()) if self.var_mb_desde.get().strip() else date(hoy.year, 1, 1)
        hasta = parsear_fecha(self.var_mb_hasta.get().strip()) if self.var_mb_hasta.get().strip() else hoy
        if desde is None or hasta is None or desde > hasta:
            messagebox.showinfo("Período", "Escribí las fechas como dd/mm/aaaa, la primera no posterior a la segunda. "
                                           "Por ejemplo: 01/01/2026 a 31/12/2026.")
            return
        que = self.var_masa.get()
        usa = self.CAMPOS_MASA.get(que, set())
        elegido = self.var_mb_tipo.get()
        tipo = None if elegido == self.TODOS_MB or "tipo" not in usa else elegido.split(" — ")[0]
        ambito = self.var_mb_ambito.get()
        comision = self.var_mb_comision.get()
        filtros = busqueda_masa.Filtros(
            que=que, desde=desde, hasta=hasta,
            palabras=self.var_mb_palabras.get().strip() if "palabras" in usa else "",
            tipo=tipo, ambito=None if ambito == self.TODOS_MB or "ambito" not in usa else ambito,
            comision_id=self.comisiones_por_nombre.get(comision) if "comision" in usa else None,
            incluir_asesores=self.var_mb_asesores.get(),
            numero=self.var_mb_numero.get().strip() if "numero" in usa else "",
            juntar=self.var_mb_juntar.get(), con_texto=self.var_mb_texto.get(),
            solo_con_vt=self.var_mb_vt.get() and "vt" in usa,
            expediente=self.var_mb_expediente.get().strip() if "expediente" in usa else "",
            resultado="" if self.var_mb_resultado.get() == self.TODOS_MB or "resultado" not in usa
            else self.var_mb_resultado.get(),
            mas_nuevas_primero=self.var_mb_nuevas.get())
        formatos = tuple(f for f, v in self.vars_masa_formatos.items() if v.get())
        if not formatos:
            messagebox.showinfo("Formato", "Marcá Excel, CSV, HTML o PDF (el enlace «Formatos» de abajo del botón).")
            return
        carpeta = self._carpeta("masa")
        self._guardar_preferencias()
        self.cancelar.clear()
        self._registro(f"— Búsqueda en masa: {que}")
        self._ocupado(True)

        def trabajo():
            cliente = self._nuevo_cliente()

            def accion(av):
                res = busqueda_masa.buscar(cliente, filtros, av)
                av("etapa", "Guardando los archivos…")
                busqueda_masa.escribir(res, carpeta, formatos)
                return res
            self._trabajo_simple(accion, f"la búsqueda de {que.lower()}", carpeta, cliente, "Consulta cancelada.")

        self.hilo = threading.Thread(target=trabajo, daemon=True)
        self.hilo.start()

    COLUMNAS_LISTA = ("exp", "tipo", "etapa", "giro", "extracto")

    def _encabezados_exp(self, masa: list[str] | None = None) -> None:
        """Títulos y medidas de la lista «Expedientes»: los de siempre o, en la búsqueda en masa, los de sus columnas."""
        a = self.arbol_expedientes
        if masa is None:
            for col, titulo, ancho in (("exp", "Expediente", 120), ("tipo", "Tipo", 56)):
                a.heading(col, text=titulo)
                a.column(col, width=ancho, minwidth=ancho, stretch=False)
            a.heading("giro", text="Giro")
            a.heading("extracto", text="Extracto")
            return
        for col, titulo in zip(self.COLUMNAS_LISTA, masa):
            a.heading(col, text=titulo)
        a.column("exp", width=96, minwidth=96, stretch=False)
        a.column("tipo", width=110, minwidth=80, stretch=False)

    def _mostrar_masa(self, r) -> None:
        self._pestanias_visibles(True)
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        t.insert("end", "Búsqueda en masa\n", "suave")
        t.insert("end", r.que + "\n", "numero")
        t.insert("end", r.texto + "\n", "extracto")
        t.insert("end", "Criterios de búsqueda\n", "rotulo")
        for clave, valor in r.criterios:
            t.insert("end", f"{clave}: ", ("vineta", "etiqueta"))
            t.insert("end", valor + "\n")
        for rotulo, pares in r.conteos:
            if not pares:
                continue
            t.insert("end", rotulo + "\n", "rotulo")
            for categoria, n in pares[:15]:
                t.insert("end", f"• {categoria}: {n}\n", "vineta")
            if len(pares) > 15:
                t.insert("end", f"…y {len(pares) - 15} más en el Excel.\n", ("vineta", "suave"))
        if r.filas:
            t.insert("end", "\nLa lista completa está en la pestaña «Expedientes»; doble clic abre el enlace de la fila.\n",
                     ("vineta", "suave"))
        for aviso in r.advertencias:
            t.insert("end", f"• {aviso}\n", ("vineta", "suave"))
        t.configure(state="disabled")
        a = self.arbol_expedientes
        a.delete(*a.get_children())
        mostradas = r.pantalla[:len(self.COLUMNAS_LISTA)]
        self._encabezados_exp([r.columnas[i] for i in mostradas])
        for i, fila in enumerate(r.filas):
            valores = [fila.valores[k] for k in mostradas] + [""] * (len(self.COLUMNAS_LISTA) - len(mostradas))
            a.insert("", "end", iid=str(i), values=(MARCA_NO, *valores))
        a.configure(displaycolumns=self.COLUMNAS_LISTA[:len(mostradas)])
        # Se estira la columna del texto de la nota (si la lista la trae) y, si no, la última.
        estirada = next((k for k, i in enumerate(mostradas) if r.columnas[i] == "Texto"), len(mostradas) - 1)
        self._ajustar_columnas(a, (self.COLUMNAS_LISTA[estirada],))
        self._marcados_exp = set()
        for formato, boton in (("docx", self.btn_word), ("html", self.btn_html), ("xlsx", self.btn_excel)):
            boton.state(["!disabled"] if formato in r.archivos else ["disabled"])
        self.btn_ficha.state(["disabled"])
        self.btn_copiar.state(["!disabled"])
        self.pestanias.select(self.arbol_expedientes.master if r.filas else 0)

    def _enlace(self, texto: str, url: str | None, estilo: str | None = None) -> None:
        t = self.txt_resumen
        if not url:
            t.insert("end", texto, estilo or ())
            return
        etiqueta = f"enlace{len(self._enlaces)}"
        self._enlaces[etiqueta] = url
        t.insert("end", texto, ((estilo,) if estilo else ()) + ("enlace", etiqueta))
        t.tag_bind(etiqueta, "<Button-1>", lambda _e, u=url: webbrowser.open(u))

    def _escribir_resumen(self, r) -> None:
        f, s = r.ficha, r.situacion
        t = self.txt_resumen
        t.configure(state="normal")
        t.delete("1.0", "end")
        self._enlaces.clear()
        if r.od:
            t.insert("end", f"Orden del Día N° {r.od}\n", "numero")
            t.insert("end", "Integrada por ", "suave")
            for fragmento in integrantes_od(r):
                self._enlace(fragmento.texto, fragmento.url)
            t.insert("end", "\n" + texto_od(r) + "\n", "suave")
            t.insert("end", f.id.corto + "\n", "situacion")
        else:
            t.insert("end", f.id.corto + "\n", "numero")
        t.insert("end", descripcion(f) + "\n", "suave")
        if f.extracto:
            t.insert("end", f.extracto + "\n", "extracto")
        t.insert("end", "Situación actual\n", "rotulo")
        color = COLOR_NIVEL.get(s.nivel)
        t.insert("end", s.titulo + "\n", f"situacion_{color}" if color else "situacion")
        for d in s.detalle:
            t.insert("end", f"• {d}\n", "vineta")
        for d in s.contraste:
            t.insert("end", f"• {d}\n", ("vineta", "suave"))
        if s.pasos:
            linea = "   ".join(f"{MARCA_PASO[p.estado]} {p.nombre}" for p in s.pasos)
            t.insert("end", linea + "\n", ("vineta", "suave"))
        if s.caducidad:
            etiqueta = "Caducidad registrada" if s.caducidad.registrada else "Caducidad estimada"
            t.insert("end", f"{etiqueta}: {fmt_fecha(s.caducidad.fecha)}. ", "vineta")
            t.insert("end", s.caducidad.fundamento + "\n", ("vineta", "suave"))

        t.insert("end", "Datos del expediente\n", "rotulo")
        for etiqueta, linea in datos_generales(f):
            t.insert("end", f"{etiqueta}: ", ("vineta", "etiqueta"))
            for fragmento in linea:
                self._enlace(fragmento.texto, fragmento.url)
            t.insert("end", "\n")
        if r.mensaje is not None:
            t.insert("end", "Comunicación del Poder Ejecutivo\n", "rotulo")
            for linea in lineas_mensaje(r):
                t.insert("end", linea + "\n", "vineta")
            if comunicaciones.es_dispositiva(r):
                t.insert("end", "Clic derecho en este texto: sumar la comunicación y sus expedientes al seguimiento.\n",
                         ("vineta", "suave"))
        dip = datos_diputados(f) + datos_diputados_hcdn(r)
        if dip:
            t.insert("end", titulo_etapa_diputados(r) + "\n", "rotulo")
            for etiqueta, linea in dip:
                t.insert("end", f"{etiqueta}: ", ("vineta", "etiqueta"))
                for fragmento in linea:
                    self._enlace(fragmento.texto, fragmento.url)
                t.insert("end", "\n")

        t.insert("end", f"Reuniones de comisión en que se trató ({len(r.reuniones)})\n", "rotulo")
        if not r.reuniones:
            t.insert("end", "No se encontraron reuniones publicadas.\n" if r.busqueda.realizada
                     else "No se buscaron reuniones.\n", ("vineta", "suave"))
        for reunion in r.reuniones:
            t.insert("end", f"{fmt_fecha(reunion.fecha)}  ", "vineta")
            self._enlace(reunion.titulo, reunion.url)
            t.insert("end", f"  ({reunion.tipo})")
            for d in reunion.versiones:
                t.insert("end", "  ")
                self._enlace("VT", d.url)
            for v in reunion.videos:
                t.insert("end", "  ")
                self._enlace("Video", v)
            t.insert("end", "\n")
        if r.relacionados:
            t.insert("end", f"Expedientes relacionados ({len(r.relacionados)})\n", "rotulo")
            for e, rel, sit in filas_relacionados(r):
                t.insert("end", "", "vineta")
                self._enlace(e.texto, e.url)
                t.insert("end", f"  {rel}. {sit}\n", "vineta")
        sesiones = sesiones_votadas(r)
        if sesiones:
            t.insert("end", "Votaciones en el recinto\n", "rotulo")
            for sv in sesiones:
                t.insert("end", f"{sv.fecha}  ", ("vineta", "etiqueta"))
                t.insert("end", " ".join(sv.lineas), "vineta")
                for fr in sv.enlaces:
                    t.insert("end", "  ")
                    self._enlace(fr.texto, fr.url)
                t.insert("end", "\n")
        if r.convocadas:
            t.insert("end", "Próximas reuniones convocadas\n", "rotulo")
            for c in r.convocadas:
                t.insert("end", f"{fmt_fecha(c.fecha, c.fecha_texto)} {c.hora}  ", "vineta")
                self._enlace(f"{c.titulo} ({c.comision})", c.url)
                t.insert("end", "\n")
        if r.advertencias:
            t.insert("end", "Avisos\n", "rotulo")
            for a in r.advertencias:
                t.insert("end", f"• {a}\n", ("vineta", "suave"))
        t.configure(state="disabled")

    def _llenar_reuniones(self, r) -> None:
        a = self.arbol_reuniones
        a.delete(*a.get_children())
        for i, reunion in enumerate(r.reuniones):
            docs = []
            if reunion.versiones:
                docs.append("VT")
            if reunion.videos:
                docs.append("video")
            if reunion.otros_archivos:
                docs.append(f"{len(reunion.otros_archivos)} archivo(s)")
            titulo = reunion.titulo + (f"  ·  {comisiones_texto(reunion.comisiones)}" if reunion.comisiones else "")
            a.insert("", "end", iid=str(i), values=(fmt_fecha(reunion.fecha), titulo, reunion.tipo,
                                                     ", ".join(docs) or "—"))

    def _llenar_tramite(self, r) -> None:
        a = self.arbol_tramite
        a.delete(*a.get_children())
        self._urls_tramite: dict[str, str] = {}
        f = r.ficha
        if f.giros:
            g_id = a.insert("", "end", text="", values=("Giros a comisiones", "", ""), open=True, tags=("grupo",))
            for g in f.giros:
                a.insert(g_id, "end", values=(f"{nombre_comision(g.comision)} (orden {g.orden or '—'})",
                                              fmt_fecha(g.ingreso), fmt_fecha(g.egreso, "en curso")))
        if f.ordenes_del_dia:
            o_id = a.insert("", "end", values=("Órdenes del Día del Senado", "", ""), open=True, tags=("grupo",))
            for od in f.ordenes_del_dia:
                iid = a.insert(o_id, "end", values=(f"N° {od.numero}", fmt_fecha(od.fecha), od.estado.capitalize()))
                if od.url_pdf or od.url:
                    self._urls_tramite[iid] = od.url_pdf or od.url
        sesiones = sesiones_votadas(r)
        if sesiones:
            v_id = a.insert("", "end", values=("Votaciones en el recinto", "", ""), open=True, tags=("grupo",))
            for sv in sesiones:
                iid = a.insert(v_id, "end", values=(" ".join(sv.lineas), sv.fecha, ""))
                if sv.enlaces:
                    self._urls_tramite[iid] = sv.enlaces[0].url
        if r.diputados is not None and r.diputados.tramite:
            d_id = a.insert("", "end", values=("Trámite según el sitio de Diputados", "", ""), open=False,
                            tags=("grupo",))
            for m in r.diputados.tramite:
                iid = a.insert(d_id, "end", values=(f"{m.camara}: {m.movimiento.rstrip(' -')}", fmt_fecha(m.fecha, ""),
                                                    m.resultado.capitalize()))
                self._urls_tramite[iid] = r.diputados.url
        if r.convocadas:
            c_id = a.insert("", "end", values=("Reuniones convocadas", "", ""), open=True, tags=("grupo",))
            for c in r.convocadas:
                iid = a.insert(c_id, "end", values=(f"{c.titulo} ({c.comision})",
                                                    f"{fmt_fecha(c.fecha, c.fecha_texto)} {c.hora}", c.lugar))
                self._urls_tramite[iid] = c.url
        for h in f.hitos + f.observaciones + f.anotaciones:
            if not a.exists("obs"):
                a.insert("", "end", iid="obs", values=("Hitos y observaciones de la ficha", "", ""), open=True,
                         tags=("grupo",))
            a.insert("obs", "end", values=(h, "", ""), tags=("secundario",))

    def _reunion_elegida(self):
        if not self.actual:
            return None
        sel = self.arbol_reuniones.selection()
        if not sel:
            return None
        return self.actual.reuniones[int(sel[0])]

    def _abrir_reunion(self, que: str) -> None:
        reunion = self._reunion_elegida()
        if not reunion:
            return
        if que == "nota":
            webbrowser.open(reunion.url)
        elif que == "vt":
            if reunion.versiones:
                webbrowser.open(reunion.versiones[0].url)
            else:
                messagebox.showinfo("Sin versión taquigráfica", "Esta reunión no tiene versión taquigráfica publicada.")
        elif que == "video":
            if reunion.videos:
                webbrowser.open(reunion.videos[0])
            else:
                messagebox.showinfo("Sin video", "Esta reunión no tiene video enlazado en su nota.")
        elif que == "copiar":
            self.clipboard_clear()
            self.clipboard_append(reunion.url)

    def _menu_contextual(self, evento) -> None:
        fila = self.arbol_reuniones.identify_row(evento.y)
        if fila:
            self.arbol_reuniones.selection_set(fila)
            self.menu_reunion.tk_popup(evento.x_root, evento.y_root)

    def _abrir_tramite(self, _evento=None) -> None:
        sel = self.arbol_tramite.selection()
        if sel and sel[0] in getattr(self, "_urls_tramite", {}):
            webbrowser.open(self._urls_tramite[sel[0]])

    def _abrir(self, formato: str) -> None:
        if self.actual and formato in self.actual.archivos:
            try:
                abrir_en_sistema(self.actual.archivos[formato])
            except OSError as e:
                messagebox.showerror("No se pudo abrir", str(e))

    def _ver_ficha(self) -> None:
        if self.actual:
            webbrowser.open(self.actual.ficha.url)

    def _copiar(self) -> None:
        if self.actual:
            self.clipboard_clear()
            if isinstance(self.actual, ResultadoTematico):
                texto = texto_resumen_tematico(self.actual)
            elif isinstance(self.actual, ResultadoSeguimiento):
                texto = markdown(self.actual)
            elif isinstance(self.actual, asuntos_entrados.ResultadoAsuntos):
                texto = asuntos_entrados.resumen(self.actual, len(self._ae_lista)) + "\n\n" + "\n".join(
                    f"{x.expediente} ({x.tipo}, {fmt_fecha(x.fecha_d)}): {x.extracto}" for x in self._ae_lista)
            elif isinstance(self.actual, busqueda_masa.ResultadoMasa):
                texto = self.actual.texto + "\n\n" + "\n".join(" · ".join(x.valores) for x in self.actual.filas)
            elif isinstance(self.actual, ResultadoSesion):
                texto = resumen_sesion(self.actual) + "\n\n" + "\n".join(
                    f"{x.asunto.orden}. {x.titulo} ({etiqueta_referencias(x) or 'sin número'}): "
                    + ("; ".join(f"{y.ficha.id.corto}: {y.situacion.titulo}" for y in x.resultados) or "—")
                    for x in self.actual.temas)
            else:
                texto = texto_resumen(self.actual)
            self.clipboard_append(texto)
            self.var_estado.set("Resumen copiado al portapapeles.")

    def _exportar_seguimiento(self, formato: str) -> None:
        """Guarda la lista (o el grupo que se está viendo) en Excel o PDF y la abre."""
        from .pdf import ErrorPDF
        grupo = self.var_seg_grupo.get()
        grupo = None if grupo == TODOS_LOS_SEGUIDOS else grupo
        lista = self.lista_seguimiento
        if not lista.del_grupo(grupo):
            messagebox.showinfo("Lista vacía", "No hay expedientes para exportar.")
            return
        try:
            destino = exportar_lista(lista, self._carpeta("seguimiento"), formato, grupo)
        except (OSError, ErrorPDF) as e:
            messagebox.showwarning("No se pudo exportar", str(e))
            return
        self._registro(f"Lista de seguimiento exportada: {destino}")
        abrir_en_sistema(destino)

    def _carpeta(self, modo: str) -> Path:
        """Subcarpeta de la carpeta de informes para los archivos de cada pestaña."""
        return Path(self.var_carpeta.get()).expanduser() / SUBCARPETAS[modo]

    def _abrir_carpeta(self) -> None:
        carpeta = Path(self.var_carpeta.get()).expanduser()
        carpeta.mkdir(parents=True, exist_ok=True)
        abrir_en_sistema(carpeta)

    def _abrir_diagnostico(self) -> None:
        carpeta = config.carpeta_app() / "diagnostico"
        carpeta.mkdir(parents=True, exist_ok=True)
        abrir_en_sistema(carpeta)

    def _abrir_configuracion(self) -> None:
        carpeta = config.carpeta_app()
        carpeta.mkdir(parents=True, exist_ok=True)
        abrir_en_sistema(carpeta)

    def _vaciar_cache(self) -> None:
        borrados = Cliente(carpeta_cache=config.carpeta_app() / "cache").vaciar_cache()
        messagebox.showinfo("Caché", f"Se borraron {borrados} páginas guardadas.")

    def _registro(self, mensaje: str) -> None:
        t = self.txt_registro
        t.configure(state="normal")
        t.insert("end", f"{datetime.now():%H:%M:%S}  {mensaje}\n")
        t.see("end")
        t.configure(state="disabled")

    def _config_correo(self) -> None:
        """Ventana para que cada usuario elija si recibe el resumen diario, a qué direcciones y qué incluye."""
        from . import correo
        cfg = correo.ConfigCorreo.cargar()
        v = tk.Toplevel(self)
        v.title("Resumen diario")
        v.configure(bg=P["papel"])
        v.transient(self)
        v.resizable(False, False)
        m = ttk.Frame(v, padding=16, style="Tarjeta.TFrame")
        m.pack(fill="both", expand=True)
        m.columnconfigure(1, weight=1)

        activo = tk.BooleanVar(value=cfg.activo)
        por_correo, aviso = tk.BooleanVar(value=cfg.por_correo), tk.BooleanVar(value=cfg.aviso)
        destinos = tk.StringVar(value=", ".join(cfg.destinatarios))
        hora = tk.StringVar(value=cfg.hora)
        con_seg = tk.BooleanVar(value=cfg.seguimiento)
        con_ae = tk.BooleanVar(value=cfg.asuntos)
        palabras = tk.StringVar(value=cfg.asuntos_palabras)
        vacio = tk.BooleanVar(value=cfg.enviar_vacio)
        grupos = {g: tk.BooleanVar(value=g in cfg.grupos) for g in self.lista_seguimiento.grupos}
        tipos = {c: tk.BooleanVar(value=c in cfg.asuntos_tipos) for c, _ in TIPOS_TEMA}

        def renglon(fila, texto, widget):
            ttk.Label(m, text=texto, style="Rotulo.TLabel").grid(row=fila, column=0, sticky="nw", pady=3, padx=(0, 10))
            widget.grid(row=fila, column=1, sticky="ew", pady=3)

        def explicacion(padre, texto):
            return ttk.Label(padre, text=texto, style="Ayuda.TLabel", wraplength=380, justify="left")

        arriba = ttk.Frame(m, style="Tarjeta.TFrame")
        arriba.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Checkbutton(arriba, text="Armar todos los días un resumen de novedades", variable=activo,
                        style="Tarjeta.TCheckbutton").pack(anchor="w")
        formas = ttk.Frame(arriba, style="Tarjeta.TFrame")
        formas.pack(anchor="w", padx=(22, 0), pady=(2, 0))
        ttk.Checkbutton(formas, text="Enviarlo por correo", variable=por_correo,
                        style="Tarjeta.TCheckbutton").pack(side="left", padx=(0, 12))
        ttk.Checkbutton(formas, text="Mostrar un aviso en pantalla con las novedades", variable=aviso,
                        style="Tarjeta.TCheckbutton").pack(side="left")
        renglon(1, "Tu correo", ttk.Entry(m, textvariable=destinos, width=46))
        explicacion(m, "Dónde querés recibirlo. Podés poner varias direcciones, separadas por coma.").grid(
            row=2, column=1, sticky="w")
        renglon(3, "Hora (hh:mm)", ttk.Entry(m, textvariable=hora, width=8))
        explicacion(m, "Se arma a esa hora, con lo nuevo desde el resumen anterior. Si a esa hora la PC está "
                       "apagada o sin tu sesión iniciada, se arma apenas entres.").grid(row=4, column=1, sticky="w")

        caja = ttk.Frame(m, style="Tarjeta.TFrame")
        ttk.Checkbutton(caja, text="Novedades de la lista de seguimiento", variable=con_seg,
                        style="Tarjeta.TCheckbutton").pack(anchor="w")
        if grupos:
            explicacion(caja, "Solo de estos grupos (ninguno marcado: toda la lista):").pack(anchor="w", padx=(22, 0))
            for g, var in grupos.items():
                ttk.Checkbutton(caja, text=g, variable=var, style="Tarjeta.TCheckbutton").pack(anchor="w", padx=(22, 0))
        ttk.Checkbutton(caja, text="Asuntos entrados nuevos (DAE)", variable=con_ae,
                        style="Tarjeta.TCheckbutton").pack(anchor="w", pady=(6, 0))
        fila_tipos = ttk.Frame(caja, style="Tarjeta.TFrame")
        fila_tipos.pack(anchor="w", padx=(22, 0))
        for c, nombre in TIPOS_TEMA:
            ttk.Checkbutton(fila_tipos, text=nombre, variable=tipos[c], style="Tarjeta.TCheckbutton").pack(
                side="left", padx=(0, 8))
        fila_pal = ttk.Frame(caja, style="Tarjeta.TFrame")
        fila_pal.pack(anchor="w", padx=(22, 0), pady=(2, 0))
        ttk.Label(fila_pal, text="Con las palabras:", style="Tarjeta.TLabel").pack(side="left")
        ttk.Entry(fila_pal, textvariable=palabras, width=28).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(caja, text="Enviarlo también los días sin novedades", variable=vacio,
                        style="Tarjeta.TCheckbutton").pack(anchor="w", pady=(6, 0))
        renglon(5, "Incluir", caja)

        fila_cuenta = ttk.Frame(m, style="Tarjeta.TFrame")
        fila_cuenta.grid(row=6, column=1, sticky="w", pady=(4, 0))
        texto_cuenta = tk.StringVar()

        def mostrar_cuenta():
            cuenta = correo.cuenta_envio()
            texto_cuenta.set(f"Llega desde la cuenta de la oficina ({cuenta[0]})." if cuenta else
                             "Falta la cuenta de envío de la oficina: el correo no va a salir hasta cargar el "
                             "archivo cuenta_envio.txt. El aviso en pantalla funciona igual.")

        def elegir_cuenta():
            ruta = filedialog.askopenfilename(parent=v, title="Archivo de la cuenta de envío",
                                              filetypes=[("Cuenta de envío", "cuenta_envio.txt"),
                                                         ("Texto", "*.txt"), ("Todos", "*.*")])
            if not ruta:
                return
            try:
                usuario, _ = correo.cargar_cuenta(Path(ruta))
            except correo.ErrorCorreo as e:
                messagebox.showwarning("Cuenta de envío", str(e), parent=v)
                return
            mostrar_cuenta()
            self._registro(f"Resumen diario: cuenta de envío cargada ({usuario}).")

        mostrar_cuenta()
        ttk.Label(fila_cuenta, textvariable=texto_cuenta, style="Ayuda.TLabel", wraplength=380,
                  justify="left").pack(anchor="w")
        ttk.Button(fila_cuenta, text="Elegir archivo de la cuenta…", command=elegir_cuenta,
                   style="Chico.TButton").pack(anchor="w", pady=(4, 0))

        def leer():
            direcciones = [x.strip() for x in destinos.get().replace(";", ",").split(",") if x.strip()]
            if (activo.get() and por_correo.get() and not direcciones) or not all("@" in x for x in direcciones):
                messagebox.showwarning("Correo", "Escribí al menos una dirección de correo válida.", parent=v)
                return None
            try:
                datetime.strptime(hora.get().strip(), "%H:%M")
            except ValueError:
                messagebox.showwarning("Hora", "Escribí la hora como hh:mm, por ejemplo 07:30.", parent=v)
                return None
            nuevo = correo.ConfigCorreo(
                activo=activo.get(), por_correo=por_correo.get(), aviso=aviso.get(), ultimo=cfg.ultimo,
                destinatarios=direcciones, hora=hora.get().strip().zfill(5),
                seguimiento=con_seg.get(), grupos=[g for g, x in grupos.items() if x.get()],
                asuntos=con_ae.get(), asuntos_tipos=[c for c, x in tipos.items() if x.get()],
                asuntos_palabras=palabras.get().strip(), enviar_vacio=vacio.get())
            return nuevo

        def guardar():
            nuevo = leer()
            if nuevo is None:
                return
            try:
                nuevo.guardar()
                correo.programar(nuevo)
            except (OSError, correo.ErrorCorreo) as e:
                messagebox.showwarning("Resumen diario", str(e), parent=v)
                return
            formas = [x for x, si in ((f"por correo a {', '.join(nuevo.destinatarios)}", nuevo.por_correo),
                                      ("con aviso en pantalla", nuevo.aviso)) if si]
            self._registro("Resumen diario: " + (f"activado, todos los días a las {nuevo.hora}, "
                           + " y ".join(formas or ["sin correo ni aviso"]) + "." if nuevo.activo else "desactivado."))
            v.destroy()

        def probar():
            nuevo = leer()
            if nuevo is None or not nuevo.destinatarios:
                messagebox.showinfo("Prueba", "Escribí una dirección de correo.", parent=v)
                return
            v.configure(cursor="watch")
            v.update()
            try:
                correo.enviar(nuevo, "Prueba — Resumen parlamentario",
                              "<p>Este es un correo de prueba del Sistema de Información Parlamentaria. "
                              "Si lo recibiste, el resumen diario va a llegar a esta dirección.</p>",
                              "Correo de prueba del Sistema de Información Parlamentaria.")
                messagebox.showinfo("Prueba", "Correo de prueba enviado.", parent=v)
            except (OSError, correo.ErrorCorreo) as e:
                messagebox.showwarning("No se pudo enviar", str(e), parent=v)
            finally:
                v.configure(cursor="")

        botones = ttk.Frame(m, style="Tarjeta.TFrame")
        botones.grid(row=8, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(botones, text="Enviar una prueba", command=probar, style="Chico.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Cancelar", command=v.destroy, style="Chico.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Guardar", command=guardar).pack(side="left")
        v.grab_set()

    def _manual(self) -> None:
        destino = actualizaciones.manual()
        if destino.startswith("http"):
            webbrowser.open(destino)
        else:
            abrir_en_sistema(destino)

    def _metodologia(self) -> None:
        destino = actualizaciones.metodologia()
        if destino.startswith("http"):
            webbrowser.open(destino)
        else:
            abrir_en_sistema(destino)

    def _buscar_version(self, manual: bool = False) -> None:
        """Consulta en segundo plano si hay una versión nueva: al abrir, una vez por día; desde Ayuda, siempre."""
        hoy = date.today().isoformat()
        if not manual and self.cfg.get("version_consultada") == hoy:
            return
        self.cfg["version_consultada"] = hoy

        def trabajo():
            self.cola.put(("version", "", {"version": actualizaciones.hay_nueva(), "manual": manual}))
        threading.Thread(target=trabajo, daemon=True).start()

    def _ofrecer_version(self, version, manual: bool) -> None:
        if version is None:
            if manual:
                messagebox.showinfo("Actualizaciones", f"Tenés la versión más nueva ({__version__}).")
            return
        if version.numero == self.cfg.get("version_omitida") and not manual:
            return
        cambios = actualizaciones.cambios(version.notas)
        aviso = f"Hay una versión nueva del programa: {version.numero} (tenés la {__version__})."
        if cambios:
            aviso += "\n\nQué cambia:\n" + "\n".join(f"• {c}" for c in cambios)
        if not (actualizaciones.es_ejecutable() and version.exe):
            if messagebox.askyesno("Versión nueva", f"{aviso}\n\n¿Querés abrir la página para descargarla?"):
                webbrowser.open(version.pagina)
            else:
                self.cfg["version_omitida"] = version.numero
            return
        if not messagebox.askyesno("Versión nueva", f"{aviso}\n\n¿Querés instalarla ahora? El programa se "
                                   "cierra, se actualiza y se vuelve a abrir solo."):
            self.cfg["version_omitida"] = version.numero
            return
        try:
            bat = actualizaciones.instalar(version, self.var_estado.set)
        except actualizaciones.Bloqueado as e:
            self.var_estado.set("")
            self.clipboard_clear()
            self.clipboard_append(e.sha256)
            messagebox.showwarning("Actualización bloqueada", f"{e}\n\n(La huella quedó copiada: podés pegarla "
                                   "en el pedido a Informática.)")
            return
        except Exception as e:  # noqa: BLE001 - sin permisos en la carpeta, sin red…
            if messagebox.askyesno("No se pudo instalar", f"No se pudo instalar la versión nueva: {e}\n\n"
                                   "¿Querés abrir la página para descargarla a mano?"):
                webbrowser.open(version.pagina)
            return
        actualizaciones.lanzar_reemplazo(bat)
        self._cerrar()

    def _volver_a_anterior(self) -> None:
        if not messagebox.askyesno("Volver a la versión anterior", (
                f"Tenés la versión {__version__}. ¿Querés volver a la que tenías antes de la última "
                "actualización? El programa se cierra y se vuelve a abrir solo.\n\nNo se va a ofrecer de nuevo "
                "esta versión; sí la próxima que se publique.")):
            return
        try:
            bat = actualizaciones.volver_a_anterior()
        except OSError as e:
            messagebox.showerror("Volver a la versión anterior", str(e))
            return
        self.cfg["version_omitida"] = __version__
        actualizaciones.lanzar_reemplazo(bat)
        self._cerrar()

    def _guardar_preferencias(self) -> None:
        self.cfg.update({
            "reuniones": self.var_reuniones.get(), "asesores": self.var_asesores.get(),
            "agenda": self.var_agenda.get(), "sumario": self.var_sumario.get(), "mensaje_pe": self.var_mensaje.get(),"docx": self.var_docx.get(), "html": self.var_html.get(),
            "pdf": self.var_pdf.get(), "tema_pdf": self.var_t_pdf.get(),
            "carpeta": self.var_carpeta.get(), "usar_cache": self.var_cache.get(),
            "diagnostico": self.var_diagnostico.get(),
            "masa_asesores": self.var_mb_asesores.get(), "masa_busqueda": self.var_masa.get(),
            "masa_juntar": self.var_mb_juntar.get(), "masa_texto": self.var_mb_texto.get(),
            "masa_nuevas": self.var_mb_nuevas.get(),
            "masa_formatos": [f for f, v in self.vars_masa_formatos.items() if v.get()],
            "tema_tipos": [c for c, v in self.vars_tipos.items() if v.get()], "tema_detallar": self.var_detallar.get(),
            "tema_docx": self.var_t_docx.get(), "tema_html": self.var_t_html.get(), "tema_xlsx": self.var_t_xlsx.get(),
            "seguimiento_reuniones": self.var_seg_reuniones.get(),
            "seguimiento_relacionados": self.var_seg_relacionados.get(),
            "sesion_relacionados": self.var_ses_relacionados.get(),
            "seguimiento_archivo": self.var_seg_archivo.get(),
            "asuntos_informe": self.var_ae_informe.get(),
            "sesion_formatos": [f for f, v in self.vars_ses_formatos.items() if v.get()],
            "sesion_taquigrafica": self.var_ses_taquigrafica.get(),
            "votos_particulares": self.var_votos_particulares.get(),
        })
        guardar_config(self.cfg)

    def _cerrar(self) -> None:
        if self.hilo and self.hilo.is_alive():
            if not messagebox.askyesno("Consulta en curso", "Hay una consulta en curso. ¿Cancelarla y salir?"):
                return
            self.cancelar.set()
        self._guardar_preferencias()
        self.destroy()


def ejecutar() -> None:
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)   # texto nítido en pantallas con escala
        except Exception:
            pass
        try:
            # Identidad propia en la barra de tareas: sin esto, con «python app.py» aparece el ícono de Python.
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HSenado.InformeExpedientes")
        except Exception:
            pass
    app = Aplicacion()
    app.mainloop()
