"""Listas que se pueden ordenar y filtrar (Tkinter).

`ArbolFiltrable` es un `ttk.Treeview` común al que se le suman, sin cambiar la forma de llenarlo:

* **Orden**: un clic en el encabezado ordena de menor a mayor (flecha verde ▲), otro de mayor a menor (flecha
  roja ▼) y un tercero vuelve al orden original. Entiende fechas (dd/mm/aaaa), números y texto (sin tildes).
* **Filtro**: Ctrl+F abre una barra bajo la lista; lo escrito tiene que estar en alguna columna (todas las
  palabras, sin importar tildes ni mayúsculas). «Filtro avanzado…» agrega condiciones por columna.
  «Quitar filtros» (o Esc) apaga todo y cierra la barra.

Las filas conservan su identificador: quien llena la lista sigue buscando los datos por `iid`. Las filas que no
pasan el filtro se «despegan» del árbol (`detach`) y vuelven al quitarlo; `get_children()` devuelve solo las que
se ven, así que «marcar todos» y similares actúan sobre lo visible.
"""

from __future__ import annotations

import re
import tkinter as tk
import unicodedata
from datetime import date
from tkinter import ttk
from typing import Callable

# ----------------------------------------------------------------------------- lógica (sin Tk)
OPERADORES = ("contiene", "no contiene", "es igual a", "empieza con", "es mayor que / posterior a",
              "es menor que / anterior a", "está vacío", "no está vacío")
