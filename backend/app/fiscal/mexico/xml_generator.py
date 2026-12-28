from decimal import Decimal

from lxml import etree

from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.invoice_tax import InvoiceTax
from app.models.invoice_receiver import InvoiceReceiver
from app.models.company import Company
from app.models.company_tax_profile import CompanyTaxProfile

from app.fiscal.mexico.tax_aggregator import (
    aggregate_taxes,
    calculate_tax_totals
)


CFDI_NAMESPACE = "http://www.sat.gob.mx/cfd/4"

XSI_NAMESPACE = "http://www.w3.org/2001/XMLSchema-instance"

def create_cfdi_root(
    fecha: str,
    subtotal: Decimal,
    total: Decimal,
    moneda: str,
    lugar_expedicion: str,
    metodo_pago: str | None = None,
    forma_pago: str | None = None
    ) -> etree._Element:

    root = etree.Element(
    f"{{{CFDI_NAMESPACE}}}Comprobante",
    nsmap={
        "cfdi": CFDI_NAMESPACE,
        "xsi": XSI_NAMESPACE
    }
    )

    # Ubicación pública del esquema CFDI 4.0
    root.set(
        f"{{{XSI_NAMESPACE}}}schemaLocation",
        (
            "http://www.sat.gob.mx/cfd/4 "
            "http://www.sat.gob.mx/sitio_internet/cfd/4/cfdv40.xsd"
        )
    )

    root.set("Version", "4.0")

    root.set("Version", "4.0")
    root.set("Fecha", fecha)
    root.set("SubTotal", format(subtotal, ".2f"))
    root.set("Moneda", moneda)
    root.set("Total", format(total, ".2f"))
    root.set("TipoDeComprobante", "I")
    root.set("Exportacion", "01")
    root.set("LugarExpedicion", lugar_expedicion)    

    if metodo_pago is not None:
        root.set("MetodoPago", metodo_pago)

    if forma_pago is not None:
        root.set("FormaPago", forma_pago)

    return root

def add_cfdi_emisor(
    root: etree._Element,
    rfc: str,
    nombre: str,
    regimen_fiscal: str
) -> etree._Element:

    emisor = etree.SubElement(
        root,
        f"{{{CFDI_NAMESPACE}}}Emisor"
    )

    emisor.set("Rfc", rfc.strip().upper())
    emisor.set("Nombre", nombre.strip())
    emisor.set("RegimenFiscal", regimen_fiscal.strip())

    return emisor

def add_cfdi_receptor(
    root: etree._Element,
    rfc: str,
    nombre: str,
    domicilio_fiscal: str,
    regimen_fiscal: str,
    uso_cfdi: str
) -> etree._Element:

    receptor = etree.SubElement(
        root,
        f"{{{CFDI_NAMESPACE}}}Receptor"
    )

    receptor.set("Rfc", rfc.strip().upper())
    receptor.set("Nombre", nombre.strip())
    receptor.set(
        "DomicilioFiscalReceptor",
        domicilio_fiscal.strip()
    )
    receptor.set(
        "RegimenFiscalReceptor",
        regimen_fiscal.strip()
    )
    receptor.set("UsoCFDI", uso_cfdi.strip())

    return receptor

def add_cfdi_conceptos(
    root: etree._Element
) -> etree._Element:

    conceptos = etree.SubElement(
        root,
        f"{{{CFDI_NAMESPACE}}}Conceptos"
    )

    return conceptos

def add_cfdi_concepto(
    conceptos: etree._Element,
    clave_prod_serv: str,
    cantidad: Decimal,
    clave_unidad: str,
    descripcion: str,
    valor_unitario: Decimal,
    objeto_imp: str,
    descuento: Decimal = Decimal("0")
) -> etree._Element:

    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero")

    if valor_unitario < 0:
        raise ValueError("El valor unitario no puede ser negativo")

    importe = cantidad * valor_unitario

    if descuento < 0 or descuento > importe:
        raise ValueError("El descuento no es válido")

    concepto = etree.SubElement(
        conceptos,
        f"{{{CFDI_NAMESPACE}}}Concepto"
    )

    concepto.set("ClaveProdServ", clave_prod_serv)
    concepto.set("Cantidad", format(cantidad, ".6f"))
    concepto.set("ClaveUnidad", clave_unidad)
    concepto.set("Descripcion", descripcion.strip())
    concepto.set("ValorUnitario", format(valor_unitario, ".6f"))
    concepto.set("Importe", format(importe, ".6f"))
    concepto.set("ObjetoImp", objeto_imp)

    if descuento > 0:
        concepto.set("Descuento", format(descuento, ".6f"))

    return concepto

def add_cfdi_impuestos(
    concepto: etree._Element
) -> etree._Element:

    impuestos = etree.SubElement(
        concepto,
        f"{{{CFDI_NAMESPACE}}}Impuestos"
    )

    return impuestos


def add_cfdi_traslados(
    impuestos: etree._Element
) -> etree._Element:

    traslados = etree.SubElement(
        impuestos,
        f"{{{CFDI_NAMESPACE}}}Traslados"
    )

    return traslados


