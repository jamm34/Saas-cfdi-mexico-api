from decimal import Decimal

from lxml import etree
from datetime import datetime
from zoneinfo import ZoneInfo
from app.models.invoice import Invoice
from app.models.company import Company
from app.models.company_tax_profile import CompanyTaxProfile

from app.fiscal.mexico.xml_generator import (
    create_cfdi_root,
    add_cfdi_emisor,
    add_cfdi_receptor,
    add_cfdi_conceptos,
    add_cfdi_concepto,
    add_cfdi_impuestos,
    add_cfdi_traslados,
    add_cfdi_traslado,
    add_cfdi_retenciones,
    add_cfdi_retencion,
    add_aggregated_taxes
)

def build_cfdi(
    invoice: Invoice,
    company: Company,
    tax_profile: CompanyTaxProfile
) -> etree._Element:

    # 1. Crear el comprobante
    root = create_cfdi_root(
        fecha=datetime.now(
            ZoneInfo("America/Mexico_City")
            ).strftime("%Y-%m-%dT%H:%M:%S"),
        subtotal=invoice.subtotal,
        total=invoice.total,
        moneda=invoice.currency,
        lugar_expedicion=tax_profile.postal_code,
        metodo_pago=invoice.payment_method,
        forma_pago=invoice.payment_form
    )

    # 2. Agregar el emisor
    add_cfdi_emisor(
        root=root,
        rfc=tax_profile.tax_identifier,
        nombre=company.name,
        regimen_fiscal=tax_profile.tax_regime
    )

    # 3. Agregar el receptor
    receiver = invoice.receiver

    add_cfdi_receptor(
        root=root,
        rfc=receiver.tax_identifier,
        nombre=receiver.name,
        domicilio_fiscal=receiver.postal_code,
        regimen_fiscal=receiver.tax_regime,
        uso_cfdi=receiver.country_specific_data["cfdi_use"]
    )
    # 4. Crear el contenedor de conceptos
    conceptos = add_cfdi_conceptos(root)

    # 5. Recorrer los conceptos de la factura
    for item in invoice.items:

        # Crear el concepto
        concepto = add_cfdi_concepto(
            conceptos=conceptos,
            clave_prod_serv=item.product_code,
            cantidad=item.quantity,
            clave_unidad=item.unit_code,
            descripcion=item.description,
            valor_unitario=item.unit_price,
            objeto_imp="02",
            descuento=item.discount
        )

        # Si el concepto no tiene impuestos, continuar
        if not item.taxes:
            continue

        # Crear el nodo de impuestos
        impuestos = add_cfdi_impuestos(concepto)

        # Separar traslados y retenciones
        traslados_item = [
            tax for tax in item.taxes
            if tax.tax_type == "traslado"
        ]

        retenciones_item = [
            tax for tax in item.taxes
            if tax.tax_type == "retencion"
        ]

        # Agregar traslados
        if traslados_item:

            traslados = add_cfdi_traslados(impuestos)

            for tax in traslados_item:

                add_cfdi_traslado(
                    traslados=traslados,
                    base=tax.base,
                    impuesto=tax.tax_code,
                    tasa=tax.rate
                )

        # Agregar retenciones
        if retenciones_item:

            retenciones = add_cfdi_retenciones(impuestos)

            for tax in retenciones_item:

                add_cfdi_retencion(
                    retenciones=retenciones,
                    base=tax.base,
                    impuesto=tax.tax_code,
                    tasa=tax.rate
                )

    # 6. Agregar resumen global de impuestos
    add_aggregated_taxes(
        root=root,
        items=invoice.items
    )

    return root


