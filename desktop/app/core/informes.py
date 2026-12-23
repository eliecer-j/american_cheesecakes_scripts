"""Informes: espacios de trabajo aislados (carpeta + registro SQLite + archivos + historial)."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from . import ajustes, db, paths


# --------------------------------------------------------------------------- contexto de rutas
@dataclass
class ReportContext:
    """Rutas de trabajo de un informe concreto."""

    informe: dict
    data_root: Path

    @property
    def base_dir(self) -> Path:
        return self.data_root / self.informe["carpeta"]

    @property
    def nombre(self) -> str:
        return self.informe["nombre"]

    @property
    def ventas_mod_dir(self) -> Path:
        return self.base_dir / "ventas_mod"

    @property
    def ventas_input_file(self) -> Path:
        return self.ventas_mod_dir / "Ventas_Rango_de_fechas.xls"

    @property
    def resultado_dir(self) -> Path:
        return self.base_dir / "resultado"

    @property
    def resultado_file(self) -> Path:
        return self.resultado_dir / "resultado.csv"

    @property
    def informes_dir(self) -> Path:
        return self.base_dir / "informes"

    @property
    def backups_dir(self) -> Path:
        return self.base_dir / "backups"

    @property
    def ventas_compilatorio_dir(self) -> Path:
        return self.base_dir / "ventas_compilatorio"

    @property
    def ventas_mes_output(self) -> Path:
        return self.ventas_compilatorio_dir / "resultados.xlsx"

    @property
    def stock_file(self) -> Path:
        return self.base_dir / "test_stock.txt"

    def ensure_dirs(self) -> None:
        for carpeta in (
            self.base_dir,
            self.ventas_mod_dir,
            self.resultado_dir,
            self.informes_dir,
            self.backups_dir,
            self.ventas_compilatorio_dir,
        ):
            carpeta.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- utilidades
def _fecha_str(fecha: str | date | datetime | None = None) -> str:
    if fecha is None:
        return date.today().isoformat()
    if isinstance(fecha, (date, datetime)):
        return fecha.strftime("%Y-%m-%d")
    texto = str(fecha).strip()
    try:
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("La fecha debe tener el formato YYYY-MM-DD.") from exc
    return texto


def _raiz(path: str | Path | None = None) -> Path:
    return Path(path).parent if path else paths.data_dir()


def _sanitizar_carpeta(nombre: str) -> str:
    limpio = re.sub(r"[^\w\-. ]+", "", nombre, flags=re.UNICODE).strip()
    limpio = re.sub(r"\s+", "_", limpio)
    limpio = limpio.strip("._-") or "informe"
    return limpio


def _fila_a_dict(row, con=None) -> dict:
    datos = {
        "id": row["id"],
        "nombre": row["nombre"],
        "fecha_reporte": row["fecha_reporte"],
        "descripcion": row["descripcion"],
        "creado_por": row["creado_por"],
        "creado_en": row["creado_en"],
        "carpeta": row["carpeta"],
        "estado": row["estado"],
    }
    if con is not None:
        datos["n_archivos"] = con.execute(
            "SELECT COUNT(*) AS n FROM archivos_informe WHERE informe_id = ?", (datos["id"],)
        ).fetchone()["n"]
        datos["n_ejecuciones"] = con.execute(
            "SELECT COUNT(*) AS n FROM historial WHERE informe_id = ?", (datos["id"],)
        ).fetchone()["n"]
        ultima = con.execute(
            """SELECT MAX(COALESCE((SELECT MAX(fecha) FROM historial WHERE informe_id = ?), ''),
                            COALESCE((SELECT MAX(fecha) FROM archivos_informe WHERE informe_id = ?), ''),
                            ?) AS u""",
            (datos["id"], datos["id"], datos["creado_en"]),
        ).fetchone()["u"]
        datos["ultima_actividad"] = ultima
        datos["descripcion"] = datos["descripcion"] or ""
    return datos


# --------------------------------------------------------------------------- CRUD
def sugerir_nombre(fecha: str | date | datetime | None = None, path: str | Path | None = None) -> str:
    fecha_s = _fecha_str(fecha)
    base = f"{ajustes.informe_prefijo(path)}{fecha_s}"
    con = db.conectar(path)
    try:
        existentes = {
            r["nombre"].lower() for r in con.execute("SELECT nombre FROM informes").fetchall()
        }
    finally:
        con.close()
    if base.lower() not in existentes:
        return base
    n = 2
    while f"{base}_{n}".lower() in existentes:
        n += 1
    return f"{base}_{n}"


def crear_informe(
    nombre: str | None = None,
    fecha_reporte: str | date | datetime | None = None,
    descripcion: str = "",
    usuario: str | None = None,
    path: str | Path | None = None,
) -> dict:
    """Crea el registro en SQLite, la carpeta del informe (con stock y subcarpetas) y devuelve el informe."""
    fecha_s = _fecha_str(fecha_reporte)
    nombre = (nombre or "").strip() or sugerir_nombre(fecha_s, path)
    if len(nombre) > 80:
        raise ValueError("El nombre del informe es demasiado largo (máximo 80 caracteres).")

    con = db.conectar(path)
    try:
        if con.execute("SELECT 1 FROM informes WHERE nombre = ? COLLATE NOCASE", (nombre,)).fetchone():
            raise ValueError(f"Ya existe un informe llamado '{nombre}'.")
        carpeta_nombre = _sanitizar_carpeta(nombre)
        rel = Path("reportes") / carpeta_nombre
        raiz = _raiz(path)
        destino = raiz / rel
        sufijo = 2
        while destino.exists():
            rel = Path("reportes") / f"{carpeta_nombre}_{sufijo}"
            destino = raiz / rel
            sufijo += 1
        creado_en = datetime.now().isoformat(timespec="seconds")
        with con:
            cur = con.execute(
                """INSERT INTO informes (nombre, fecha_reporte, descripcion, creado_por, creado_en, carpeta, estado)
                   VALUES (?, ?, ?, ?, ?, ?, 'abierto')""",
                (nombre, fecha_s, (descripcion or "").strip(), usuario, creado_en, rel.as_posix()),
            )
            informe_id = cur.lastrowid
        fila = con.execute("SELECT * FROM informes WHERE id = ?", (informe_id,)).fetchone()
        informe = _fila_a_dict(fila, con)
    finally:
        con.close()

    ctx = contexto(informe, path)
    ctx.ensure_dirs()
    # el stock de trabajo se copia del maestro (o del configurado en Ajustes) para cada informe
    origen_stock = ajustes.stock_semilla_path(path)
    if not origen_stock.exists():
        origen_stock = paths.stock_file()
    if origen_stock.exists() and not ctx.stock_file.exists():
        shutil.copy2(origen_stock, ctx.stock_file)
    return informe


def obtener_informe(informe_id: int, path: str | Path | None = None) -> dict | None:
    con = db.conectar(path)
    try:
        fila = con.execute("SELECT * FROM informes WHERE id = ?", (int(informe_id),)).fetchone()
        return _fila_a_dict(fila, con) if fila else None
    finally:
        con.close()


def obtener_por_nombre(nombre: str, path: str | Path | None = None) -> dict | None:
    con = db.conectar(path)
    try:
        fila = con.execute("SELECT * FROM informes WHERE nombre = ? COLLATE NOCASE", (nombre,)).fetchone()
        return _fila_a_dict(fila, con) if fila else None
    finally:
        con.close()


def listar_informes(path: str | Path | None = None) -> list[dict]:
    con = db.conectar(path)
    try:
        filas = con.execute("SELECT * FROM informes ORDER BY id DESC").fetchall()
        return [_fila_a_dict(f, con) for f in filas]
    finally:
        con.close()


def contar_informes(path: str | Path | None = None) -> int:
    con = db.conectar(path)
    try:
        return int(con.execute("SELECT COUNT(*) AS n FROM informes").fetchone()["n"])
    finally:
        con.close()


def actualizar_descripcion(informe_id: int, descripcion: str, path: str | Path | None = None) -> None:
    con = db.conectar(path)
    try:
        with con:
            con.execute("UPDATE informes SET descripcion = ? WHERE id = ?", ((descripcion or "").strip(), int(informe_id)))
    finally:
        con.close()


def eliminar_informe(
    informe_id: int,
    borrar_carpeta: bool = False,
    path: str | Path | None = None,
) -> dict:
    """Elimina el informe, su historial y sus archivos registrados. Opcionalmente borra la carpeta."""
    informe = obtener_informe(informe_id, path)
    if not informe:
        raise ValueError(f"No existe el informe con id {informe_id}.")
    ctx = contexto(informe)
    con = db.conectar(path)
    try:
        with con:
            con.execute("DELETE FROM historial WHERE informe_id = ?", (int(informe_id),))
            con.execute("DELETE FROM archivos_informe WHERE informe_id = ?", (int(informe_id),))
            con.execute("DELETE FROM informes WHERE id = ?", (int(informe_id),))
    finally:
        con.close()

    carpeta_borrada = None
    if borrar_carpeta and ctx.base_dir.exists():
        raiz = (_raiz(path) / "reportes").resolve()
        destino = ctx.base_dir.resolve()
        if raiz == destino or raiz not in destino.parents:
            raise ValueError("La carpeta del informe no está dentro de data/reportes; no se borró.")
        shutil.rmtree(destino)
        carpeta_borrada = str(destino)
    return {"informe": informe, "carpeta_borrada": carpeta_borrada}


def contexto(informe: dict, path: str | Path | None = None) -> ReportContext:
    return ReportContext(informe=informe, data_root=_raiz(path))


# --------------------------------------------------------------------------- archivos del informe
def registrar_archivo(
    informe_id: int,
    proceso: str,
    ruta: str | Path,
    categoria: str = "salida",
    path: str | Path | None = None,
) -> None:
    ruta_s = str(ruta)
    nombre = Path(ruta).name
    fecha = datetime.now().isoformat(timespec="seconds")
    con = db.conectar(path)
    try:
        with con:
            con.execute(
                "DELETE FROM archivos_informe WHERE informe_id = ? AND ruta = ?",
                (int(informe_id), ruta_s),
            )
            con.execute(
                """INSERT INTO archivos_informe (informe_id, proceso, ruta, nombre, categoria, fecha)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (int(informe_id), proceso, ruta_s, nombre, categoria, fecha),
            )
    finally:
        con.close()


