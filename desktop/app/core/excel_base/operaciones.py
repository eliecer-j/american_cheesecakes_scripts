"""Operaciones estructurales sobre el modelo del Excel base (secciones, productos, filas).

Todas las modificaciones se hacen en el modelo en memoria (nunca directamente sobre el .xlsx)
y luego se regenera el libro con ``generador.build_workbook``.
"""

from __future__ import annotations

import copy
import re

from openpyxl.utils import column_index_from_string, get_column_letter

from .generador import SHEET_NAME_DEFAULT, get_sheet

COL_NOMBRE = 2       # B
COL_DATOS_INICIO = 3  # C (VENTA salitre)
COL_DATOS_FIN = 24    # X (FABRICA)
COL_FORMULAS_INICIO = 25  # Y

_REF_RE = re.compile(
    r"(?<![A-Z0-9$!])(\$?)([A-Z]{1,3})(\$?)([1-9]\d*)(?::(\$?)([A-Z]{1,3})(\$?)([1-9]\d*))?(?![A-Z0-9(])"
)


# --------------------------------------------------------------------------- celdas auxiliares
def _valor(sheet: dict, fila: int, col: int):
    if fila < 1 or fila > len(sheet["filas"]):
        return None
    celda = sheet["filas"][fila - 1].get("celdas", {}).get(str(col))
    return celda[0] if celda else None


def _celda(sheet: dict, fila: int, col: int):
    if fila < 1 or fila > len(sheet["filas"]):
        return None
    return sheet["filas"][fila - 1].get("celdas", {}).get(str(col))


