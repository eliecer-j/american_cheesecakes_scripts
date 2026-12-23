"""Serialización y reconstrucción de estilos de openpyxl (fuente, relleno, borde, etc.)."""

from __future__ import annotations

from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.styles.colors import Color


# --------------------------------------------------------------------------- colores
def color_a_dict(color: Color | None) -> dict | None:
    if color is None:
        return None
    return {"tipo": color.type, "valor": color.value, "tinte": color.tint}


def color_desde_dict(data: dict | None) -> Color | None:
    if not data:
        return None
    tipo = data.get("tipo")
    valor = data.get("valor")
    kwargs: dict = {"tint": data.get("tinte", 0.0)}
    if tipo == "rgb":
        kwargs["rgb"] = valor
    elif tipo == "theme":
        kwargs["theme"] = valor
    elif tipo == "indexed":
        kwargs["indexed"] = valor
    elif tipo == "auto":
        kwargs["auto"] = valor
    return Color(**kwargs)


# --------------------------------------------------------------------------- lado / borde
def _lado_a_dict(side: Side | None) -> dict | None:
    if side is None:
        return None
    return {"estilo": side.style, "color": color_a_dict(side.color)}


def _lado_desde_dict(data: dict | None) -> Side | None:
    if data is None:
        return None
    return Side(style=data.get("estilo"), color=color_desde_dict(data.get("color")))


def borde_a_dict(b: Border) -> dict:
    return {
        "izquierdo": _lado_a_dict(b.left),
        "derecho": _lado_a_dict(b.right),
        "superior": _lado_a_dict(b.top),
        "inferior": _lado_a_dict(b.bottom),
        "diagonal": _lado_a_dict(b.diagonal),
        "diag_arriba": b.diagonalUp,
        "diag_abajo": b.diagonalDown,
        "diag_direccion": b.diagonal_direction,
        "contorno": b.outline,
        "vertical": _lado_a_dict(b.vertical),
        "horizontal": _lado_a_dict(b.horizontal),
    }


def borde_desde_dict(data: dict) -> Border:
    return Border(
        left=_lado_desde_dict(data.get("izquierdo")),
        right=_lado_desde_dict(data.get("derecho")),
        top=_lado_desde_dict(data.get("superior")),
        bottom=_lado_desde_dict(data.get("inferior")),
        diagonal=_lado_desde_dict(data.get("diagonal")),
        diagonalUp=data.get("diag_arriba", False),
        diagonalDown=data.get("diag_abajo", False),
        diagonal_direction=data.get("diag_direccion"),
        outline=data.get("contorno", True),
        vertical=_lado_desde_dict(data.get("vertical")),
        horizontal=_lado_desde_dict(data.get("horizontal")),
    )


# --------------------------------------------------------------------------- fuente
def fuente_a_dict(f: Font) -> dict:
    return {
        "nombre": f.name,
        "tamano": f.sz,
        "negrita": bool(f.b),
        "cursiva": bool(f.i),
        "subrayado": f.u,
        "tachado": bool(f.strike),
        "contorno": bool(f.outline),
        "sombra": bool(f.shadow),
        "condensar": bool(f.condense),
        "extender": bool(f.extend),
        "color": color_a_dict(f.color),
        "familia": f.family,
        "esquema": f.scheme,
        "charset": f.charset,
        "vert_align": f.vertAlign,
    }


def fuente_desde_dict(d: dict) -> Font:
    return Font(
        name=d.get("nombre"),
        sz=d.get("tamano"),
        b=d.get("negrita", False),
        i=d.get("cursiva", False),
        u=d.get("subrayado"),
        strike=d.get("tachado", False),
        outline=d.get("contorno", False),
        shadow=d.get("sombra", False),
        condense=d.get("condensar", False),
        extend=d.get("extender", False),
        color=color_desde_dict(d.get("color")),
        family=d.get("familia"),
        scheme=d.get("esquema"),
        charset=d.get("charset"),
        vertAlign=d.get("vert_align"),
    )


# --------------------------------------------------------------------------- relleno
def relleno_a_dict(fill: PatternFill) -> dict:
    return {
        "tipo": fill.fill_type,
        "color_frente": color_a_dict(fill.fgColor),
        "color_fondo": color_a_dict(fill.bgColor),
    }


def relleno_desde_dict(d: dict) -> PatternFill:
    return PatternFill(
        fill_type=d.get("tipo"),
        fgColor=color_desde_dict(d.get("color_frente")),
        bgColor=color_desde_dict(d.get("color_fondo")),
    )


# --------------------------------------------------------------------------- alineación / protección
def alineacion_a_dict(a: Alignment) -> dict:
    return {
        "horizontal": a.horizontal,
        "vertical": a.vertical,
        "rotacion": a.textRotation,
        "ajustar": a.wrapText,
        "reducir": a.shrinkToFit,
        "sangria": a.indent,
        "sangria_relativa": a.relativeIndent,
        "justificar_ultima": a.justifyLastLine,
        "orden_lectura": a.readingOrder,
    }


def alineacion_desde_dict(d: dict) -> Alignment:
    return Alignment(
        horizontal=d.get("horizontal"),
        vertical=d.get("vertical"),
        textRotation=d.get("rotacion", 0),
        wrapText=d.get("ajustar"),
        shrinkToFit=d.get("reducir"),
        indent=d.get("sangria", 0),
        relativeIndent=d.get("sangria_relativa", 0),
        justifyLastLine=d.get("justificar_ultima", False),
        readingOrder=d.get("orden_lectura", 0),
    )


def proteccion_a_dict(p: Protection) -> dict:
    return {"bloqueada": p.locked, "oculta": p.hidden}


def proteccion_desde_dict(d: dict) -> Protection:
    return Protection(locked=d.get("bloqueada", True), hidden=d.get("oculta", False))


# --------------------------------------------------------------------------- estilo completo
def estilo_celda_a_dict(cell) -> dict:
    return {
        "fuente": fuente_a_dict(cell.font),
        "relleno": relleno_a_dict(cell.fill),
        "borde": borde_a_dict(cell.border),
        "alineacion": alineacion_a_dict(cell.alignment),
        "formato_numero": cell.number_format,
        "proteccion": proteccion_a_dict(cell.protection),
    }


def estilo_celda_desde_dict(d: dict) -> dict:
    return {
        "font": fuente_desde_dict(d["fuente"]),
        "fill": relleno_desde_dict(d["relleno"]),
        "border": borde_desde_dict(d["borde"]),
        "alignment": alineacion_desde_dict(d["alineacion"]),
        "number_format": d.get("formato_numero", "General"),
        "protection": proteccion_desde_dict(d["proteccion"]),
    }


def aplicar_estilo(cell, estilo: dict) -> None:
    """Aplica un diccionario de estilo (ya reconstruido o serializado) a una celda."""
    if "fuente" in estilo:  # serializado
        cell.font = fuente_desde_dict(estilo["fuente"])
        cell.fill = relleno_desde_dict(estilo["relleno"])
        cell.border = borde_desde_dict(estilo["borde"])
        cell.alignment = alineacion_desde_dict(estilo["alineacion"])
        cell.number_format = estilo.get("formato_numero", "General")
        cell.protection = proteccion_desde_dict(estilo["proteccion"])
    else:  # reconstruido
        cell.font = estilo["font"]
        cell.fill = estilo["fill"]
        cell.border = estilo["border"]
        cell.alignment = estilo["alignment"]
        cell.number_format = estilo["number_format"]
        cell.protection = estilo["protection"]