def listar_archivos(
    informe_id: int,
    proceso: str | None = None,
    path: str | Path | None = None,
) -> list[dict]:
    con = db.conectar(path)
    try:
        if proceso:
            filas = con.execute(
                "SELECT * FROM archivos_informe WHERE informe_id = ? AND proceso = ? ORDER BY proceso, id DESC",
                (int(informe_id), proceso),
            ).fetchall()
        else:
            filas = con.execute(
                "SELECT * FROM archivos_informe WHERE informe_id = ? ORDER BY proceso, id DESC",
                (int(informe_id),),
            ).fetchall()
        return [
            {
                "id": f["id"],
                "informe_id": f["informe_id"],
                "proceso": f["proceso"],
                "ruta": f["ruta"],
                "nombre": f["nombre"],
                "categoria": f["categoria"],
                "fecha": f["fecha"],
            }
            for f in filas
        ]
    finally:
        con.close()


# --------------------------------------------------------------------------- migración de datos previos
def _copiar_archivos(origen: Path, destino: Path) -> list[Path]:
    copiados: list[Path] = []
    if not origen.is_dir():
        return copiados
    destino.mkdir(parents=True, exist_ok=True)
    for item in origen.iterdir():
        if item.is_file() and item.name != ".gitkeep":
            objetivo = destino / item.name
            shutil.copy2(item, objetivo)
            copiados.append(objetivo)
    return copiados


