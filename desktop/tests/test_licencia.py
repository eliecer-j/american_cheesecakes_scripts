"""Pruebas de la verificación remota de licencia (sin acceso real a internet)."""

from __future__ import annotations

import base64
import json
import urllib.error

from app.core import licencia


class _RespuestaFalsa:
    def __init__(self, cuerpo: bytes):
        self._cuerpo = cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self._cuerpo


def _api_respuesta(contenido: str) -> bytes:
    return json.dumps(
        {
            "encoding": "base64",
            "content": base64.b64encode(contenido.encode("utf-8")).decode("ascii"),
        }
    ).encode("utf-8")


def _mock_urlopen(monkeypatch, api_body: bytes | None, raw_body: bytes | None = None):
    llamadas = []

    def fake(req, timeout=None):
        llamadas.append(req.full_url)
        if "api.github.com" in req.full_url:
            if isinstance(api_body, Exception):
                raise api_body
            return _RespuestaFalsa(api_body or b"")
        if isinstance(raw_body, Exception):
            raise raw_body
        return _RespuestaFalsa(raw_body or b"")

    monkeypatch.setattr(licencia.urllib.request, "urlopen", fake)
    return llamadas


def test_urls_apuntan_al_json_de_licencias():
    assert licencia.LICENCIA_URL.endswith("/licencias.json")
    assert licencia.LICENCIA_API_URL.endswith("/licencias.json")


def test_parsear_licencia_json_true_y_false():
    assert licencia.parsear_licencia('{"achek_001_ventas_informe": true}') is True
    assert licencia.parsear_licencia('{"achek_001_ventas_informe": false}') is False
    # también acepta asignación JavaScript simple como respaldo
    assert licencia.parsear_licencia("var achek_001_ventas_informe = true;") is True
    assert licencia.parsear_licencia("achek_001_ventas_informe = 'false';") is False


def test_parsear_licencia_invalida():
    for texto in ("", "{}", '{"otra_variable": true}', "texto sin licencia", '{"achek_001_ventas_informe": 5}'):
        try:
            licencia.parsear_licencia(texto)
        except ValueError:
            continue
        raise AssertionError(f"Debió fallar con: {texto!r}")


def test_verificar_licencia_activa(monkeypatch):
    llamadas = _mock_urlopen(monkeypatch, _api_respuesta('{"achek_001_ventas_informe": true}'))
    assert licencia.verificar_licencia() == "ok"
    assert len(llamadas) == 1 and "api.github.com" in llamadas[0]
    assert "_=" in llamadas[0]  # evita caché del CDN


def test_verificar_licencia_vencida(monkeypatch):
    _mock_urlopen(monkeypatch, _api_respuesta('{"achek_001_ventas_informe": false}'))
    assert licencia.verificar_licencia() == "vencida"


def test_verificar_licencia_respuesta_invalida(monkeypatch):
    _mock_urlopen(monkeypatch, b"no es json", b"tampoco es licencia")
    assert licencia.verificar_licencia() == "vencida"


def test_verificar_licencia_fallback_raw_si_falla_api(monkeypatch):
    error_api = urllib.error.HTTPError(licencia.LICENCIA_API_URL, 403, "rate limit", {}, None)
    llamadas = _mock_urlopen(monkeypatch, error_api, b'{"achek_001_ventas_informe": false}')
    assert licencia.verificar_licencia() == "vencida"
    assert len(llamadas) == 2 and "api.github.com" in llamadas[0] and "raw.githubusercontent.com" in llamadas[1]


def test_verificar_licencia_api_ssl_falla_pero_raw_funciona(monkeypatch):
    import ssl

    error_ssl = urllib.error.URLError(
        ssl.SSLCertVerificationError(1, "certificate verify failed: certificate has expired")
    )
    llamadas = _mock_urlopen(
        monkeypatch,
        error_ssl,
        b'{"achek_001_ventas_informe": true}',
    )
    assert licencia.verificar_licencia() == "ok"
    assert len(llamadas) == 2
    assert "api.github.com" in llamadas[0]
    assert "raw.githubusercontent.com" in llamadas[1]


def test_verificar_licencia_sin_internet(monkeypatch):
    error = urllib.error.URLError("sin conexión")
    llamadas = _mock_urlopen(monkeypatch, error, error)
    assert licencia.verificar_licencia() == "sin_internet"
    assert len(llamadas) == 2


def test_verificar_licencia_timeout(monkeypatch):
    error = TimeoutError("tiempo agotado")
    _mock_urlopen(monkeypatch, error, error)
    assert licencia.verificar_licencia() == "sin_internet"


def test_verificar_licencia_api_respuesta_vieja_cacheada_no_es_problema(monkeypatch):
    # La API con parámetro único devuelve el valor nuevo; el raw cacheado no se usa.
    llamadas = _mock_urlopen(
        monkeypatch,
        _api_respuesta('{"achek_001_ventas_informe": false}'),
        b'{"achek_001_ventas_informe": true}',
    )
    assert licencia.verificar_licencia() == "vencida"
    assert len(llamadas) == 1
