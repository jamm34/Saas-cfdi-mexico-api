from types import SimpleNamespace
from unittest.mock import MagicMock

from app.services import cfdi_service
from app.fiscal.mexico.pac.exceptions import PACRejectedError
import httpx

def test_cfdi_rejected(monkeypatch):
    invoice = SimpleNamespace(
        id=1,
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
        "generate_signed_cfdi_xml",
        lambda **kwargs: b"<xml/>"
    )

    def fake_timbrar_cfdi(**kwargs):
        raise PACRejectedError(
            message="CFDI rechazado por el PAC",
            code="TEST001"
        )

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = cfdi_service.process_cfdi_timbre(
        db=db,
        invoice_id=1,
        user_id=1,
        certificate_path=None,
        key_path=None,
        password=b""
    )

    assert result["status"] == "RECHAZADO"
    assert result["uuid"] is None
    assert result["code"] == "TEST001"

    assert invoice.status == "rechazado"
    assert invoice.pac_message == (
        "TEST001: CFDI rechazado por el PAC"
    )

    assert db.commit.call_count == 2



def test_cfdi_timeout(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    invoice = SimpleNamespace(
        id=1,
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
        "generate_signed_cfdi_xml",
        lambda **kwargs: b"<xml/>"
    )

    def fake_timbrar_cfdi(**kwargs):
        raise httpx.ReadTimeout(
            "Tiempo de espera agotado"
        )

    monkeypatch.setattr(
        cfdi_service,
        "timbrar_cfdi",
        fake_timbrar_cfdi
    )

    result = cfdi_service.process_cfdi_timbre(
        db=db,
        invoice_id=1,
        user_id=1,
        certificate_path=None,
        key_path=None,
        password=b""
    )

    assert result["status"] == "PENDIENTE_VERIFICACION"
    assert invoice.status == "pendiente_verificacion"
    assert invoice.external_uuid is None
    db.commit.assert_called()
