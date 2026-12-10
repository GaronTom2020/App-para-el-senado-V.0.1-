"""La nota breve que cierra cada informe: cómo se llegó a lo que muestra.

Resume la regla principal de cada informe y remite al documento «Metodología de cálculo», donde está completa.
Si cambia una regla, se corrige acá y en manual/metodologia.md.
"""

from __future__ import annotations

REMISION = "Reglas completas: documento «Metodología de cálculo» (menú Documentación)."

NOTAS = {
    "expediente": (
        "Cómo se llegó a esto: los datos de la ficha se copian sin cambios; la situación se deduce probando reglas "
        "en un orden fijo; la caducidad aplica la Ley 13.640 o la resolución DR-418/91; y el contraste con Diputados "
        "solo usa un proyecto que coincide con la ficha en una orden del día o en el número de ley."),
    "sesion": (
        "Cómo se llegó a esto: los asuntos salen del plan de labor; las votaciones y las modificaciones se leen del "
        "PDF de la versión taquigráfica, y cuentan los textos entre comillas de 80 caracteres o más que lee el "
        "Secretario o que se aceptan."),
    "tema": (
        "Cómo se llegó a esto: se buscan las palabras del eje, como comienzo de palabra y sin tildes, solo en el "
        "extracto de cada expediente; es una lista de candidatos, no una clasificación."),
    "asuntos": (
        "Cómo se llegó a esto: se leen los Diarios de Asuntos Entrados posteriores al último revisado y se suman los "
        "expedientes que todavía no figuran en un DAE («Sin asignar»)."),
    "seguimiento": (
        "Cómo se llegó a esto: cada expediente se compara con la «foto» de su revisión anterior; una novedad es lo "
        "que se agregó o cambió."),
    "votos": (
        "Cómo se llegó a esto: la cohesión de un grupo es el porcentaje de los presentes que votó como su mayoría; "
        "los ausentes no cuentan."),
    "reuniones": (
        "Cómo se llegó a esto: se cuentan versiones taquigráficas distintas, no notas; una plenaria cuenta una vez "
        "en el total y una vez en cada comisión."),
    "resumen": (
        "Cómo se llegó a esto: las novedades son los cambios respecto de la última revisión de cada expediente, y los "
        "asuntos entrados, los Diarios posteriores al último revisado."),
}


def nota(clave: str) -> str:
    """«Cómo se llegó a esto: …  Reglas completas: …» para el pie del informe."""
    return f"{NOTAS[clave]} {REMISION}"


__all__ = ["nota", "NOTAS", "REMISION"]
