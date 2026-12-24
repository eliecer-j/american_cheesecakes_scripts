"""Pruebas de sincronización del mapeo gemini-code.json al renombrar/eliminar."""

from __future__ import annotations

import copy

from app.core import paths
from app.core import nuevos_productos as np
from app.core.excel_base import operaciones, servicio
from app.core.excel_base.generador import load_model


def test_renombrar_y_eliminar_en_mapeo_con_respaldo(data_tmp):
    json_file = paths.json_productos()
    mapeo_antes = np.cargar_mapeo(json_file)
    clave_vieja = "CAJA GALLETAS RODOLFO"
    clave_nueva = "CAJA GALLETAS RODOLFO NUEVA"
    valor = mapeo_antes[clave_vieja]

    res = np.renombrar_en_mapeo(json_file, clave_vieja, clave_nueva)
    assert res["actualizado"] is True
    assert res["respaldo"] and paths.Path(res["respaldo"]).exists()
    mapeo = np.cargar_mapeo(json_file)
    assert clave_vieja not in mapeo
    assert mapeo[clave_nueva] == valor
    assert clave_vieja in np.cargar_mapeo(res["respaldo"])

    res2 = np.eliminar_del_mapeo(json_file, [clave_nueva])
    assert res2["actualizado"] is True
    assert res2["respaldo"] and paths.Path(res2["respaldo"]).exists()
    mapeo = np.cargar_mapeo(json_file)
    assert clave_nueva not in mapeo
    assert clave_nueva in np.cargar_mapeo(res2["respaldo"])

    # si el nombre no existe no crea respaldo ni modifica
    res3 = np.renombrar_en_mapeo(json_file, "NO EXISTE", "OTRO")
    assert res3["actualizado"] is False


def test_sincronizar_mapeo_con_modelo_detecta_renombre_y_limpia_huerfanos(data_tmp):
    modelo_anterior = servicio.cargar_modelo()
    modelo_nuevo = copy.deepcopy(modelo_anterior)
    viejo = "CAJA GALLETAS RODOLFO"
    nuevo = "CAJA GALLETAS RODOLFO RENOMBRADA"
    prod = operaciones.buscar_producto_por_nombre(modelo_nuevo, viejo)
    assert prod is not None
    operaciones.renombrar_producto(modelo_nuevo, prod["fila"], nuevo)

    json_file = paths.json_productos()
    mapeo = np.cargar_mapeo(json_file)
    valor = mapeo[viejo]
    mapeo["PRODUCTO FANTASMA QUE NO EXISTE"] = "MERGE FANTASMA"
    np.guardar_mapeo(mapeo, json_file)

    res = np.sincronizar_mapeo_con_modelo(modelo_anterior, modelo_nuevo, json_file)
    assert res["actualizado"] is True
    assert res["respaldo"] and paths.Path(res["respaldo"]).exists()
    assert res["renombrados"].get(viejo) == nuevo
    assert "PRODUCTO FANTASMA QUE NO EXISTE" in res["eliminados"]

    actualizado = np.cargar_mapeo(json_file)
    assert viejo not in actualizado
    assert actualizado[nuevo] == valor
    assert "PRODUCTO FANTASMA QUE NO EXISTE" not in actualizado
    assert viejo in np.cargar_mapeo(res["respaldo"])
