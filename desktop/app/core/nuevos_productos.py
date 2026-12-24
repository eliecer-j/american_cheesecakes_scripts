"""Detección de productos que están en el merge (resultado.csv) pero no en el Excel base,
y agregado de esos productos al modelo (y opcionalmente al mapeo JSON)."""

from __future__ import annotations

import copy
import json
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import paths
from .excel_base import operaciones
from .excel_base.generador import SHEET_NAME_DEFAULT, get_sheet

SUCURSALES = [
    "salitre",
    "andino",
    "titan",
    "colina",
    "santafe",
    "chia",
    "calle 79",
    "calle 109",
    "calle 122",
    "cedritos",
]


def _num(valor) -> int | None:
    try:
        if valor is None or pd.isna(valor):
            return None
    except Exception:
        pass
    try:
        return int(round(float(valor)))
    except Exception:
        return None


def cargar_mapeo(json_file: str | Path) -> dict:
    with open(json_file, "r", encoding="utf-8") as f:
        return json.load(f)


def guardar_mapeo(mapeo: dict, json_file: str | Path) -> None:
    json_file = Path(json_file)
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(mapeo, f, ensure_ascii=False, indent=1)


def mapa_inverso(mapeo: dict) -> dict[str, str]:
    """merge_name -> excel_name (si hay varios, gana el primero)."""
    inverso: dict[str, str] = {}
    for excel_name, merge_name in mapeo.items():
        inverso.setdefault(merge_name, excel_name)
    return inverso


# --------------------------------------------------------------------------- respaldo / sincronización del mapeo
def respaldar_mapeo(json_file: str | Path | None = None, backups: str | Path | None = None) -> Path | None:
    origen = Path(json_file) if json_file else paths.json_productos()
    if not origen.exists():
        return None
    backups_dir = Path(backups) if backups else paths.json_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    destino = backups_dir / f"{origen.stem}_{ahora.strftime('%Y-%m-%d-%H-%M-%S')}.json"
    if destino.exists():
        destino = backups_dir / f"{origen.stem}_{ahora.strftime('%Y-%m-%d-%H-%M-%S-%f')}.json"
    shutil.copy2(origen, destino)
    return destino


def _cargar_mapeo_si_existe(json_file: str | Path) -> dict:
    ruta = Path(json_file)
    if not ruta.exists():
        return {}
    try:
        return cargar_mapeo(ruta)
    except Exception:
        return {}


def _guardar_mapeo_con_respaldo(mapeo: dict, json_file: str | Path) -> Path | None:
    ruta = Path(json_file)
    respaldo = respaldar_mapeo(ruta)
    guardar_mapeo(mapeo, ruta)
    return respaldo


def renombrar_en_mapeo(json_file: str | Path, nombre_anterior: str, nombre_nuevo: str) -> dict:
    """Cambia la clave del mapeo al renombrar un producto en el Excel base."""
    resultado: dict = {"actualizado": False, "respaldo": None, "clave_anterior": None}
    anterior = (nombre_anterior or "").strip()
    nuevo = (nombre_nuevo or "").strip()
    if not anterior or not nuevo or anterior == nuevo:
        return resultado
    ruta = Path(json_file)
    mapeo = _cargar_mapeo_si_existe(ruta)
    if not mapeo:
        return resultado
    clave = anterior if anterior in mapeo else None
    if clave is None:
        objetivo = anterior.upper()
        clave = next((k for k in mapeo if k.strip().upper() == objetivo), None)
    if clave is None:
        return resultado
    valor = mapeo.pop(clave)
    mapeo[nuevo] = valor
    respaldo = _guardar_mapeo_con_respaldo(mapeo, ruta)
    resultado.update(
        {
            "actualizado": True,
            "respaldo": str(respaldo) if respaldo else None,
            "clave_anterior": clave,
        }
    )
    return resultado


