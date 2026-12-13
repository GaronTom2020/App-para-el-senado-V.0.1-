"""Comunicaciones dispositivas del Poder Ejecutivo → lista de seguimiento.

Una comunicación dispositiva es una nota del PE que dispone algo sobre proyectos: una convocatoria a sesiones
extraordinarias, el envío de un proyecto o su retiro. Tras leerla (OCR) y resolver a qué expediente corresponde
cada asunto (`resolucion`), este módulo arma el *plan* de lo que se sumaría a la lista de seguimiento, para que
la persona lo vea antes de aceptar, y lo aplica:

- un grupo propio («Convocatoria PE-366/26»), con la comunicación y los expedientes de sus asuntos;
- lo que no se puede sumar (ambiguo, sin identificar, aún no enviado) se informa aparte; nada se suma «a ciegas».
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import mensajes as mensajes_mod, resolucion as res
from .convocatoria import ordinales_faltantes
from .identificador import ErrorIdentificador

_TIPOS = {mensajes_mod.CONVOCATORIA: "Convocatoria", mensajes_mod.ENVIO: "Envío", mensajes_mod.RETIRO: "Retiro",
          mensajes_mod.OTRO: "Mensaje"}


@dataclass
class ItemPlan:
    expediente: str                       # «CD-23/26»
    tipo: str | None = None
    motivo: str = ""                      # por qué entra: «asunto 2 (hallado por título)»


@dataclass
class PlanComunicacion:
    grupo: str
    items: list[ItemPlan] = field(default_factory=list)
    sin_sumar: list[str] = field(default_factory=list)      # asuntos que no se pueden sumar, con el motivo
    pendientes: list[str] = field(default_factory=list)     # «a ser enviado por el Poder Ejecutivo»
    avisos: list[str] = field(default_factory=list)         # se suman igual, pero conviene mirarlos

    def texto(self) -> str:
        """Lo que se le muestra a la persona antes de confirmar."""
        lineas = [f"Se sumarán al grupo «{self.grupo}» {len(self.items)} expediente(s):"]
        lineas += [f"  • {i.expediente}" + (f"  [{i.motivo}]" if i.motivo else "")
                   for i in self.items]
        if self.avisos:
            lineas += ["", "Ojo, se suman pero no coinciden con lo que dice la nota:"] + [f"  • {x}" for x in self.avisos]
        if self.sin_sumar:
            lineas += ["", "No se pueden sumar (revisalos en el PDF):"] + [f"  • {x}" for x in self.sin_sumar]
        if self.pendientes:
            lineas += ["", "Todavía no existen (a ser enviados por el Poder Ejecutivo):"] + [f"  • {x}" for x in self.pendientes]
        return "\n".join(lineas)


def es_dispositiva(resultado) -> bool:
    """¿El informe es de una comunicación del PE leída, con algo que sumar?"""
    m = getattr(resultado, "mensaje", None)
    return m is not None and (bool(m.citados) or bool(getattr(m, "resoluciones", None))
                              or bool(m.convocatoria and m.convocatoria.asuntos))


def plan(resultado) -> PlanComunicacion:
    """Arma el plan de lo que se sumaría. Lanza ValueError si el informe no es de una comunicación leída."""
    m = getattr(resultado, "mensaje", None)
    if m is None:
        raise ValueError("Este informe no leyó ninguna comunicación del Poder Ejecutivo.")
    nota = resultado.ficha.id
    p = PlanComunicacion(f"{_TIPOS[m.tipo]} {nota.corto}")
    p.items.append(ItemPlan(nota.corto, nota.tipo, "la comunicación"))
    if m.convocatoria:
        asuntos = {a.orden: a for a in m.convocatoria.asuntos}
        for orden in sorted(asuntos):
            a, r = asuntos[orden], m.resoluciones.get(orden)
            alias = re.sub(r"\s+", " ", a.titulo or "").strip(" .;,")[:60]      # solo para identificar el asunto en los avisos
            if r is None:                                         # no se resolvió (p. ej. sin búsqueda): lo que cita el anexo
                if a.expediente_senado:
                    p.items.append(ItemPlan(a.expediente_senado.corto, a.expediente_senado.tipo,
                                            f"asunto {orden}, tal como lo cita el anexo"))
                elif a.a_enviar:
                    p.pendientes.append(f"{orden}. {alias}")
                else:
                    p.sin_sumar.append(f"Asunto {orden} ({alias}): sin expediente del Senado en el anexo")
                continue
            if r.estado == res.PENDIENTE:
                p.pendientes.append(f"{orden}. {alias}")
            elif r.usable:
                p.items.append(ItemPlan(r.ident.corto, r.ident.tipo, f"asunto {orden}, {r.estado}"))
                p.items += [ItemPlan(n.corto, n.tipo, f"asunto {orden}, nota que lo remite")
                            for n in r.complementarios]
            else:
                p.sin_sumar.append(f"Asunto {orden} ({alias}): {r.detalle}")
        for orden in ordinales_faltantes(m.convocatoria):
            p.sin_sumar.append(f"Asunto {orden}: el escaneo no se pudo leer")
    else:
        por_exp = {r.citado.corto: r for r in m.resoluciones.values() if r.citado}
        for i, como in m.citados:
            r = por_exp.get(i.corto)
            p.items.append(ItemPlan(i.corto, i.tipo, como))
            if r is not None and r.estado == res.DISCREPANTE:
                p.avisos.append(f"{i.corto}: {r.detalle}")
    vistos, unicos = set(), []
    for i in p.items:                                             # un expediente una sola vez
        if i.expediente not in vistos:
            vistos.add(i.expediente)
            unicos.append(i)
    p.items = unicos
    return p


def aplicar(lista, p: PlanComunicacion) -> tuple[int, int, list[str]]:
    """Suma el plan a la lista. Devuelve (nuevos, ya estaban, errores); no guarda el archivo."""
    nuevos = repetidos = 0
    errores: list[str] = []
    lista.crear_grupo(p.grupo)
    for i in p.items:
        try:
            _s, nuevo = lista.agregar(i.expediente, i.tipo, grupo=p.grupo)
        except ErrorIdentificador as e:
            errores.append(f"{i.expediente}: {e}")
            continue
        nuevos += nuevo
        repetidos += not nuevo
    return nuevos, repetidos, errores


__all__ = ["PlanComunicacion", "ItemPlan", "plan", "aplicar", "es_dispositiva"]


