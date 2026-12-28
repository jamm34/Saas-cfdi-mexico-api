import json

import httpx
import pytest

from app.fiscal.mexico.pac import formas_digitales


@pytest.fixture
def xml_firmado():
    return b"<xml-firmado-simulado/>"


def configurar_respuesta(monkeypatch, status_code, body):

    def handler(request):

        assert request.method == "POST"

        assert (
            request.headers["Authorization"]
            == "Bearer TOKEN_SIMULADO"
        )

        return httpx.Response(
            status_code,
            json=body
        )

    transport = httpx.MockTransport(handler)

    original_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(
        formas_digitales.httpx,
        "Client",
        fake_client
    )


# 1. RESPUESTA EXITOSA SIMULADA
def test_pac_respuesta_exitosa(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 200,
            "data": {
                "xmlTimbrado": "<xml-timbrado-simulado/>"
            }
        }
    )

    monkeypatch.setattr(
        formas_digitales,
        "validate_stamped_xml",
        lambda **kwargs: True
    )

    monkeypatch.setattr(
        formas_digitales,
        "extract_timbre_uuid",
        lambda xml: "UUID-SIMULADO"
    )

    result = formas_digitales.timbrar_cfdi(
        xml_firmado=xml_firmado,
        token="TOKEN_SIMULADO"
    )

    assert result["status"] == 200
    assert result["uuid"] == "UUID-SIMULADO"


# 2. ERROR HTTP 503
def test_pac_error_503(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        503,
        {"error": "Service Unavailable"}
    )

    with pytest.raises(httpx.HTTPStatusError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 3. ERROR HTTP 401
def test_pac_error_401(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        401,
        {"error": "Unauthorized"}
    )

    with pytest.raises(httpx.HTTPStatusError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 4. RECHAZO DEL PAC
def test_pac_rechazo(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 400,
            "message": "CFDI rechazado"
        }
    )

    with pytest.raises(ValueError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 5. RESPUESTA SIN DATA
def test_pac_sin_data(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 200
        }
    )

    with pytest.raises(ValueError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 6. RESPUESTA SIN XML TIMBRADO
def test_pac_sin_xml(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 200,
            "data": {}
        }
    )

    with pytest.raises(ValueError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 7. XML MODIFICADO
def test_pac_xml_modificado(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 200,
            "data": {
                "xmlTimbrado": "<xml-alterado/>"
            }
        }
    )

    def fake_validate(**kwargs):
        raise ValueError("XML modificado")

    monkeypatch.setattr(
        formas_digitales,
        "validate_stamped_xml",
        fake_validate
    )

    with pytest.raises(ValueError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )


# 8. TIMBRE SIN UUID
def test_pac_sin_uuid(monkeypatch, xml_firmado):

    configurar_respuesta(
        monkeypatch,
        200,
        {
            "status": 200,
            "data": {
                "xmlTimbrado": "<xml-sin-uuid/>"
            }
        }
    )

    monkeypatch.setattr(
        formas_digitales,
        "validate_stamped_xml",
        lambda **kwargs: True
    )

    def fake_extract(xml):
        raise ValueError("UUID ausente")

    monkeypatch.setattr(
        formas_digitales,
        "extract_timbre_uuid",
        fake_extract
    )

    with pytest.raises(ValueError):
        formas_digitales.timbrar_cfdi(
            xml_firmado,
            "TOKEN_SIMULADO"
        )