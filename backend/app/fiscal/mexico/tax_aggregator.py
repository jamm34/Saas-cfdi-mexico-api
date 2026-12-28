from decimal import Decimal

from app.models.invoice_item import InvoiceItem


def aggregate_taxes(items: list[InvoiceItem]) -> dict:

    traslados = {}
    retenciones = {}

    for item in items:

        for tax in item.taxes:

            if tax.tax_type == "traslado":

                key = (
                    tax.tax_code,
                    tax.factor_type,
                    tax.rate
                )

                if key not in traslados:
                    traslados[key] = {
                        "base": Decimal("0"),
                        "amount": Decimal("0")
                    }

                traslados[key]["base"] += tax.base

                if tax.amount is not None:
                    traslados[key]["amount"] += tax.amount

            elif tax.tax_type == "retencion":

                key = tax.tax_code

                if key not in retenciones:
                    retenciones[key] = Decimal("0")

                if tax.amount is not None:
                    retenciones[key] += tax.amount

    return {
        "traslados": traslados,
        "retenciones": retenciones
    }


def calculate_tax_totals(
    aggregated_taxes: dict
) -> dict[str, Decimal]:

    total_traslados = sum(
        (
            group["amount"]
            for group in aggregated_taxes["traslados"].values()
        ),
        Decimal("0")
    )

    total_retenciones = sum(
        aggregated_taxes["retenciones"].values(),
        Decimal("0")
    )

    return {
        "total_traslados": total_traslados,
        "total_retenciones": total_retenciones
    }