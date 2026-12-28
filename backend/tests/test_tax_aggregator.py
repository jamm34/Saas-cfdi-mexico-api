from decimal import Decimal
from types import SimpleNamespace

from app.fiscal.mexico.tax_aggregator import aggregate_taxes

from app.fiscal.mexico.tax_aggregator import calculate_tax_totals


def test_aggregate_taxes():

    item1 = SimpleNamespace(
        taxes=[
            SimpleNamespace(
                tax_code="002",
                tax_type="traslado",
                factor_type="Tasa",
                rate=Decimal("0.160000"),
                base=Decimal("1000.00"),
                amount=Decimal("160.00")
            ),
            SimpleNamespace(
                tax_code="001",
                tax_type="retencion",
                factor_type="Tasa",
                rate=Decimal("0.100000"),
                base=Decimal("1000.00"),
                amount=Decimal("100.00")
            )
        ]
    )

    item2 = SimpleNamespace(
        taxes=[
            SimpleNamespace(
                tax_code="002",
                tax_type="traslado",
                factor_type="Tasa",
                rate=Decimal("0.160000"),
                base=Decimal("500.00"),
                amount=Decimal("80.00")
            )
        ]
    )

    result = aggregate_taxes([item1, item2])

    key = (
        "002",
        "Tasa",
        Decimal("0.160000")
    )

    assert result["traslados"][key]["base"] == Decimal("1500.00")

    assert result["traslados"][key]["amount"] == Decimal("240.00")

    assert result["retenciones"]["001"] == Decimal("100.00")



def test_calculate_tax_totals():

    aggregated = {
        "traslados": {
            ("002", "Tasa", Decimal("0.160000")): {
                "base": Decimal("1500.00"),
                "amount": Decimal("240.00")
            }
        },
        "retenciones": {
            "001": Decimal("100.00")
        }
    }

    result = calculate_tax_totals(aggregated)

    assert result["total_traslados"] == Decimal("240.00")
    assert result["total_retenciones"] == Decimal("100.00")