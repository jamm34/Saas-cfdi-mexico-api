from decimal import Decimal
from types import SimpleNamespace

from lxml import etree

from app.fiscal.mexico.xml_generator import (
    create_cfdi_root,
    add_aggregated_taxes,
    CFDI_NAMESPACE
)


def test_xml_global_taxes():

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

    root = create_cfdi_root(
        fecha="2026-12-25T14:30:00",
        subtotal=Decimal("1500.00"),
        total=Decimal("1640.00"),
        moneda="MXN",
        lugar_expedicion="01000"
    )

    add_aggregated_taxes(
        root=root,
        items=[item1, item2]
    )

    ns = {"cfdi": CFDI_NAMESPACE}

    impuestos = root.find(
        "cfdi:Impuestos",
        namespaces=ns
    )

    assert impuestos is not None

    assert impuestos.get(
        "TotalImpuestosTrasladados"
    ) == "240.00"

    assert impuestos.get(
        "TotalImpuestosRetenidos"
    ) == "100.00"

    traslado = impuestos.find(
        "cfdi:Traslados/cfdi:Traslado",
        namespaces=ns
    )

    assert traslado is not None
    assert traslado.get("Base") == "1500.00"
    assert traslado.get("Importe") == "240.00"

    retencion = impuestos.find(
        "cfdi:Retenciones/cfdi:Retencion",
        namespaces=ns
    )

    assert retencion is not None
    assert retencion.get("Importe") == "100.00"