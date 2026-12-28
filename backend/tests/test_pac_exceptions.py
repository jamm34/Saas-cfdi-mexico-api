import pytest

from app.fiscal.mexico.pac.exceptions import PACRejectedError


def test_pac_rejected_error():
    error = PACRejectedError(
        message="El CFDI fue rechazado",
        code="CFDI_TEST"
    )

    assert isinstance(error, Exception)
    assert error.message == "El CFDI fue rechazado"
    assert error.code == "CFDI_TEST"
    assert str(error) == "El CFDI fue rechazado"


def test_pac_rejected_error_without_code():
    error = PACRejectedError(
        message="Error de validación"
    )

    assert error.message == "Error de validación"
    assert error.code is None