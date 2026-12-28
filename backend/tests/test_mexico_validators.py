import pytest

from app.fiscal.mexico.validators import validate_rfc


@pytest.mark.parametrize(
    "rfc, expected",
    [
        ("XAXX010101000", True),
        ("xaxx010101000", True),
        ("ABC010101AB1", True),
        ("ABCD010101AB1", True),
        ("RFC123", False),
        ("", False),
        ("123456789", False),
        ("ABC010101AB12", False),
    ]
)
def test_validate_rfc(rfc, expected):
    assert validate_rfc(rfc) is expected