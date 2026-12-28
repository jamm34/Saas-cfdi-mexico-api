from decimal import Decimal

from app.fiscal.calculations import (
    calculate_tax,
    validate_tax_amount
)


def test_calculate_tax():
    result = calculate_tax(
        Decimal("1000.00"),
        Decimal("0.160000")
    )

    assert result == Decimal("160.00")


def test_valid_tax_amount():
    assert validate_tax_amount(
        Decimal("1000.00"),
        Decimal("0.160000"),
        Decimal("160.00")
    ) is True


def test_invalid_tax_amount():
    assert validate_tax_amount(
        Decimal("1000.00"),
        Decimal("0.160000"),
        Decimal("500.00")
    ) is False