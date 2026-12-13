import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "controles"))
import subir_version as sv  # noqa: E402

README = """Versión actual: **1.4.2**

| Versión | Tipo | PR | Qué cambió | Publicada como |
|---|---|---|---|---|
| 1.4.1 | Parche | #10 | Algo | v1.4.1 |
| 1.4.2 | Parche | #11 | Otro | |

Desde la 1.1.3...
"""


def _repo(tmp_path, version="1.4.2"):
    (tmp_path / "informe_expedientes").mkdir()
    (tmp_path / "informe_expedientes" / "__init__.py").write_text(f'"""x"""\n\n__version__ = "{version}"\n', encoding="utf-8")
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    return tmp_path


def test_siguiente():
    assert sv.siguiente("1.4.2", False) == "1.4.3" and sv.siguiente("1.4.2", True) == "1.5.0"


def test_un_parche_sube_el_ultimo_y_agrega_la_fila(tmp_path):
    r = _repo(tmp_path)
    assert sv.aplicar(r, "1.4.2", 12, "Versión 1.4.3: arregla el calendario", False) == "1.4.3"
    md = (r / "README.md").read_text(encoding="utf-8")
    assert "Versión actual: **1.4.3**" in md
    assert "| 1.4.3 | Parche | #12 | arregla el calendario | v1.4.3 |\n" in md
    assert md.index("| 1.4.3 |") > md.index("| 1.4.2 |") and 'e = "1.4.3"' not in md
    assert '__version__ = "1.4.3"' in (r / "informe_expedientes" / "__init__.py").read_text(encoding="utf-8")


def test_una_funcion_sube_el_del_medio(tmp_path):
    r = _repo(tmp_path)
    assert sv.aplicar(r, "1.4.2", 12, "Nueva cosa", True) == "1.5.0"


def test_no_pisa_una_version_subida_a_mano_y_es_idempotente(tmp_path):
    r = _repo(tmp_path, "1.5.0")
    assert sv.aplicar(r, "1.4.2", 12, "x", False) is None
    (tmp_path / "b").mkdir()
    r = _repo(tmp_path / "b")
    assert sv.aplicar(r, "1.4.2", 12, "x", False) == "1.4.3"
    assert sv.aplicar(r, "1.4.2", 12, "x", False) is None
    assert sv.aplicar(r, "1.4.2", 12, "x", True) == "1.5.0"          # cambió la etiqueta: se corrige la misma fila
    md = (r / "README.md").read_text(encoding="utf-8")
    assert md.count("#12") == 1 and "| 1.5.0 | Función | #12 |" in md and "1.4.3" not in md


def test_un_lanzamiento_sube_el_primero_y_pone_en_cero_el_resto(tmp_path):
    r = _repo(tmp_path)
    assert sv.siguiente("1.14.3", True, True) == "2.0.0"
    assert sv.aplicar(r, "1.4.2", 12, "Segundo lanzamiento", False, True) == "2.0.0"
    md = (r / "README.md").read_text(encoding="utf-8")
    assert "| 2.0.0 | Lanzamiento | #12 |" in md and "Versión actual: **2.0.0**" in md
    assert sv.aplicar(r, "1.4.2", 12, "Segundo lanzamiento", False, True) is None
    assert sv.aplicar(r, "1.4.2", 12, "Segundo lanzamiento", True) == "1.5.0"    # si se quita la etiqueta, vuelve a función
