"""Listas ordenables y filtrables: la lógica (sin ventana) y el comportamiento real sobre un Treeview."""

import tkinter as tk
from tkinter import ttk

import pytest

from informe_expedientes import tabla
from informe_expedientes.tabla import ArbolFiltrable, clave_de_orden, cumple, cumple_todo, tipo_de_columna


# ------------------------------------------------------------------------------ lógica
def test_el_filtro_rapido_ignora_tildes_y_mayusculas_y_pide_todas_las_palabras():
    fila = ["S-351/25", "Sanción del Senado", "Salud"]
    assert cumple_todo(fila, "sancion salud")
    assert cumple_todo(fila, "")
    assert not cumple_todo(fila, "sancion educacion")


def test_tipos_de_columna():
    assert tipo_de_columna(["05/03/2026", "12/09/2024", ""]) == "fecha"
    assert tipo_de_columna(["10", "9", "100"]) == "numero"
    assert tipo_de_columna(["S-1/24", "CD-2/24"]) == "texto"


def test_el_orden_natural_pone_9_antes_que_10_y_lo_vacio_al_final():
    claves = sorted(["S-10/24", "S-9/24", ""], key=lambda v: clave_de_orden(v, "texto"))
    assert claves == ["S-9/24", "S-10/24", ""]
    fechas = sorted(["12/09/2024", "05/03/2026", "01/01/2020"], key=lambda v: clave_de_orden(v, "fecha"))
    assert fechas == ["01/01/2020", "12/09/2024", "05/03/2026"]


def test_las_condiciones():
    assert cumple("Sancionado", "empieza con", "sanc")
    assert cumple("En comisión", "no contiene", "sancion")
    assert cumple("En comisión", "es igual a", "en comision")
    assert cumple("05/03/2026", "es mayor que / posterior a", "31/12/2025")
    assert not cumple("05/03/2026", "es menor que / anterior a", "31/12/2025")
    assert cumple("12", "es mayor que / posterior a", "9")             # número contra número, no texto
    assert cumple("", "está vacío", "") and cumple("x", "no está vacío", "")
    assert cumple("lo que sea", "contiene", "")                         # condición sin valor: no filtra
    assert not cumple("abc", "es mayor que / posterior a", "5")         # no comparables: no cumple


# ------------------------------------------------------------------------------ con ventana
@pytest.fixture
def raiz():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no hay pantalla")
    r.withdraw()
    yield r
    r.destroy()


def _lista(raiz, **kw):
    marco = ttk.Frame(raiz)
    marco.pack()
    a = ArbolFiltrable(marco, columns=("marca", "exp", "situacion", "fecha"), show="headings", **kw)
    for c in ("marca", "exp", "situacion", "fecha"):
        a.heading(c, text=c.capitalize())
    a.pack()
    datos = [("S-10/24", "En comisión", "05/03/2026"), ("S-9/24", "Sancionado", "12/09/2024"),
             ("CD-3/23", "En comisión", "01/01/2020")]
    for i, d in enumerate(datos):
        a.insert("", "end", iid=str(i), values=("☐", *d))
    return a


def test_orden_asc_desc_y_original(raiz):
    a = _lista(raiz)
    a.ordenar_por("fecha")
    assert a.get_children() == ("2", "1", "0")              # de menor a mayor
    a.ordenar_por("fecha")
    assert a.get_children() == ("0", "1", "2")              # de mayor a menor
    a.ordenar_por("fecha")
    assert a.get_children() == ("0", "1", "2")              # original (el de carga)
    a.ordenar_por("exp")
    assert a.get_children() == ("2", "1", "0")              # CD-3 < S-9 < S-10: orden natural
    assert str(a.heading("exp", "image")) != ""


def test_el_filtro_oculta_y_quitarlo_devuelve_todo(raiz):
    a = _lista(raiz)
    a.abrir_barra()
    a._texto.set("comision")
    assert set(a.get_children()) == {"0", "2"}
    a._texto.set("")
    assert set(a.get_children()) == {"0", "1", "2"}
    a._condiciones = [("fecha", "es mayor que / posterior a", "01/01/2024")]
    a.filtrar()
    assert set(a.get_children()) == {"0", "1"}
    a.quitar_filtros()
    assert set(a.get_children()) == {"0", "1", "2"} and not a.hay_filtro()


def test_orden_y_filtro_juntos_y_lo_oculto_se_vuelve_a_mostrar_ordenado(raiz):
    a = _lista(raiz)
    a._texto.set("comision")
    a.ordenar_por("fecha")
    assert a.get_children() == ("2", "0")
    a.quitar_filtros()
    assert a.get_children() == ("2", "1", "0")


def test_vaciar_la_lista_para_llenarla_de_nuevo_borra_tambien_lo_oculto(raiz):
    a = _lista(raiz)
    a.abrir_barra()
    a._texto.set("sancionado")
    assert a.get_children() == ("1",)
    a.delete(*a.get_children())                              # como hace la ventana al mostrar otro resultado
    assert a.get_children() == () and not a.hay_filtro()
    a.insert("", "end", iid="0", values=("☐", "X-1/20", "Archivado", "01/01/2021"))
    assert a.get_children() == ("0",)
    assert a.exists("1") is False                             # no quedaron filas fantasma


def test_sin_filtro_solo_ordena_y_conserva_el_orden_al_llenar(raiz):
    a = _lista(raiz, filtro=False, conservar_orden=True)
    a.abrir_barra()                                          # no hace nada
    assert a._barra is None
    a.ordenar_por("fecha")
    a.delete(*a.get_children())
    for i, d in enumerate([("A", "x", "02/02/2022"), ("B", "x", "01/01/2021")]):
        a.insert("", "end", iid=str(i), values=("☐", *d))
    raiz.update()                                            # corre el reordenamiento diferido
    assert a.get_children() == ("1", "0")