_SIN_VALOR = {"está vacío", "no está vacío"}
_FECHA = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_NUMERO = re.compile(r"-?\d+(?:[.,]\d+)?")


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes: «Sanción» y «sancion» son lo mismo."""
    sin = unicodedata.normalize("NFD", str(texto))
    return "".join(c for c in sin if unicodedata.category(c) != "Mn").casefold().strip()


def como_fecha(texto: str) -> date | None:
    m = _FECHA.search(str(texto))
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def como_numero(texto: str) -> float | None:
    m = _NUMERO.search(str(texto))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", "."))
    except ValueError:
        return None


def _natural(texto: str) -> tuple:
    """Clave de orden «natural»: S-9/24 antes que S-10/24."""
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p)
                 for p in re.split(r"(\d+)", normalizar(texto)) if p)


def tipo_de_columna(valores: list[str]) -> str:
    """«fecha», «numero» o «texto», según lo que traiga la mayoría de las filas con algo escrito."""
    llenos = [v for v in valores if str(v).strip()]
    if not llenos:
        return "texto"
    if sum(como_fecha(v) is not None for v in llenos) >= 0.8 * len(llenos):
        return "fecha"
    if sum(re.fullmatch(r"\s*-?\d+(?:[.,]\d+)?\s*", str(v)) is not None for v in llenos) >= 0.8 * len(llenos):
        return "numero"
    return "texto"


def clave_de_orden(valor: str, tipo: str) -> tuple:
    """Clave comparable; lo vacío o lo que no se entiende queda siempre al final (grupo 1)."""
    if not str(valor).strip():
        return (1, ())
    if tipo == "fecha":
        f = como_fecha(valor)
        return (0, (f.toordinal(),)) if f else (1, _natural(valor))
    if tipo == "numero":
        n = como_numero(valor)
        return (0, (n,)) if n is not None else (1, _natural(valor))
    return (0, _natural(valor))


def cumple(valor: str, operador: str, referencia: str) -> bool:
    """¿La celda `valor` cumple «operador referencia»?"""
    v, r = normalizar(valor), normalizar(referencia)
    if operador == "está vacío":
        return not v
    if operador == "no está vacío":
        return bool(v)
    if not r:
        return True                      # condición sin valor: no filtra
    if operador == "contiene":
        return all(p in v for p in r.split())
    if operador == "no contiene":
        return not any(p in v for p in r.split())
    if operador == "es igual a":
        return v == r
    if operador == "empieza con":
        return v.startswith(r)
    if operador in ("es mayor que / posterior a", "es menor que / anterior a"):
        mayor = operador.startswith("es mayor")
        fa, fb = como_fecha(valor), como_fecha(referencia)
        if fa and fb:
            return fa > fb if mayor else fa < fb
        na, nb = como_numero(valor), como_numero(referencia)
        if na is not None and nb is not None:
            return na > nb if mayor else na < nb
        return False                     # si no se pueden comparar, no cumple
    return True


def cumple_todo(textos: list[str], palabras: str) -> bool:
    """El filtro rápido: todas las palabras escritas están en alguna columna de la fila."""
    conjunto = normalizar(" ".join(textos))
    return all(p in conjunto for p in normalizar(palabras).split())


# ----------------------------------------------------------------------------- flechas de orden
def _flecha(raiz, color: str, arriba: bool) -> tk.PhotoImage:
    """Triángulo de 11×6 píxeles, dibujado fila a fila (así no hace falta ningún archivo)."""
    ancho, alto = 11, 6
    img = tk.PhotoImage(master=raiz, width=ancho, height=alto)
    for fila in range(alto):
        largo = 2 * (fila if arriba else alto - 1 - fila) + 1
        inicio = (ancho - largo) // 2
        img.put(color, to=(inicio, fila, inicio + largo, fila + 1))
    return img


class ArbolFiltrable(ttk.Treeview):
    """Treeview ordenable y filtrable. Con `filtro=False` solo se ordena (listas chicas, como el seguimiento)."""

    VERDE, ROJO = "#2E8B57", "#B3261E"

    def __init__(self, master, *, filtro: bool = True, columnas_fijas: tuple[str, ...] = ("marca",),
                 conservar_orden: bool = False, al_cambiar: Callable[[], None] | None = None, **kw):
        super().__init__(master, **kw)
        self._con_filtro = filtro
        self._fijas = set(columnas_fijas)          # columnas que no se ordenan ni se filtran (las casillas)
        self._conservar = conservar_orden          # ¿se mantiene el orden al volver a llenar la lista?
        self._al_cambiar = al_cambiar
        self._maestro: list[str] = []              # todas las filas (visibles y ocultas), en el orden actual
        self._original: list[str] = []             # las mismas, en el orden en que se cargaron
        self._quieto = False
        self._ocultas: set[str] = set()
        self._orden: tuple[str, bool] | None = None    # (columna, descendente)
        self._texto = tk.StringVar()
        self._condiciones: list[tuple[str, str, str]] = []
        self._modo = tk.StringVar(value="todas")
        self._pendiente = None
        self._barra: ttk.Frame | None = None
        self._dialogo: tk.Toplevel | None = None
        self._flechas = {"asc": _flecha(self, self.VERDE, True), "desc": _flecha(self, self.ROJO, False)}
        for col in self["columns"]:
            if col not in self._fijas:
                self.heading(col, command=lambda c=col: self.ordenar_por(c))

    # ------------------------------------------------------------ mantener la lista maestra
    def insert(self, parent, index, iid=None, **kw):
        nuevo = super().insert(parent, index, iid=iid, **kw)
        if parent == "":
            self._maestro.append(nuevo)
            self._original.append(nuevo)
            if self._conservar and self._orden:
                self._reordenar_luego()
        return nuevo

    def delete(self, *items):
        borrar = set(items)
        visibles = set(super().get_children(""))
        if borrar >= visibles and (self._ocultas or visibles or self._maestro):
            # Se vació la lista para llenarla de nuevo: se van también las filas ocultas y se apagan los filtros.
            items = tuple(items) + tuple(self._ocultas - borrar)
            self._maestro, self._original, self._ocultas = [], [], set()
            if not self._conservar:
                self._orden = None
                self._marcar_encabezados()
            self.quitar_filtros(cerrar=True, aplicar=False)
        else:
            self._maestro = [i for i in self._maestro if i not in borrar]
            self._original = [i for i in self._original if i not in borrar]
            self._ocultas -= borrar
        super().delete(*items)

    # ------------------------------------------------------------------------- orden
    def columnas_visibles(self) -> list[str]:
        mostradas = self["displaycolumns"]
        if isinstance(mostradas, str):
            mostradas = (mostradas,)
        cols = list(self["columns"]) if (not mostradas or "#all" in mostradas) else list(mostradas)
        return [c for c in cols if c not in self._fijas]

    def _valor(self, iid: str, col: str) -> str:
        return str(self.set(iid, col))

    def ordenar_por(self, col: str) -> None:
        """Asc → desc → original (el orden en que llegaron las filas: su iid numérico, si lo tienen)."""
        if self._orden and self._orden[0] == col:
            self._orden = (col, True) if not self._orden[1] else None
        else:
            self._orden = (col, False)
        self._aplicar_orden()

    def _aplicar_orden(self) -> None:
        if self._orden:
            col, desc = self._orden
            tipo = tipo_de_columna([self._valor(i, col) for i in self._maestro])
            claves = {i: clave_de_orden(self._valor(i, col), tipo) for i in self._maestro}
            vacias = [i for i in self._maestro if claves[i][0] == 1]
            llenas = [i for i in self._maestro if claves[i][0] == 0]
            llenas.sort(key=lambda i: claves[i], reverse=desc)
            self._maestro = llenas + vacias
        else:
            self._maestro = list(self._original)
        self._marcar_encabezados()
        self._reacomodar()

    def _marcar_encabezados(self) -> None:
        for col in self["columns"]:
            if col in self._fijas:
                continue
            if self._orden and self._orden[0] == col:
                self.heading(col, image=self._flechas["desc" if self._orden[1] else "asc"])
            else:
                self.heading(col, image="")

    def _reordenar_luego(self) -> None:
        if self._pendiente is None:
            self._pendiente = self.after_idle(self._reordenar_ahora)

    def _reordenar_ahora(self) -> None:
        self._pendiente = None
        if self._orden:
            self._aplicar_orden()

    # ---------------------------------------------------------------------- filtro
    def _extras(self, iid: str) -> list[str]:
        return [self._valor(iid, c) for c in self.columnas_visibles()]

    def _pasa(self, iid: str) -> bool:
        if not cumple_todo(self._extras(iid), self._texto.get()):
            return False
        reales = [c for c in self._condiciones if c[1] in _SIN_VALOR or c[2].strip()]
        if not reales:
            return True
        resultados = [cumple(self._valor(iid, col), op, ref) for col, op, ref in reales]
        return all(resultados) if self._modo.get() == "todas" else any(resultados)

    def hay_filtro(self) -> bool:
        return bool(self._texto.get().strip()) or any(
            c[1] in _SIN_VALOR or c[2].strip() for c in self._condiciones)

    def _reacomodar(self) -> None:
        """Muestra, en el orden de la lista maestra, solo las filas que pasan el filtro."""
        antes = set(self._ocultas)
        self._ocultas = set()
        pos = 0
        for iid in self._maestro:
            if not self.hay_filtro() or self._pasa(iid):
                self.move(iid, "", pos)
                pos += 1
            else:
                self.detach(iid)
                self._ocultas.add(iid)
        if self._barra is not None:
            self._actualizar_contador()
        if self._al_cambiar and (antes or self._ocultas):
            self._al_cambiar()

    def filtrar(self, *_a) -> None:
        self._reacomodar()

    def _actualizar_contador(self) -> None:
        total = len(self._maestro)
        if self.hay_filtro():
            self._contador.set(f"{total - len(self._ocultas)} de {total}")
            self._quitar.state(["!disabled"])
        else:
            self._contador.set(f"{total} filas")
            self._quitar.state(["disabled"])

    # ---------------------------------------------------------------- barra de filtro
    def _armar_barra(self) -> None:
        contenedor = self.master
        barra = ttk.Frame(contenedor, style="Tarjeta.TFrame", padding=(8, 5, 8, 5))
        ttk.Label(barra, text="Filtrar:", style="Tarjeta.TLabel").pack(side="left")
        self._campo = ttk.Entry(barra, textvariable=self._texto, width=26)
        self._campo.pack(side="left", padx=(6, 8))
        self._contador = tk.StringVar()
        ttk.Label(barra, textvariable=self._contador, style="Ayuda.TLabel").pack(side="left", padx=(0, 8))
        ttk.Button(barra, text="Filtro avanzado…", style="Chico.TButton", command=self.abrir_avanzado).pack(
            side="left", padx=(0, 6))
        self._quitar = ttk.Button(barra, text="✕ Quitar filtros", style="Chico.TButton",
                                  command=lambda: self.quitar_filtros(cerrar=False))
        self._quitar.pack(side="left")
        ttk.Button(barra, text="Cerrar", style="Chico.TButton", command=self.cerrar_barra).pack(side="right")
        self._campo.bind("<Escape>", lambda _e: self._escape())
        self._campo.bind("<Return>", lambda _e: self.focus_set() or "break")
        self._campo.bind("<Down>", lambda _e: self.focus_set() or "break")
        self._texto.trace_add("write", lambda *_a: None if self._quieto else self._reacomodar())
        self._barra = barra

    def _escape(self):
        if self._texto.get():
            self._texto.set("")
        else:
            self.cerrar_barra()
        return "break"

    def abrir_barra(self) -> None:
        """Ctrl+F: muestra la barra (si no estaba) y deja el cursor para escribir."""
        if not self._con_filtro:
            return
        if self._barra is None:
            self._armar_barra()
        if not self._barra.winfo_ismapped():
            self._barra.pack(side="bottom", fill="x", before=self)
        self._actualizar_contador()
        self._campo.focus_set()
        self._campo.selection_range(0, "end")

    def cerrar_barra(self) -> None:
        self.quitar_filtros(cerrar=True)
        self.focus_set()

    def quitar_filtros(self, cerrar: bool = False, aplicar: bool = True) -> None:
        """Un clic: texto, condiciones y todo vuelven a como estaban. Con `cerrar`, se esconde la barra."""
        self._quieto = True                    # que borrar el texto no dispare un filtrado más
        self._texto.set("")
        self._quieto = False
        self._condiciones = []
        if aplicar:
            self._reacomodar()
        if cerrar:
            if self._barra is not None and self._barra.winfo_ismapped():
                self._barra.pack_forget()
            if self._dialogo is not None and self._dialogo.winfo_exists():
                self._dialogo.destroy()
        elif self._dialogo is not None and self._dialogo.winfo_exists():
            self._dialogo.destroy()

    # -------------------------------------------------------------- filtro avanzado
    def abrir_avanzado(self) -> None:
        if self._dialogo is not None and self._dialogo.winfo_exists():
            self._dialogo.lift()
            return
        ventana = self._dialogo = tk.Toplevel(self)
        ventana.title("Filtro avanzado")
        ventana.transient(self.winfo_toplevel())
        ventana.resizable(False, False)
        marco = ttk.Frame(ventana, style="Tarjeta.TFrame", padding=(16, 12, 16, 12))
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Mostrar las filas que cumplan", style="Tarjeta.TLabel").grid(
            row=0, column=0, sticky="w")
        modo = ttk.Frame(marco, style="Tarjeta.TFrame")
        modo.grid(row=0, column=1, columnspan=3, sticky="w", padx=(8, 0))
        ttk.Radiobutton(modo, text="todas", value="todas", variable=self._modo, style="Tarjeta.TRadiobutton").pack(
            side="left")
        ttk.Radiobutton(modo, text="alguna", value="alguna", variable=self._modo, style="Tarjeta.TRadiobutton").pack(
            side="left", padx=(10, 0))
        ttk.Label(marco, text="de estas condiciones:", style="Tarjeta.TLabel").grid(row=0, column=4, sticky="w",
                                                                                   padx=(8, 0))
        filas = ttk.Frame(marco, style="Tarjeta.TFrame")
        filas.grid(row=1, column=0, columnspan=5, sticky="ew", pady=(10, 4))
        nombres = {str(self.heading(c, "text")) or c: c for c in self.columnas_visibles()}
        self._filas_cond: list[tuple[ttk.Frame, tk.StringVar, tk.StringVar, tk.StringVar]] = []

        def agregar(col: str | None = None, op: str = "contiene", valor: str = "") -> None:
            fila = ttk.Frame(filas, style="Tarjeta.TFrame")
            fila.pack(fill="x", pady=2)
            vc = tk.StringVar(value=next((n for n, c in nombres.items() if c == col), next(iter(nombres), "")))
            vo, vv = tk.StringVar(value=op), tk.StringVar(value=valor)
            ttk.Combobox(fila, textvariable=vc, values=list(nombres), state="readonly", width=16).pack(side="left")
            combo_op = ttk.Combobox(fila, textvariable=vo, values=list(OPERADORES), state="readonly", width=24)
            combo_op.pack(side="left", padx=6)
            campo = ttk.Entry(fila, textvariable=vv, width=22)
            campo.pack(side="left")
            campo.bind("<Return>", lambda _e: aplicar())
            ttk.Button(fila, text="✕", width=3, style="Chico.TButton",
                       command=lambda: (self._filas_cond.remove(registro), fila.destroy())).pack(side="left", padx=(6, 0))
            registro = (fila, vc, vo, vv)
            self._filas_cond.append(registro)
            campo.focus_set()

        def aplicar() -> None:
            self._condiciones = [(nombres.get(vc.get(), vc.get()), vo.get(), vv.get())
                                 for _f, vc, vo, vv in self._filas_cond]
            self._reacomodar()

        def limpiar() -> None:
            for fila, *_ in list(self._filas_cond):
                fila.destroy()
            self._filas_cond.clear()
            self._condiciones = []
            self._reacomodar()
            agregar()

        for col, op, ref in self._condiciones:
            agregar(col, op, ref)
        if not self._filas_cond:
            agregar()
        botones = ttk.Frame(marco, style="Tarjeta.TFrame")
        botones.grid(row=2, column=0, columnspan=5, sticky="ew", pady=(8, 0))
        ttk.Button(botones, text="+ Agregar condición", style="Chico.TButton", command=agregar).pack(side="left")
        ttk.Button(botones, text="Cerrar", style="Chico.TButton", command=ventana.destroy).pack(side="right")
        ttk.Button(botones, text="Quitar condiciones", style="Chico.TButton", command=limpiar).pack(
            side="right", padx=(0, 6))
        ttk.Button(botones, text="Aplicar", command=aplicar).pack(side="right", padx=(0, 6))
        ttk.Label(marco, text="Fechas como dd/mm/aaaa. «Mayor que» sirve para números y fechas.",
                  style="Ayuda.TLabel").grid(row=3, column=0, columnspan=5, sticky="w", pady=(8, 0))
        ventana.bind("<Escape>", lambda _e: ventana.destroy())
        raiz = self.winfo_toplevel()
        ventana.geometry(f"+{raiz.winfo_rootx() + 80}+{raiz.winfo_rooty() + 140}")