def add_cfdi_traslado(
    traslados: etree._Element,
    base: Decimal,
    impuesto: str,
    tasa: Decimal
) -> etree._Element:

    if base <= 0:
        raise ValueError("La base debe ser mayor que cero")

    if tasa < 0:
        raise ValueError("La tasa no puede ser negativa")

    importe = base * tasa

    traslado = etree.SubElement(
        traslados,
        f"{{{CFDI_NAMESPACE}}}Traslado"
    )

    traslado.set("Base", format(base, ".6f"))
    traslado.set("Impuesto", impuesto)
    traslado.set("TipoFactor", "Tasa")
    traslado.set("TasaOCuota", format(tasa, ".6f"))
    traslado.set("Importe", format(importe, ".6f"))

    return traslado


def add_cfdi_retenciones(
    impuestos: etree._Element
) -> etree._Element:

    retenciones = etree.SubElement(
        impuestos,
        f"{{{CFDI_NAMESPACE}}}Retenciones"
    )

    return retenciones


def add_cfdi_retencion(
    retenciones: etree._Element,
    base: Decimal,
    impuesto: str,
    tasa: Decimal
) -> etree._Element:

    if base <= 0:
        raise ValueError("La base debe ser mayor que cero")

    if tasa < 0:
        raise ValueError("La tasa no puede ser negativa")

    importe = base * tasa

    retencion = etree.SubElement(
        retenciones,
        f"{{{CFDI_NAMESPACE}}}Retencion"
    )

    retencion.set("Base", format(base, ".6f"))
    retencion.set("Impuesto", impuesto)
    retencion.set("TipoFactor", "Tasa")
    retencion.set("TasaOCuota", format(tasa, ".6f"))
    retencion.set("Importe", format(importe, ".6f"))

    return retencion

def add_cfdi_impuestos_globales(
    root: etree._Element,
    total_trasladados: Decimal,
    total_retenidos: Decimal
) -> etree._Element:

    if total_trasladados < 0 or total_retenidos < 0:
        raise ValueError(
            "Los totales de impuestos no pueden ser negativos"
        )

    impuestos = etree.SubElement(
        root,
        f"{{{CFDI_NAMESPACE}}}Impuestos"
    )

    if total_retenidos > 0:
        impuestos.set(
            "TotalImpuestosRetenidos",
            format(total_retenidos, ".2f")
        )

    if total_trasladados > 0:
        impuestos.set(
            "TotalImpuestosTrasladados",
            format(total_trasladados, ".2f")
        )

    return impuestos

def add_cfdi_retenciones_globales(
    impuestos_globales: etree._Element
) -> etree._Element:

    retenciones = etree.SubElement(
        impuestos_globales,
        f"{{{CFDI_NAMESPACE}}}Retenciones"
    )

    return retenciones


def add_cfdi_retencion_global(
    retenciones: etree._Element,
    impuesto: str,
    importe: Decimal
) -> etree._Element:

    if importe < 0:
        raise ValueError(
            "El importe de la retención no puede ser negativo"
        )

    retencion = etree.SubElement(
        retenciones,
        f"{{{CFDI_NAMESPACE}}}Retencion"
    )

    retencion.set("Impuesto", impuesto)
    retencion.set("Importe", format(importe, ".2f"))

    return retencion


def add_cfdi_traslados_globales(
    impuestos_globales: etree._Element
) -> etree._Element:

    return etree.SubElement(
        impuestos_globales,
        f"{{{CFDI_NAMESPACE}}}Traslados"
    )


def add_cfdi_traslado_global(
    traslados: etree._Element,
    base: Decimal,
    impuesto: str,
    tasa: Decimal,
    importe: Decimal
) -> etree._Element:

    if base <= 0:
        raise ValueError("La base debe ser mayor que cero")

    if tasa < 0 or importe < 0:
        raise ValueError(
            "La tasa y el importe no pueden ser negativos"
        )

    traslado = etree.SubElement(
        traslados,
        f"{{{CFDI_NAMESPACE}}}Traslado"
    )

    traslado.set("Base", format(base, ".2f"))
    traslado.set("Impuesto", impuesto)
    traslado.set("TipoFactor", "Tasa")
    traslado.set("TasaOCuota", format(tasa, ".6f"))
    traslado.set("Importe", format(importe, ".2f"))

    return traslado


def add_aggregated_taxes(
    root: etree._Element,
    items: list[InvoiceItem]
) -> etree._Element:

    aggregated = aggregate_taxes(items)
    totals = calculate_tax_totals(aggregated)

    impuestos = add_cfdi_impuestos_globales(
        root=root,
        total_trasladados=totals["total_traslados"],
        total_retenidos=totals["total_retenciones"]
    )

    # Retenciones globales
    if aggregated["retenciones"]:

        retenciones = add_cfdi_retenciones_globales(
            impuestos
        )

        for tax_code, amount in aggregated["retenciones"].items():

            add_cfdi_retencion_global(
                retenciones=retenciones,
                impuesto=tax_code,
                importe=amount
            )

    # Traslados globales
    if aggregated["traslados"]:

        traslados = add_cfdi_traslados_globales(
            impuestos
        )

        for key, values in aggregated["traslados"].items():

            tax_code, factor_type, rate = key

            add_cfdi_traslado_global(
                traslados=traslados,
                base=values["base"],
                impuesto=tax_code,
                tasa=rate,
                importe=values["amount"]
            )

    return impuestos