def eliminar_del_mapeo(json_file: str | Path, nombres) -> dict:
    """Elimina del mapeo las claves de productos eliminados del Excel base."""
    resultado: dict = {"actualizado": False, "respaldo": None, "eliminados": []}
    if isinstance(nombres, str):
        nombres = [nombres]
    objetivos = {str(n).strip().upper() for n in (nombres or []) if str(n).strip()}
    if not objetivos:
        return resultado
    ruta = Path(json_file)
    mapeo = _cargar_mapeo_si_existe(ruta)
    if not mapeo:
        return resultado
    eliminar = [k for k in mapeo if k.strip().upper() in objetivos]
    if not eliminar:
        return resultado
    for clave in eliminar:
        mapeo.pop(clave, None)
    respaldo = _guardar_mapeo_con_respaldo(mapeo, ruta)
    resultado.update(
        {
            "actualizado": True,
            "respaldo": str(respaldo) if respaldo else None,
            "eliminados": eliminar,
        }
    )
    return resultado


def sincronizar_mapeo_con_modelo(
    modelo_anterior: dict | None,
    modelo_nuevo: dict,
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> dict:
    """Sincroniza las claves del mapeo tras importar o cambiar el Excel base.

    - Detecta renombrados por fila: mismo número de fila de producto, el nombre anterior ya
      no existe en el Excel nuevo y el nombre nuevo no existía en el Excel anterior.
    - Elimina claves de productos que ya no existen en el Excel nuevo.
    """
    resultado: dict = {
        "actualizado": False,
        "respaldo": None,
        "renombrados": {},
        "eliminados": [],
    }
    ruta = Path(json_file)
    mapeo = _cargar_mapeo_si_existe(ruta)
    if not mapeo:
        return resultado
    try:
        productos_nuevos = operaciones.listar_productos(modelo_nuevo, nombre_hoja)
    except Exception:
        return resultado
    nombres_nuevos = {p["nombre"].strip().upper() for p in productos_nuevos}

    renombres: dict[str, str] = {}
    if modelo_anterior:
        try:
            productos_antes = operaciones.listar_productos(modelo_anterior, nombre_hoja)
        except Exception:
            productos_antes = []
        nombres_antes = {p["nombre"].strip().upper() for p in productos_antes}
        nuevos_por_fila = {p["fila"]: p["nombre"].strip() for p in productos_nuevos}
        for viejo in productos_antes:
            nuevo = nuevos_por_fila.get(viejo["fila"])
            if not nuevo:
                continue
            viejo_nombre = viejo["nombre"].strip()
            if viejo_nombre.upper() == nuevo.upper():
                continue
            if viejo_nombre.upper() in nombres_nuevos:
                continue
            if nuevo.upper() in nombres_antes:
                continue
            renombres[viejo_nombre.upper()] = nuevo

    nuevo_mapeo: dict[str, str] = {}
    renombrados_aplicados: dict[str, str] = {}
    eliminados: list[str] = []
    for clave, valor in mapeo.items():
        clave_actual = clave
        up = clave.strip().upper()
        if up not in nombres_nuevos and up in renombres:
            clave_actual = renombres[up]
            renombrados_aplicados[clave] = clave_actual
            up = clave_actual.strip().upper()
        if up not in nombres_nuevos:
            eliminados.append(clave)
            continue
        if clave_actual not in nuevo_mapeo:
            nuevo_mapeo[clave_actual] = valor

    if nuevo_mapeo == mapeo:
        return resultado
    respaldo = _guardar_mapeo_con_respaldo(nuevo_mapeo, ruta)
    resultado.update(
        {
            "actualizado": True,
            "respaldo": str(respaldo) if respaldo else None,
            "renombrados": renombrados_aplicados,
            "eliminados": eliminados,
        }
    )
    return resultado


def _normalizar_nombre(nombre) -> str:
    texto = "" if nombre is None else str(nombre)
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    texto = re.sub(r"[^A-Za-z0-9]+", " ", texto)
    return " ".join(texto.strip().upper().split())


def _familias_de_secciones(model: dict, nombre_hoja: str | None = None) -> set[str]:
    familias: set[str] = set()
    for seccion in operaciones.obtener_secciones(model, nombre_hoja):
        norm = _normalizar_nombre(seccion.get("nombre", ""))
        if len(norm) >= 4:
            familias.add(norm)
            familias.add(f"GRUPO {norm}")
    return familias


def _variantes_normalizadas(nombre: str, familias: set[str]) -> list[str]:
    norm = _normalizar_nombre(nombre)
    variantes = [norm] if norm else []
    for familia in sorted(familias, key=len, reverse=True):
        if norm.startswith(familia + " "):
            resto = norm[len(familia):].strip()
            if resto:
                variantes.append(resto)
    return variantes


def construir_equivalencias(
    model: dict,
    nombres,
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> dict[str, str]:
    """Devuelve ``nombre_en_resultado -> nombre_en_Excel`` para los nombres indicados.

    Usa primero el mapeo JSON y, si falta o no coincide, intenta una coincidencia
    normalizada contra los nombres del Excel: sin tildes, signos, espacios repetidos
    ni prefijo de familia/sección (por ejemplo ``GALLETERIA CAJA GALLETAS RODOLFO .``
    con ``CAJA GALLETAS RODOLFO``).
    """
    mapeo = cargar_mapeo(json_file)
    inverso = mapa_inverso(mapeo)
    excel_nombres = [str(n).strip() for n in operaciones.nombres_en_excel(model, nombre_hoja) if str(n).strip()]
    excel_set = set(excel_nombres)
    familias = _familias_de_secciones(model, nombre_hoja)
    indice_norm: dict[str, set[str]] = {}
    for excel in excel_nombres:
        indice_norm.setdefault(_normalizar_nombre(excel), set()).add(excel)

    equivalencias: dict[str, str] = {}
    for nombre in nombres:
        if not isinstance(nombre, str) or not nombre.strip() or nombre in equivalencias:
            continue
        candidato = inverso.get(nombre) or inverso.get(nombre.strip())
        if candidato and candidato.strip() in excel_set:
            equivalencias[nombre] = candidato.strip()
            continue
        if nombre.strip() in excel_set:
            equivalencias[nombre] = nombre.strip()
            continue
        for variante in _variantes_normalizadas(nombre, familias):
            hits = indice_norm.get(variante)
            if hits:
                if len(hits) == 1:
                    equivalencias[nombre] = next(iter(hits))
                break
    return equivalencias


def detectar_candidatos(
    model: dict,
    resultado_file: str | Path,
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> list[dict]:
    """Devuelve los productos de resultado.csv que no tienen equivalente en la hoja base."""
    resultado_file = Path(resultado_file)
    json_file = Path(json_file)
    if not resultado_file.exists():
        raise FileNotFoundError(f"No existe resultado.csv: {resultado_file}")
    if not json_file.exists():
        raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")

    mapeo = cargar_mapeo(json_file)
    inverso = mapa_inverso(mapeo)
    df = pd.read_csv(resultado_file, sep="|")
    nombres_resultado = df["nombre"].tolist() if "nombre" in df.columns else []
    equivalencias = construir_equivalencias(model, nombres_resultado, json_file, nombre_hoja)

    candidatos: list[dict] = []
    vistos: set[str] = set()
    columnas = set(df.columns.tolist())

    for _, row in df.iterrows():
        nombre_merge = row.get("nombre")
        if not isinstance(nombre_merge, str) or not nombre_merge.strip():
            continue
        if nombre_merge in vistos:
            continue
        vistos.add(nombre_merge)
        if nombre_merge in equivalencias:
            continue
        excel_sugerido = inverso.get(nombre_merge, nombre_merge).strip()

        ventas = {s: (_num(row.get(s)) if s in columnas else None) for s in SUCURSALES}
        stock = {s: (_num(row.get(f"{s}_stock")) if f"{s}_stock" in columnas else None) for s in SUCURSALES}
        candidatos.append(
            {
                "nombre_merge": nombre_merge,
                "nombre_excel_sugerido": excel_sugerido,
                "en_json": nombre_merge in inverso,
                "ventas": ventas,
                "stock": stock,
                "fabrica": _num(row.get("fabrica")) if "fabrica" in columnas else None,
                "valor": _num(row.get("valor")) if "valor" in columnas else None,
                "total_ventas": sum(v for v in ventas.values() if v is not None),
                "total_stock": sum(v for v in stock.values() if v is not None),
            }
        )
    return candidatos


def agregar_seleccionados(
    model: dict,
    seleccionados: list[dict],
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> dict:
    """Agrega varios productos al modelo de forma transaccional y actualiza el mapeo JSON.

    Cada elemento de ``seleccionados``: {
        "nombre_merge": str,
        "nombre_excel": str,
        "despues_de_fila": int,
        "guardar_json": bool,
    }
    """
    if not seleccionados:
        raise ValueError("No hay productos seleccionados para agregar.")
    nombre_hoja = nombre_hoja or SHEET_NAME_DEFAULT
    json_file = Path(json_file)
    if not json_file.exists():
        raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")

    copia = copy.deepcopy(model)
    sheet = get_sheet(copia, nombre_hoja)
    filas_producto = {p["fila"] for p in operaciones.listar_productos(copia, nombre_hoja)}

    # procesar filas de abajo hacia arriba; las secciones (vacías o por id) se resuelven dinámicamente
    ordenados = sorted(
        seleccionados,
        key=lambda s: int(s["despues_de_fila"]) if s.get("despues_de_fila") is not None else -1,
        reverse=True,
    )
    agregados: list[dict] = []
    mapeo = cargar_mapeo(json_file)
    mapeo_original = copy.deepcopy(mapeo)

    for sel in ordenados:
        nombre_excel = (sel.get("nombre_excel") or "").strip()
        if not nombre_excel:
            raise ValueError("El nombre en Excel no puede estar vacío.")
        if sel.get("seccion_id") is not None and sel.get("despues_de_fila") is None:
            res = operaciones.agregar_producto_en_seccion(
                copia,
                nombre_excel,
                int(sel["seccion_id"]),
                nombre_merge=sel.get("nombre_merge"),
                nombre_hoja=nombre_hoja,
            )
        else:
            despues = int(sel["despues_de_fila"])
            if despues not in filas_producto:
                raise ValueError(f"La fila de referencia {despues} no es una fila de producto válida.")
            res = operaciones.agregar_producto(
                copia,
                nombre_excel,
                despues,
                nombre_merge=sel.get("nombre_merge"),
                nombre_hoja=nombre_hoja,
            )
        if sel.get("guardar_json", True) and sel.get("nombre_merge") and nombre_excel != sel["nombre_merge"]:
            mapeo[nombre_excel] = sel["nombre_merge"]
        elif sel.get("guardar_json", True) and sel.get("nombre_merge") and nombre_excel in mapeo:
            # ya existía una equivalencia para ese nombre: actualizarla
            mapeo[nombre_excel] = sel["nombre_merge"]
        agregados.append(res)

    # éxito: aplicar cambios al modelo original y guardar JSON
    model.clear()
    model.update(copia)
    respaldo_mapeo = None
    if mapeo != mapeo_original:
        respaldo_mapeo = _guardar_mapeo_con_respaldo(mapeo, json_file)

    return {
        "agregados": agregados,
        "json_actualizado": mapeo != mapeo_original,
        "respaldo_mapeo": str(respaldo_mapeo) if respaldo_mapeo else None,
        "resumen": f"{len(agregados)} producto(s) agregados al Excel base",
    }