def _es_numero(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def _es_formula(valor) -> bool:
    return isinstance(valor, str) and valor.startswith("=")


# --------------------------------------------------------------------------- análisis de secciones
def obtener_secciones(model: dict, nombre_hoja: str | None = None) -> list[dict]:
    """Devuelve las secciones (encabezados con 'SALITRE' en la columna C) y sus productos."""
    sheet = get_sheet(model, nombre_hoja)
    secciones: list[dict] = []
    actual: dict | None = None
    for fila in range(1, len(sheet["filas"]) + 1):
        b = _valor(sheet, fila, 2)
        c = _valor(sheet, fila, 3)
        if isinstance(c, str) and c.strip().upper() == "SALITRE" and isinstance(b, str) and b.strip():
            actual = {
                "id": len(secciones),
                "nombre": b.strip(),
                "fila_encabezado": fila,
                "productos": [],
            }
            secciones.append(actual)
            continue
        if actual is None:
            continue
        if isinstance(b, str) and b.strip() and _es_numero(c):
            actual["productos"].append({"fila": fila, "nombre": b.strip()})
    return secciones


def listar_productos(model: dict, nombre_hoja: str | None = None) -> list[dict]:
    """Lista plana de productos: sección, fila, nombre."""
    resultado = []
    for sec in obtener_secciones(model, nombre_hoja):
        for prod in sec["productos"]:
            resultado.append(
                {
                    "seccion": sec["nombre"],
                    "seccion_id": sec["id"],
                    "fila_encabezado": sec["fila_encabezado"],
                    "fila": prod["fila"],
                    "nombre": prod["nombre"],
                }
            )
    return resultado


def nombres_en_excel(model: dict, nombre_hoja: str | None = None) -> list[str]:
    return [p["nombre"] for p in listar_productos(model, nombre_hoja)]


def buscar_producto_por_nombre(model: dict, nombre: str, nombre_hoja: str | None = None) -> dict | None:
    objetivo = nombre.strip()
    for prod in listar_productos(model, nombre_hoja):
        if prod["nombre"] == objetivo:
            return prod
    return None


# --------------------------------------------------------------------------- fórmulas
def _fmt_ref(abs_col: str, col: int, abs_row: str, row: int) -> str:
    return f"{abs_col}{get_column_letter(col)}{abs_row}{row}"


def ajustar_formula_insercion(formula: str, insert_at: int, template_row: int | None = None) -> str:
    """Ajusta refs de fila de una fórmula al insertar la fila ``insert_at``.

    - ``template_row`` se usa al clonar la fila plantilla: las refs a esa fila pasan a la nueva.
    - Refs a filas >= insert_at se desplazan +1.
    - Rangos que abarcan la inserción (o terminan justo antes, en subtotales) se amplían.
    """
    after_row = insert_at - 1

    def repl(m: re.Match) -> str:
        abs_c1, col1_l, abs_r1, row1_s = m.group(1), m.group(2), m.group(3), m.group(4)
        raw1 = m.group(0) if m.group(5) is None else None
        col1 = column_index_from_string(col1_l)
        row1 = int(row1_s)
        if m.group(5) is None:
            if template_row is not None and row1 == template_row:
                row1 = insert_at
            elif row1 >= insert_at:
                row1 += 1
            return raw1 if raw1 is not None and row1 == int(row1_s) else _fmt_ref(abs_c1, col1, abs_r1, row1)

        abs_c2, col2_l, abs_r2, row2_s = m.group(5), m.group(6), m.group(7), m.group(8)
        col2 = column_index_from_string(col2_l)
        row2 = int(row2_s)

        if template_row is not None:
            if row1 == template_row and row2 == template_row:
                row1 = row2 = insert_at
            elif row1 >= insert_at:
                row1 += 1
                row2 += 1
            elif row1 <= template_row <= row2:
                # rango que incluye la fila plantilla: extender hasta la nueva fila
                row2 = insert_at
        else:
            if row1 >= insert_at:
                row1 += 1
                row2 += 1
            elif row2 >= insert_at:
                row2 += 1
            elif row2 == after_row and row1 <= after_row:
                # inserción justo al final del rango (subtotal/total): ampliar
                row2 = insert_at
        return f"{_fmt_ref(abs_c1, col1, abs_r1, row1)}:{_fmt_ref(abs_c2, col2, abs_r2, row2)}"

    return _REF_RE.sub(repl, formula)


class EliminacionNoPermitida(ValueError):
    """La fila está referenciada directamente por fórmulas de otras filas."""


def ajustar_formula_eliminacion(formula: str, row: int) -> str:
    """Ajusta fórmula al eliminar ``row``. Lanza EliminacionNoPermitida si hay refs directas."""
    problema = {"hit": False}

    def repl(m: re.Match) -> str:
        abs_c1, col1_l, abs_r1, row1_s = m.group(1), m.group(2), m.group(3), m.group(4)
        raw1 = m.group(0) if m.group(5) is None else None
        col1 = column_index_from_string(col1_l)
        row1 = int(row1_s)
        if m.group(5) is None:
            if row1 == row:
                problema["hit"] = True
                return raw1
            if row1 > row:
                row1 -= 1
            return raw1 if raw1 is not None and row1 == int(row1_s) else _fmt_ref(abs_c1, col1, abs_r1, row1)

        abs_c2, col2_l, abs_r2, row2_s = m.group(5), m.group(6), m.group(7), m.group(8)
        col2 = column_index_from_string(col2_l)
        row2 = int(row2_s)
        if row1 == row2 == row:
            problema["hit"] = True
            return raw1 or m.group(0)
        if row1 > row:
            row1 -= 1
            row2 -= 1
        elif row2 >= row:
            row2 -= 1
        return f"{_fmt_ref(abs_c1, col1, abs_r1, row1)}:{_fmt_ref(abs_c2, col2, abs_r2, row2)}"

    nueva = _REF_RE.sub(repl, formula)
    if problema["hit"]:
        raise EliminacionNoPermitida("La fila está referenciada directamente por una fórmula")
    return nueva


def ajustar_formula_eliminacion_bloque(formula: str, start: int, end: int) -> str:
    """Ajusta una fórmula al eliminar las filas ``start..end`` (inclusive).

    Lanza ``EliminacionNoPermitida`` si una referencia directa o un rango completo
    apuntan únicamente a filas eliminadas.
    """
    n = end - start + 1
    problema = {"hit": False}

    def repl(m: re.Match) -> str:
        abs_c1, col1_l, abs_r1, row1_s = m.group(1), m.group(2), m.group(3), m.group(4)
        raw1 = m.group(0) if m.group(5) is None else None
        col1 = column_index_from_string(col1_l)
        row1 = int(row1_s)
        if m.group(5) is None:
            if start <= row1 <= end:
                problema["hit"] = True
                return raw1
            if row1 > end:
                row1 -= n
            return raw1 if raw1 is not None and row1 == int(row1_s) else _fmt_ref(abs_c1, col1, abs_r1, row1)

        abs_c2, col2_l, abs_r2, row2_s = m.group(5), m.group(6), m.group(7), m.group(8)
        col2 = column_index_from_string(col2_l)
        row2 = int(row2_s)

        if row2 < start:
            pass
        elif row1 > end:
            row1 -= n
            row2 -= n
        elif row1 >= start and row2 <= end:
            problema["hit"] = True
            return raw1 or m.group(0)
        elif row1 < start and row2 <= end:
            row2 = start - 1
        elif row1 >= start and row2 > end:
            row1 = start
            row2 -= n
        else:  # row1 < start and row2 > end: se elimina un tramo intermedio
            row2 -= n
        return f"{_fmt_ref(abs_c1, col1, abs_r1, row1)}:{_fmt_ref(abs_c2, col2, abs_r2, row2)}"

    nueva = _REF_RE.sub(repl, formula)
    if problema["hit"]:
        raise EliminacionNoPermitida("La fórmula referencia directamente filas de la sección eliminada")
    return nueva


# --------------------------------------------------------------------------- merges
def _shift_merges_insert(merges: list[str], insert_at: int, template_row: int | None = None) -> list[str]:
    after_row = insert_at - 1
    resultado: list[str] = []
    for rng in merges:
        min_col, min_row, max_col, max_row = _parse_range(rng)
        if min_row >= insert_at:
            min_row += 1
            max_row += 1
        elif max_row >= insert_at:
            max_row += 1
        elif template_row is not None and min_row == max_row == after_row:
            # duplicar merge horizontal de la fila plantilla en la nueva fila
            resultado.append(_build_range(min_col, min_row + 1, max_col, max_row + 1))
        resultado.append(_build_range(min_col, min_row, max_col, max_row))
    return resultado


def _shift_merges_delete(merges: list[str], row: int) -> list[str]:
    resultado: list[str] = []
    for rng in merges:
        min_col, min_row, max_col, max_row = _parse_range(rng)
        if min_row == max_row == row:
            continue
        if min_row > row:
            min_row -= 1
            max_row -= 1
        elif min_row <= row <= max_row:
            max_row -= 1
        resultado.append(_build_range(min_col, min_row, max_col, max_row))
    return resultado


def _shift_merges_delete_bloque(merges: list[str], start: int, end: int) -> list[str]:
    n = end - start + 1
    resultado: list[str] = []
    for rng in merges:
        min_col, min_row, max_col, max_row = _parse_range(rng)
        if max_row < start:
            pass
        elif min_row > end:
            min_row -= n
            max_row -= n
        elif min_row >= start and max_row <= end:
            continue
        elif min_row < start and max_row <= end:
            max_row = start - 1
        elif min_row >= start and max_row > end:
            min_row = start
            max_row -= n
        else:  # min_row < start and max_row > end
            max_row -= n
        if max_row < min_row:
            continue
        resultado.append(_build_range(min_col, min_row, max_col, max_row))
    return resultado


def _parse_range(rng: str) -> tuple[int, int, int, int]:
    from openpyxl.utils.cell import range_boundaries

    return range_boundaries(rng)


def _build_range(min_col: int, min_row: int, max_col: int, max_row: int) -> str:
    inicio = f"{get_column_letter(min_col)}{min_row}"
    fin = f"{get_column_letter(max_col)}{max_row}"
    return inicio if inicio == fin else f"{inicio}:{fin}"


# --------------------------------------------------------------------------- insertar / eliminar
def insertar_fila_despues(sheet: dict, after_row: int, nombre: str | None = None) -> int:
    """Inserta una fila de producto justo después de ``after_row``. Devuelve el nº de fila nuevo."""
    filas = sheet["filas"]
    if not (1 <= after_row <= len(filas)):
        raise ValueError(f"Fila de referencia inválida: {after_row}")
    insert_at = after_row + 1

    # 1) ajustar fórmulas de todas las filas existentes
    for fila in filas:
        for celda in fila.get("celdas", {}).values():
            if _es_formula(celda[0]):
                celda[0] = ajustar_formula_insercion(celda[0], insert_at)

    # 2) clonar fila plantilla
    plantilla = copy.deepcopy(filas[after_row - 1])
    nuevas_celdas: dict[str, list] = {}
    for col_str, celda in plantilla.get("celdas", {}).items():
        col = int(col_str)
        valor, sidx = celda[0], celda[1]
        if _es_formula(valor):
            valor = ajustar_formula_insercion(valor, insert_at, template_row=after_row)
        elif COL_DATOS_INICIO <= col <= COL_DATOS_FIN:
            # celdas de datos (ventas/stock/fábrica) arrancan en 0
            valor = 0
        nuevas_celdas[col_str] = [valor, sidx]
    if nombre is not None:
        nuevas_celdas[str(COL_NOMBRE)] = [nombre, nuevas_celdas.get(str(COL_NOMBRE), [None, 0])[1]]
    plantilla["celdas"] = nuevas_celdas

    filas.insert(after_row, plantilla)
    sheet["max_row"] = len(filas)
    sheet["combinadas"] = _shift_merges_insert(sheet.get("combinadas", []), insert_at, template_row=after_row)
    return insert_at


def eliminar_fila(sheet: dict, row: int) -> None:
    """Elimina la fila ``row`` ajustando fórmulas y merges. Falla si hay refs directas."""
    filas = sheet["filas"]
    if not (1 <= row <= len(filas)):
        raise ValueError(f"Fila inválida: {row}")

    # validar y ajustar fórmulas de las demás filas antes de modificar nada
    cambios: list[tuple[dict, str, str]] = []
    for idx, fila in enumerate(filas, start=1):
        if idx == row:
            continue
        for col_str, celda in fila.get("celdas", {}).items():
            if _es_formula(celda[0]):
                try:
                    nueva = ajustar_formula_eliminacion(celda[0], row)
                except EliminacionNoPermitida as exc:
                    raise EliminacionNoPermitida(
                        f"No se puede eliminar la fila {row}: la celda de la fila {idx} la referencia directamente."
                    ) from exc
                if nueva != celda[0]:
                    cambios.append((celda, celda[0], nueva))
    for celda, _, nueva in cambios:
        celda[0] = nueva

    del filas[row - 1]
    sheet["max_row"] = len(filas)
    sheet["combinadas"] = _shift_merges_delete(sheet.get("combinadas", []), row)

    # actualizar lista de productos agregados (por nombre): nada que ajustar aquí (se guarda por nombre)


# --------------------------------------------------------------------------- API de alto nivel
def validate_nombre_nuevo(model: dict, nombre: str, nombre_hoja: str | None = None) -> str:
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("El nombre del producto no puede estar vacío.")
    existentes = {n.strip().upper() for n in nombres_en_excel(model, nombre_hoja)}
    if nombre.upper() in existentes:
        raise ValueError(f"El producto '{nombre}' ya existe en la hoja base.")
    return nombre


def agregar_producto(
    model: dict,
    nombre: str,
    despues_de_fila: int,
    nombre_merge: str | None = None,
    nombre_hoja: str | None = None,
    plantilla_fila: int | None = None,
) -> dict:
    """Agrega un producto nuevo al modelo después de ``despues_de_fila``.

    ``plantilla_fila`` permite clonar estilos/fórmulas de otra fila (por defecto la de referencia).
    """
    sheet = get_sheet(model, nombre_hoja)
    nombre = validate_nombre_nuevo(model, nombre, nombre_hoja)
    if plantilla_fila is not None and plantilla_fila != despues_de_fila:
        # clonar desde plantilla_fila y luego moverla: se inserta después de referencia usando
        # como plantilla la fila indicada (ambas deben ser filas de producto razonablemente equivalentes)
        _insertar_con_plantilla(sheet, despues_de_fila, plantilla_fila, nombre)
        nueva_fila = despues_de_fila + 1
    else:
        nueva_fila = insertar_fila_despues(sheet, despues_de_fila, nombre=nombre)

    meta = model.setdefault("meta", {})
    agregados = meta.setdefault("productos_agregados", [])
    agregados.append(
        {
            "hoja": nombre_hoja or SHEET_NAME_DEFAULT,
            "nombre": nombre,
            "merge": nombre_merge or nombre,
            "fila_referencia_nombre": _nombre_fila_referencia(sheet, nueva_fila),
        }
    )
    return {"fila": nueva_fila, "nombre": nombre, "merge": nombre_merge or nombre}


def _insertar_con_plantilla(sheet: dict, after_row: int, template_row: int, nombre: str) -> None:
    """Inserta después de ``after_row`` clonando estilo/fórmulas de ``template_row``."""
    filas = sheet["filas"]
    insert_at = after_row + 1
    for fila in filas:
        for celda in fila.get("celdas", {}).values():
            if _es_formula(celda[0]):
                celda[0] = ajustar_formula_insercion(celda[0], insert_at)
    plantilla = copy.deepcopy(filas[template_row - 1])
    ref_ajustada = template_row + 1 if template_row > after_row else template_row
    nuevas_celdas: dict[str, list] = {}
    for col_str, celda in plantilla.get("celdas", {}).items():
        col = int(col_str)
        valor, sidx = celda[0], celda[1]
        if _es_formula(valor):
            valor = ajustar_formula_insercion(valor, insert_at, template_row=ref_ajustada)
        elif COL_DATOS_INICIO <= col <= COL_DATOS_FIN:
            valor = 0
        nuevas_celdas[col_str] = [valor, sidx]
    nuevas_celdas[str(COL_NOMBRE)] = [nombre, nuevas_celdas.get(str(COL_NOMBRE), [None, 0])[1]]
    plantilla["celdas"] = nuevas_celdas
    filas.insert(after_row, plantilla)
    sheet["max_row"] = len(filas)
    sheet["combinadas"] = _shift_merges_insert(sheet.get("combinadas", []), insert_at)


def _nombre_fila_referencia(sheet: dict, fila_nueva: int) -> str | None:
    # guarda solo informativo: el producto que estaba inmediatamente antes de la inserción
    anterior = fila_nueva - 1
    if anterior < 1:
        return None
    valor = _valor(sheet, anterior, 2)
    return valor.strip() if isinstance(valor, str) else None


def renombrar_producto(model: dict, fila: int, nuevo_nombre: str, nombre_hoja: str | None = None) -> str:
    sheet = get_sheet(model, nombre_hoja)
    nuevo_nombre = (nuevo_nombre or "").strip()
    if not nuevo_nombre:
        raise ValueError("El nombre del producto no puede estar vacío.")
    actual = _valor(sheet, fila, 2)
    if not isinstance(actual, str) or not actual.strip() or not _es_numero(_valor(sheet, fila, 3)):
        raise ValueError(f"La fila {fila} no es una fila de producto.")
    for prod in listar_productos(model, nombre_hoja):
        if prod["fila"] != fila and prod["nombre"].strip().upper() == nuevo_nombre.upper():
            raise ValueError(f"Ya existe un producto con el nombre '{nuevo_nombre}'.")
    celda = _celda(sheet, fila, COL_NOMBRE)
    celda[0] = nuevo_nombre
    # actualizar meta si era un producto agregado
    for item in model.get("meta", {}).get("productos_agregados", []):
        if item.get("nombre") == actual.strip():
            item["nombre"] = nuevo_nombre
    return nuevo_nombre


def eliminar_producto(model: dict, fila: int, nombre_hoja: str | None = None) -> str:
    sheet = get_sheet(model, nombre_hoja)
    actual = _valor(sheet, fila, 2)
    if not isinstance(actual, str) or not actual.strip() or not _es_numero(_valor(sheet, fila, 3)):
        raise ValueError(f"La fila {fila} no es una fila de producto.")
    nombre = actual.strip()
    eliminar_fila(sheet, fila)
    agregados = model.get("meta", {}).get("productos_agregados", [])
    model.setdefault("meta", {})["productos_agregados"] = [i for i in agregados if i.get("nombre") != nombre]
    return nombre


def es_agregado(model: dict, nombre: str) -> bool:
    for item in model.get("meta", {}).get("productos_agregados", []):
        if item.get("nombre") == nombre:
            return True
    return False


# --------------------------------------------------------------------------- inserción de bloques / secciones nuevas
def ajustar_formula_bloque(
    formula: str,
    insert_at: int,
    n: int,
    template_row: int | None = None,
    new_row: int | None = None,
) -> str:
    """Ajusta una fórmula al insertar ``n`` filas en ``insert_at``.

    Si ``template_row``/``new_row`` se indican, las referencias a la fila plantilla se mapean a la nueva fila.
    """

    def repl(m: re.Match) -> str:
        abs_c1, col1_l, abs_r1, row1_s = m.group(1), m.group(2), m.group(3), m.group(4)
        raw1 = m.group(0) if m.group(5) is None else None
        col1 = column_index_from_string(col1_l)
        row1 = int(row1_s)
        if m.group(5) is None:
            if template_row is not None and new_row is not None and row1 == template_row:
                row1 = new_row
            elif row1 >= insert_at:
                row1 += n
            return raw1 if raw1 is not None and row1 == int(row1_s) else _fmt_ref(abs_c1, col1, abs_r1, row1)

        abs_c2, col2_l, abs_r2, row2_s = m.group(5), m.group(6), m.group(7), m.group(8)
        col2 = column_index_from_string(col2_l)
        row2 = int(row2_s)
        if template_row is not None and new_row is not None and row1 == template_row and row2 == template_row:
            row1 = row2 = new_row
        elif row1 >= insert_at:
            row1 += n
            row2 += n
        elif row2 >= insert_at:
            row2 += n
        return f"{_fmt_ref(abs_c1, col1, abs_r1, row1)}:{_fmt_ref(abs_c2, col2, abs_r2, row2)}"

    return _REF_RE.sub(repl, formula)


def _shift_merges_insert_bloque(merges: list[str], insert_at: int, n: int, map_rows: dict[int, int]) -> list[str]:
    resultado: list[str] = []
    for rng in merges:
        min_col, min_row, max_col, max_row = _parse_range(rng)
        if min_row >= insert_at:
            min_row += n
            max_row += n
        elif max_row >= insert_at:
            max_row += n
        resultado.append(_build_range(min_col, min_row, max_col, max_row))
    for rng in merges:
        min_col, min_row, max_col, max_row = _parse_range(rng)
        if all(r in map_rows for r in range(min_row, max_row + 1)):
            nmin = map_rows[min_row]
            nmax = map_rows[max_row]
            if nmax - nmin == max_row - min_row:
                nuevo = _build_range(min_col, nmin, max_col, nmax)
                if nuevo not in resultado:
                    resultado.append(nuevo)
    return resultado


def insertar_bloque(sheet: dict, insert_at: int, specs: list[dict]) -> None:
    """Inserta un bloque de filas clonadas antes de ``insert_at`` (1-based, o len+1 al final).

    Cada spec: ``{"template_row": int, "dest_row": int, "zero_data": bool, "nombre": str|None}``.
    """
    filas = sheet["filas"]
    total = len(filas)
    if not (1 <= insert_at <= total + 1):
        raise ValueError(f"Posición de inserción inválida: {insert_at}")
    n = len(specs)
    map_rows = {spec["template_row"]: spec["dest_row"] for spec in specs}

    nuevas: list[dict] = []
    for spec in specs:
        plantilla = copy.deepcopy(filas[spec["template_row"] - 1])
        celdas: dict[str, list] = {}
        for col_str, celda in plantilla.get("celdas", {}).items():
            col = int(col_str)
            valor, sidx = celda[0], celda[1]
            if _es_formula(valor):
                valor = ajustar_formula_bloque(
                    valor, insert_at, n, template_row=spec["template_row"], new_row=spec["dest_row"]
                )
            elif spec.get("zero_data") and COL_DATOS_INICIO <= col <= COL_DATOS_FIN:
                valor = 0
            if spec.get("nombre") is not None and col == COL_NOMBRE:
                valor = spec["nombre"]
            celdas[col_str] = [valor, sidx]
        if spec.get("nombre") is not None and str(COL_NOMBRE) not in celdas:
            celdas[str(COL_NOMBRE)] = [spec["nombre"], 0]
        plantilla["celdas"] = celdas
        nuevas.append(plantilla)

    for fila in filas:
        for celda in fila.get("celdas", {}).values():
            if _es_formula(celda[0]):
                celda[0] = ajustar_formula_bloque(celda[0], insert_at, n)

    filas[insert_at - 1 : insert_at - 1] = nuevas
    sheet["max_row"] = len(filas)
    sheet["combinadas"] = _shift_merges_insert_bloque(sheet.get("combinadas", []), insert_at, n, map_rows)


def agregar_seccion(
    model: dict,
    nombre: str,
    producto_inicial: str | None = None,
    despues_de_seccion_id: int | None = None,
    plantilla_seccion_id: int | None = None,
    nombre_hoja: str | None = None,
) -> dict:
    """Agrega una sección nueva al Excel base clonando los encabezados de una sección existente.

    El primer producto es opcional: la sección puede crearse vacía y luego agregarse productos.
    """
    sheet = get_sheet(model, nombre_hoja)
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("El nombre de la sección no puede estar vacío.")
    if len(nombre) > 60:
        raise ValueError("El nombre de la sección es demasiado largo (máximo 60 caracteres).")
    producto_inicial = (producto_inicial or "").strip()
    if producto_inicial:
        validate_nombre_nuevo(model, producto_inicial, nombre_hoja)

    secciones = obtener_secciones(model, nombre_hoja)
    con_productos = [s for s in secciones if s["productos"]]
    if not con_productos:
        raise ValueError("No hay secciones existentes para usar como plantilla.")
    if any(s["nombre"].strip().upper() == nombre.upper() for s in secciones):
        raise ValueError(f"Ya existe una sección llamada '{nombre}'.")

    plantilla = next((s for s in con_productos if s["id"] == plantilla_seccion_id), None)
    if plantilla is None:
        plantilla = next((s for s in con_productos if s["nombre"].upper() == "PRODUCTOS DE SAL"), con_productos[0])
    hdr_start = plantilla["fila_encabezado"]
    first_prod = plantilla["productos"][0]["fila"]
    header_rows = list(range(hdr_start, first_prod))
    if not header_rows:
        raise ValueError("No se pudieron detectar las filas de encabezado de la sección plantilla.")

    if despues_de_seccion_id is not None:
        objetivo = next((s for s in secciones if s["id"] == despues_de_seccion_id), None)
        if objetivo is None:
            raise ValueError("La sección de referencia no existe.")
        if not objetivo["productos"]:
            raise ValueError("No se puede insertar una sección después de la sección de totales.")
        idx = secciones.index(objetivo)
        insert_at = secciones[idx + 1]["fila_encabezado"] if idx + 1 < len(secciones) else len(sheet["filas"]) + 1
    else:
        if secciones and not secciones[-1]["productos"]:
            insert_at = secciones[-1]["fila_encabezado"]
        else:
            insert_at = len(sheet["filas"]) + 1

    specs = []
    for i, tr in enumerate(header_rows):
        specs.append(
            {
                "template_row": tr,
                "dest_row": insert_at + i,
                "zero_data": False,
                "nombre": nombre if i == 0 else None,
            }
        )
    fila_producto = None
    if producto_inicial:
        template_prod = plantilla["productos"][-1]["fila"]
        fila_producto = insert_at + len(header_rows)
        specs.append(
            {
                "template_row": template_prod,
                "dest_row": fila_producto,
                "zero_data": True,
                "nombre": producto_inicial,
            }
        )
    insertar_bloque(sheet, insert_at, specs)
    return {
        "nombre": nombre,
        "fila_encabezado": insert_at,
        "fila_producto": fila_producto,
        "producto": producto_inicial or None,
        "plantilla": plantilla["nombre"],
    }


def eliminar_seccion(model: dict, seccion_id: int, nombre_hoja: str | None = None) -> dict:
    """Elimina una sección completa del Excel base (encabezado, productos y filas intermedias).

    Ajusta fórmulas y celdas combinadas de las filas restantes y elimina del meta los
    productos agregados que pertenecían a la sección. La sección final de totales no se
    puede eliminar.
    """
    hoja = nombre_hoja or SHEET_NAME_DEFAULT
    sheet = get_sheet(model, hoja)
    secciones = obtener_secciones(model, hoja)
    idx = next((i for i, s in enumerate(secciones) if s["id"] == seccion_id), None)
    if idx is None:
        raise ValueError("La sección indicada no existe.")
    if idx == len(secciones) - 1:
        raise ValueError("La sección de totales no se puede eliminar.")

    seccion = secciones[idx]
    start = seccion["fila_encabezado"]
    next_hdr = secciones[idx + 1]["fila_encabezado"] if idx + 1 < len(secciones) else len(sheet["filas"]) + 1
    end = next_hdr - 1
    filas = sheet["filas"]
    if start < 1 or end > len(filas) or end < start:
        raise ValueError(f"No se pudo determinar el bloque de la sección '{seccion['nombre']}'.")

    cambios: list[tuple[dict, str]] = []
    for r, fila in enumerate(filas, start=1):
        if start <= r <= end:
            continue
        for celda in fila.get("celdas", {}).values():
            if _es_formula(celda[0]):
                try:
                    nueva = ajustar_formula_eliminacion_bloque(celda[0], start, end)
                except EliminacionNoPermitida as exc:
                    raise EliminacionNoPermitida(
                        f"No se puede eliminar la sección '{seccion['nombre']}': "
                        f"una fórmula de la fila {r} referencia directamente filas eliminadas."
                    ) from exc
                if nueva != celda[0]:
                    cambios.append((celda, nueva))
    for celda, nueva in cambios:
        celda[0] = nueva

    nombres_eliminados = [p["nombre"] for p in seccion["productos"]]
    del filas[start - 1 : end]
    sheet["max_row"] = len(filas)
    sheet["combinadas"] = _shift_merges_delete_bloque(sheet.get("combinadas", []), start, end)

    agregados = model.get("meta", {}).get("productos_agregados", [])
    if agregados:
        eliminados_upper = {n.strip().upper() for n in nombres_eliminados}
        model.setdefault("meta", {})["productos_agregados"] = [
            item
            for item in agregados
            if not (
                item.get("hoja", SHEET_NAME_DEFAULT) == hoja
                and str(item.get("nombre", "")).strip().upper() in eliminados_upper
            )
        ]

    return {
        "id": seccion["id"],
        "nombre": seccion["nombre"],
        "inicio": start,
        "fin": end,
        "filas_eliminadas": end - start + 1,
        "productos": nombres_eliminados,
    }


def agregar_producto_en_seccion(
    model: dict,
    nombre: str,
    seccion_id: int,
    nombre_merge: str | None = None,
    nombre_hoja: str | None = None,
    plantilla_seccion_id: int | None = None,
) -> dict:
    """Agrega un producto a una sección (si está vacía, la crea como primer producto)."""
    sheet = get_sheet(model, nombre_hoja)
    nombre = validate_nombre_nuevo(model, nombre, nombre_hoja)
    secciones = obtener_secciones(model, nombre_hoja)
    idx = next((i for i, s in enumerate(secciones) if s["id"] == seccion_id), None)
    if idx is None:
        raise ValueError("La sección indicada no existe.")
    seccion = secciones[idx]
    if seccion["productos"]:
        return agregar_producto(
            model,
            nombre,
            seccion["productos"][-1]["fila"],
            nombre_merge=nombre_merge,
            nombre_hoja=nombre_hoja,
        )

    next_header = secciones[idx + 1]["fila_encabezado"] if idx + 1 < len(secciones) else len(sheet["filas"]) + 1
    header_end = next_header - 1
    if header_end < seccion["fila_encabezado"]:
        raise ValueError("No se pudo ubicar el final del encabezado de la sección.")

    con_productos = [s for s in secciones if s["productos"]]
    if not con_productos:
        raise ValueError("No hay productos existentes para usar como plantilla de fila.")
    plantilla = next((s for s in con_productos if s["id"] == plantilla_seccion_id), None)
    if plantilla is None:
        plantilla = next((s for s in con_productos if s["nombre"].upper() == "PRODUCTOS DE SAL"), con_productos[0])
    template_row = plantilla["productos"][-1]["fila"]
    _insertar_con_plantilla(sheet, header_end, template_row, nombre)
    nueva_fila = header_end + 1
    meta = model.setdefault("meta", {})
    agregados = meta.setdefault("productos_agregados", [])
    agregados.append(
        {
            "hoja": nombre_hoja or SHEET_NAME_DEFAULT,
            "nombre": nombre,
            "merge": nombre_merge or nombre,
            "fila_referencia_nombre": None,
        }
    )
    return {"fila": nueva_fila, "nombre": nombre, "merge": nombre_merge or nombre}
