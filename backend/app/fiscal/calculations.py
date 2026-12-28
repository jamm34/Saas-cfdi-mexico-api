from decimal import Decimal


def calculate_tax(
    base: Decimal,
    rate: Decimal
) -> Decimal:

    return base * rate


def validate_tax_amount(
    base: Decimal,
    rate: Decimal,
    amount: Decimal
) -> bool:

    expected_amount = calculate_tax(
        base,
        rate
    )

    return expected_amount == amount
