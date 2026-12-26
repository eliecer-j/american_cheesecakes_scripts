"""Verificación remota de la licencia de la aplicación."""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.request

LICENCIA_URL = "https://raw.githubusercontent.com/eliecer-j/licencias/refs/heads/main/licencias.json"
# La URL raw de GitHub puede quedar cacheada hasta 5 minutos en su CDN.
# La API de contenidos se consulta con un parámetro único para traer el valor actual.
LICENCIA_API_URL = "https://api.github.com/repos/eliecer-j/licencias/contents/licencias.json"
VARIABLE_LICENCIA = "achek_001_ventas_informe"
CORREO_CONTACTO = "eliecerjp47@gmail.com"
TIMEOUT_SEGUNDOS = 8.0


def parsear_licencia(texto: str, variable: str = VARIABLE_LICENCIA) -> bool:
    """Interpreta el contenido de licencias.json y devuelve si la variable está activa.

    Acepta el formato JSON normal y, como respaldo, una asignación JavaScript simple.
    Lanza ValueError si la respuesta no contiene la variable o el valor no es válido.
    """
    contenido = (texto or "").lstrip("\ufeff").strip()
    if not contenido:
        raise ValueError("La respuesta de licencia está vacía.")

    try:
        datos = json.loads(contenido)
    except Exception:
        patron = re.search(
            rf'["\']?{re.escape(variable)}["\']?\s*[:=]\s*(true|false|["\']true["\']|["\']false["\'])',
            contenido,
            flags=re.IGNORECASE,
        )
        if not patron:
            raise ValueError(f"La respuesta no contiene la variable '{variable}'.")
        return patron.group(1).strip("\"'").lower() == "true"

    if not isinstance(datos, dict) or variable not in datos:
        raise ValueError(f"La respuesta no contiene la variable '{variable}'.")
    valor = datos[variable]
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str):
        normalizado = valor.strip().lower()
        if normalizado in ("true", "false"):
            return normalizado == "true"
    raise ValueError(f"Valor inválido para la variable '{variable}'.")


def _solicitar_texto(url: str, timeout: float) -> str:
    peticion = urllib.request.Request(
        url,
        headers={
            "User-Agent": "GestorDeVentas-Licencia/1.0",
            "Cache-Control": "no-cache, no-store, max-age=0",
            "Pragma": "no-cache",
            "Accept": "application/vnd.github+json, text/plain",
        },
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        return respuesta.read().decode("utf-8", errors="replace")


def _texto_desde_api_github(texto_api: str) -> str:
    datos = json.loads(texto_api)
    if not isinstance(datos, dict):
        raise ValueError("Respuesta de API inválida.")
    contenido = datos.get("content")
    encoding = datos.get("encoding")
    if not contenido or encoding != "base64":
        raise ValueError("La respuesta de la API no contiene el archivo en base64.")
    return base64.b64decode(contenido).decode("utf-8", errors="replace")


def verificar_licencia(
    url: str = LICENCIA_URL,
    variable: str = VARIABLE_LICENCIA,
    timeout: float = TIMEOUT_SEGUNDOS,
) -> str:
    """Devuelve ``'ok'``, ``'vencida'`` o ``'sin_internet'``."""
    # 1) Intentar la API de GitHub con un parámetro único para evitar caché del CDN.
    url_api = f"{LICENCIA_API_URL}?ref=main&_={time.time_ns()}"
    texto = None
    try:
        texto_api = _solicitar_texto(url_api, timeout)
        texto = _texto_desde_api_github(texto_api)
    except urllib.error.HTTPError:
        texto = None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        # Puede ser un fallo SSL solo de la API (p. ej. cadena de certificados);
        # continuar con la URL raw antes de concluir que no hay internet.
        texto = None
    except Exception:
        texto = None

    if texto is not None:
        try:
            return "ok" if parsear_licencia(texto, variable) else "vencida"
        except Exception:
            pass

    # 2) Respaldo: URL raw indicada (puede tener unos minutos de caché en GitHub).
    try:
        texto = _solicitar_texto(url, timeout)
    except urllib.error.HTTPError:
        return "vencida"
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return "sin_internet"

    try:
        activa = parsear_licencia(texto, variable)
    except Exception:
        return "vencida"
    return "ok" if activa else "vencida"