def migrar_datos_iniciales(usuario: str = "sistema", path: str | Path | None = None) -> dict | None:
    """Si no existe ningún informe, crea el inicial con la fecha de hoy y migra los datos de data/.

    Devuelve el informe creado o ``None`` si ya había informes.
    """
    if contar_informes(path) > 0:
        return None
    hoy = date.today().isoformat()
    informe = crear_informe(
        nombre=sugerir_nombre(hoy, path),
        fecha_reporte=hoy,
        descripcion="Informe inicial (migración de los datos existentes)",
        usuario=usuario,
        path=path,
    )
    ctx = contexto(informe, path)
    raiz = _raiz(path)

    # ventas_mod
    for archivo in _copiar_archivos(raiz / "ventas_mod", ctx.ventas_mod_dir):
        if archivo.suffix.lower() == ".csv":
            registrar_archivo(informe["id"], "ventas", archivo, "salida", path)

    # resultado
    for archivo in _copiar_archivos(raiz / "resultado", ctx.resultado_dir):
        if archivo.name.lower() == "resultado.csv":
            registrar_archivo(informe["id"], "merge", archivo, "salida", path)

    # informes generados
    for archivo in _copiar_archivos(raiz / "base" / "informes", ctx.informes_dir):
        registrar_archivo(informe["id"], "auto", archivo, "salida", path)

    # ventas_compilatorio
    for archivo in _copiar_archivos(raiz / "ventas_compilatorio", ctx.ventas_compilatorio_dir):
        if archivo.suffix.lower() == ".xlsx":
            registrar_archivo(informe["id"], "ventas_mes", archivo, "salida", path)

    # el historial previo (sin informe) pasa a pertenecer al informe inicial
    con = db.conectar(path)
    try:
        with con:
            con.execute("UPDATE historial SET informe_id = ? WHERE informe_id IS NULL", (informe["id"],))
    finally:
        con.close()
    return obtener_informe(informe["id"], path)
