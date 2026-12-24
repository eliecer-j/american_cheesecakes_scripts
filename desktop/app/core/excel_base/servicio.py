"""Servicio de alto nivel para cargar, guardar y regenerar el Excel base."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from .. import ajustes, paths
from .extractor import extraer_modelo
from .generador import SHEET_NAME_DEFAULT, build_workbook, load_model, save_model, workbook_to_model


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


# --------------------------------------------------------------------------- sincronización Excel <-> plantilla
def marcar_sincronizado(
    excel_file: str | Path | None = None,
    model_file: str | Path | None = None,
) -> None:
    """Guarda la marca de sincronización con el hash actual del Excel base y de la plantilla."""
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    marca: dict[str, str] = {}
    if excel_file.exists():
        marca["excel_sha256"] = _sha256(excel_file)
    if model_file.exists():
        marca["json_sha256"] = _sha256(model_file)
    if not marca:
        return
    sync_file = paths.plantilla_sync_file()
    sync_file.parent.mkdir(parents=True, exist_ok=True)
    sync_file.write_text(json.dumps(marca, ensure_ascii=False, indent=1), encoding="utf-8")


def _leer_marca_sync() -> dict:
    try:
        datos = json.loads(paths.plantilla_sync_file().read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def excel_modificado_externamente(
    excel_file: str | Path | None = None,
    model_file: str | Path | None = None,
) -> bool:
    """Indica si ``base_0.xlsx`` cambió fuera de la app desde la última sincronización."""
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    if not excel_file.exists() or not model_file.exists():
        return False
    marca = _leer_marca_sync()
    if not marca.get("excel_sha256"):
        # primera vez: tomar el estado actual como línea base
        marcar_sincronizado(excel_file, model_file)
        return False
    return marca.get("excel_sha256") != _sha256(excel_file)


def plantilla_pendiente_de_regenerar(
    excel_file: str | Path | None = None,
    model_file: str | Path | None = None,
) -> bool:
    """Indica si la plantilla cambió pero el Excel base todavía no se regeneró."""
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    if not excel_file.exists() or not model_file.exists():
        return False
    marca = _leer_marca_sync()
    if not marca.get("excel_sha256") or not marca.get("json_sha256"):
        return False
    return (
        marca.get("json_sha256") != _sha256(model_file)
        and marca.get("excel_sha256") == _sha256(excel_file)
    )


# --------------------------------------------------------------------------- carga / respaldos
def cargar_modelo(model_file: str | Path | None = None, excel_file: str | Path | None = None) -> dict:
    """Carga la plantilla JSON. Si no existe, la extrae del Excel base actual."""
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    if model_file.exists():
        return load_model(model_file)
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    if not excel_file.exists():
        raise FileNotFoundError(f"No existe la plantilla ({model_file}) ni el Excel base ({excel_file}).")
    modelo = extraer_modelo(excel_file, model_file, origen="base/base_0.xlsx")
    marcar_sincronizado(excel_file, model_file)
    return modelo


def respaldar_excel_base(excel_file: str | Path | None = None, backups: str | Path | None = None) -> Path | None:
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    if not excel_file.exists():
        return None
    backups_dir = Path(backups) if backups else paths.backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    destino = backups_dir / f"base_0_{ahora.strftime('%Y-%m-%d-%H-%M-%S')}.xlsx"
    if destino.exists():
        destino = backups_dir / f"base_0_{ahora.strftime('%Y-%m-%d-%H-%M-%S-%f')}.xlsx"
    shutil.copy2(excel_file, destino)
    return destino


def respaldar_plantilla_json(model_file: str | Path | None = None, backups: str | Path | None = None) -> Path | None:
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    if not model_file.exists():
        return None
    backups_dir = Path(backups) if backups else paths.plantilla_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    destino = backups_dir / f"{model_file.stem}_{ahora.strftime('%Y-%m-%d-%H-%M-%S')}.json"
    if destino.exists():
        destino = backups_dir / f"{model_file.stem}_{ahora.strftime('%Y-%m-%d-%H-%M-%S-%f')}.json"
    shutil.copy2(model_file, destino)
    return destino


def _conservar_meta(anterior: dict, nuevo: dict) -> None:
    """Conserva metadatos de la plantilla anterior que sigan existiendo en el Excel importado."""
    meta_anterior = anterior.get("meta") if isinstance(anterior, dict) else None
    if not isinstance(meta_anterior, dict):
        return
    from . import operaciones

    nombres_por_hoja: dict[str, set[str]] = {}
    for hoja in nuevo.get("hojas", []):
        try:
            nombres_por_hoja[hoja["nombre"]] = {
                str(n).strip().upper() for n in operaciones.nombres_en_excel(nuevo, hoja["nombre"])
            }
        except Exception:
            nombres_por_hoja[hoja["nombre"]] = set()
    agregados = meta_anterior.get("productos_agregados") or []
    filtrados = [
        item
        for item in agregados
        if isinstance(item, dict)
        and str(item.get("nombre", "")).strip().upper()
        in nombres_por_hoja.get(item.get("hoja") or SHEET_NAME_DEFAULT, set())
    ]
    meta = dict(meta_anterior)
    meta["productos_agregados"] = filtrados
    nuevo["meta"] = meta


# --------------------------------------------------------------------------- importar / regenerar
def importar_excel_base(
    excel_file: str | Path | None = None,
    model_file: str | Path | None = None,
    log=None,
) -> dict:
    """Importa los cambios hechos en ``base_0.xlsx`` hacia la plantilla JSON (con respaldos)."""
    from openpyxl import load_workbook

    log = log or (lambda *_: None)
    excel_file = Path(excel_file) if excel_file else paths.base_excel()
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    if not excel_file.exists():
        raise FileNotFoundError(f"No existe el Excel base: {excel_file}")

    log("Leyendo Excel base…")
    wb = load_workbook(excel_file)
    hoja_base = (ajustes.obtener("auto_hoja_base", SHEET_NAME_DEFAULT) or SHEET_NAME_DEFAULT).strip()
    if hoja_base not in wb.sheetnames:
        raise ValueError(
            f"El Excel base no contiene la hoja '{hoja_base}' necesaria para generar los informes."
        )
    nuevo = workbook_to_model(wb, origen="base/base_0.xlsx")

    anterior = None
    if model_file.exists():
        try:
            anterior = load_model(model_file)
        except Exception:
            anterior = {}
        _conservar_meta(anterior, nuevo)

    log("Creando respaldos…")
    respaldo_excel = respaldar_excel_base(excel_file)
    respaldo_plantilla = respaldar_plantilla_json(model_file)
    if respaldo_excel:
        log(f"Respaldo del Excel: {respaldo_excel.name}")
    if respaldo_plantilla:
        log(f"Respaldo de la plantilla: {respaldo_plantilla.name}")

    log(f"Guardando plantilla desde {excel_file.name}…")
    save_model(nuevo, model_file)

    # Sincronizar el mapeo de equivalencias con los nombres del Excel importado
    from .. import nuevos_productos as np_mapeo

    mapeo_res = np_mapeo.sincronizar_mapeo_con_modelo(anterior, nuevo, paths.json_productos())
    if mapeo_res.get("actualizado"):
        log(
            "Mapeo JSON actualizado: "
            f"{len(mapeo_res.get('renombrados') or {})} renombrado(s), "
            f"{len(mapeo_res.get('eliminados') or [])} eliminado(s)."
        )
    marcar_sincronizado(excel_file, model_file)
    log(f"Plantilla actualizada: {model_file}")

    respaldos = {
        "excel": str(respaldo_excel) if respaldo_excel else None,
        "plantilla": str(respaldo_plantilla) if respaldo_plantilla else None,
        "mapeo": mapeo_res.get("respaldo"),
    }
    respaldo_principal = respaldos["plantilla"] or respaldos["excel"]
    hojas = len(nuevo.get("hojas", []))
    salidas = [str(excel_file), str(model_file)]
    if mapeo_res.get("actualizado"):
        salidas.append(str(paths.json_productos()))
    return {
        "salidas": salidas,
        "respaldo": respaldo_principal,
        "respaldos": respaldos,
        "resumen": f"Plantilla importada desde {excel_file.name} ({hojas} hoja(s))",
        "extra": {
            "importado_desde": str(excel_file),
            "respaldo_excel": respaldos["excel"],
            "respaldo_plantilla": respaldos["plantilla"],
            "respaldo_mapeo": respaldos["mapeo"],
            "mapeo_actualizado": bool(mapeo_res.get("actualizado")),
            "mapeo_renombrados": mapeo_res.get("renombrados") or {},
            "mapeo_eliminados": mapeo_res.get("eliminados") or [],
        },
    }


def regenerar_excel_base(
    model: dict,
    model_file: str | Path | None = None,
    excel_file: str | Path | None = None,
    hacer_respaldo: bool | None = None,
    log=None,
) -> dict:
    """Guarda el modelo JSON y regenera el .xlsx base (con respaldo previo si está activado en Ajustes)."""
    log = log or (lambda *_: None)
    if hacer_respaldo is None:
        hacer_respaldo = ajustes.obtener_bool("base_respaldo_auto", True)
    model_file = Path(model_file) if model_file else paths.plantilla_excel()
    excel_file = Path(excel_file) if excel_file else paths.base_excel()

    log("Construyendo libro desde la plantilla…")
    wb = build_workbook(model)

    respaldo = respaldar_excel_base(excel_file) if hacer_respaldo else None
    if respaldo:
        log(f"Respaldo creado: {respaldo.name}")

    save_model(model, model_file)
    log(f"Plantilla guardada: {model_file.name}")

    excel_file.parent.mkdir(parents=True, exist_ok=True)
    temporal = excel_file.with_suffix(".xlsx.tmp")
    wb.save(temporal)
    os.replace(temporal, excel_file)
    marcar_sincronizado(excel_file, model_file)
    log(f"Excel base regenerado: {excel_file}")

    salidas = [str(excel_file), str(model_file)]
    return {
        "salidas": salidas,
        "respaldo": str(respaldo) if respaldo else None,
        "resumen": "Excel base regenerado desde la plantilla",
    }
