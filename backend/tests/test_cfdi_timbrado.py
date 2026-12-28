import pytest
import httpx

from app.services import cfdi_service
from types import SimpleNamespace
from unittest.mock import MagicMock

INVOICE_ID = 3
USER_ID = 1

UUID_SIMULADO = "24AE6C5E-7480-4028-A89F-642C7FAAEE79"

@pytest.fixture(autouse=True)
def mock_base_datos(monkeypatch):

    invoice = SimpleNamespace(
        id=INVOICE_ID,
        status="draft",
        external_uuid=None,
        pac_message=None
    )

    db = MagicMock()
    db.execute.return_value.rowcount = 1

    monkeypatch.setattr(
        cfdi_service,
        "get_invoice_for_cfdi",
        lambda **kwargs: (invoice, None, None)
    )

    monkeypatch.setattr(
        cfdi_service,
        "TEST_DB",
        db,
        raising=False
    )

    return db

@pytest.fixture
def mock_firma(monkeypatch):

    def fake_generate_signed_cfdi_xml(**kwargs):
        return b"<xml-firmado-simulado/>"

    monkeypatch.setattr(
        cfdi_service,
        "generate_signed_cfdi_xml",
        fake_generate_signed_cfdi_xml
    )


def ejecutar_timbrado():

    return cfdi_service.process_cfdi_timbre(
        db=cfdi_service.TEST_DB,
        invoice_id=INVOICE_ID,
        user_id=USER_ID,
        certificate_path=None,
        key_path=None,
        password=b""
    )


def simular_error_http(codigo):

    request = httpx.Request(
        "POST",
        "https://pac.example.test/timbrado"
    )

    response = httpx.Response(
        codigo,
        request=request
    )

    raise httpx.HTTPStatusError(
        f"HTTP {codigo}",
        request=request,
        response=response
    )


# 1. Timbrado exitoso simulado
# 1. Timbrado exitoso simulado
def test_timbrado_exitoso(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(xml_firmado):

        assert xml_firmado == b"<xml-firmado-simulado/>"

        return {
            "status": 200,
            "uuid": UUID_SIMULADO,
            "data": {
                "xmlTimbrado": "<xml-timbrado-simulado/>"
            }
        }

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "TIMBRADO"
    assert result["uuid"] == UUID_SIMULADO
    assert result["invoice_id"] == INVOICE_ID
    assert result["xml_timbrado"] == "<xml-timbrado-simulado/>"

    assert cfdi_service.TEST_DB.commit.called

# 2. Error HTTP 503
def test_error_503(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        simular_error_http(503)

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None
    assert result["message"] == "El PAC no confirmó el timbrado."


# 3. Tiempo de espera agotado
def test_timeout(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        raise httpx.ReadTimeout("Tiempo agotado")

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None


# 4. Error de conexión
def test_error_conexion(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        raise httpx.ConnectError("Sin conexión")

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None


# 5. Respuesta inválida
def test_respuesta_invalida(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        raise ValueError("Respuesta inválida del PAC")

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None


# 6. Respuesta sin UUID
def test_respuesta_sin_uuid(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        return {
            "status": 200,
            "uuid": None,
            "data": {
                "xmlTimbrado": "<xml-timbrado-simulado/>"
            }
        }

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None


# 7. Formato de respuesta incorrecto
def test_formato_incorrecto(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        return None

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None


# 8. Error HTTP 401
def test_error_autenticacion(monkeypatch, mock_firma):

    def fake_timbrar_cfdi(**kwargs):
        simular_error_http(401)

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = ejecutar_timbrado()

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert result["uuid"] is None
    assert result["message"] == "El PAC no confirmó el timbrado."