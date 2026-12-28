from datetime import datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID

from fastapi import HTTPException, status

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import SQLAlchemyError

from lxml import etree

from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.invoice_tax import InvoiceTax
from app.models.invoice_receiver import InvoiceReceiver

from app.models.company import Company
from app.models.company_tax_profile import CompanyTaxProfile
from app.models.user_company import UserCompany

from app.schemas.invoice import InvoiceCreate

from app.fiscal.calculations import validate_tax_amount


# ==========================================================
# 1. CREAR FACTURA
# ==========================================================

def create_invoice(
    db: Session,
    invoice_data: InvoiceCreate,
    user_id: int
) -> Invoice:

    # 1. Verificar que la empresa existe
    company = db.get(
        Company,
        invoice_data.company_id
    )

    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Empresa no encontrada"
        )

    # 2. Verificar permisos del usuario
    statement = select(UserCompany).where(
        UserCompany.user_id == user_id,
        UserCompany.company_id == company.id,
        UserCompany.role.in_(["admin", "issuer"]),
        UserCompany.is_active.is_(True)
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para facturar con esta empresa"
        )

    # 3. Calcular los importes
    subtotal = Decimal("0")
    total_taxes = Decimal("0")
    total_retentions = Decimal("0")
    total_discounts = Decimal("0")

    for item in invoice_data.items:

        amount = item.quantity * item.unit_price

        # Validar descuento
        if item.discount > amount:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El descuento no puede superar el importe del concepto"
            )

        subtotal += amount
        total_discounts += item.discount

        expected_base = amount - item.discount

        for tax in item.taxes:

            # Validar base imponible
            if tax.base != expected_base:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        "La base del impuesto no coincide "
                        "con el importe del concepto"
                    )
                )

            # Validar importe del impuesto
            if tax.factor_type == "Tasa":

                if not validate_tax_amount(
                    tax.base,
                    tax.rate,
                    tax.amount
                ):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=(
                            "El importe del impuesto no coincide "
                            "con la base y la tasa"
                        )
                    )

            # Acumular impuestos
            if tax.amount is not None:

                if tax.tax_type == "traslado":
                    total_taxes += tax.amount

                elif tax.tax_type == "retencion":
                    total_retentions += tax.amount

    total = (
        subtotal
        - total_discounts
        + total_taxes
        - total_retentions
    )

    # 4. Guardar todos los componentes
    try:

        new_invoice = Invoice(
            company_id=company.id,
            invoice_number=invoice_data.invoice_number,
            currency=invoice_data.currency,
            invoice_type=invoice_data.invoice_type,
            payment_method=invoice_data.payment_method,
            payment_form=invoice_data.payment_form,
            subtotal=subtotal,
            total=total,
            status="draft",
            is_active=True
        )

        db.add(new_invoice)
        db.flush()

        # 5. Guardar receptor
        receiver = InvoiceReceiver(
            invoice_id=new_invoice.id,
            tax_identifier=invoice_data.receiver_rfc,
            name=invoice_data.receiver_name,
            tax_regime=invoice_data.receiver_tax_regime,
            postal_code=invoice_data.receiver_postal_code,
            country_specific_data={
                "cfdi_use": invoice_data.cfdi_use
            }
        )

        db.add(receiver)

        # 6. Guardar conceptos
        for item in invoice_data.items:

            amount = item.quantity * item.unit_price

            new_item = InvoiceItem(
                invoice_id=new_invoice.id,
                product_code=item.product_code,
                unit_code=item.unit_code,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount=item.discount,
                amount=amount
            )

            db.add(new_item)
            db.flush()

            # 7. Guardar impuestos
            for tax in item.taxes:

                new_tax = InvoiceTax(
                    invoice_item_id=new_item.id,
                    tax_code=tax.tax_code,
                    tax_type=tax.tax_type,
                    factor_type=tax.factor_type,
                    rate=tax.rate,
                    base=tax.base,
                    amount=tax.amount
                )

                db.add(new_tax)

        # 8. Confirmar la transacción
        db.commit()
        db.refresh(new_invoice)

    except SQLAlchemyError:
        db.rollback()
        raise

    return new_invoice


# ==========================================================
# 2. CONSULTAR FACTURA
# ==========================================================

def get_invoice(
    db: Session,
    invoice_id: int,
    user_id: int
) -> Invoice:

    statement = (
        select(Invoice)
        .join(
            UserCompany,
            UserCompany.company_id == Invoice.company_id
        )
        .options(
            selectinload(Invoice.receiver),
            selectinload(Invoice.items)
            .selectinload(InvoiceItem.taxes)
        )
        .where(
            Invoice.id == invoice_id,
            UserCompany.user_id == user_id,
            UserCompany.is_active.is_(True),
            Invoice.is_active.is_(True)
        )
    )

    invoice = db.scalar(statement)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Factura no encontrada"
        )

    return invoice


# ==========================================================
# 3. GUARDAR FACTURA TIMBRADA
# ==========================================================

def save_stamped_invoice(
    db: Session,
    invoice_id: int,
    user_id: int,
    xml_timbrado: str,
    uuid: str
) -> Invoice:

    # ------------------------------------------------------
    # 1. Recuperar factura
    # ------------------------------------------------------

    invoice = get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=user_id
    )

    # ------------------------------------------------------
    # 2. Verificar permisos de emisión
    # ------------------------------------------------------

    statement = select(UserCompany).where(
        UserCompany.user_id == user_id,
        UserCompany.company_id == invoice.company_id,
        UserCompany.role.in_(["admin", "issuer"]),
        UserCompany.is_active.is_(True)
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para guardar el timbrado"
        )

    # ------------------------------------------------------
    # 3. Evitar sobrescribir timbrados existentes
    # ------------------------------------------------------

    if invoice.external_uuid or invoice.status.lower() == "timbrado":
        raise HTTPException(
            status_code=409,
            detail="La factura ya tiene un timbrado registrado"
        )

    if invoice.status.lower() == "pendiente_verificacion":
        raise HTTPException(
            status_code=409,
            detail=(
                "Debe verificarse el resultado "
                "del intento anterior"
            )
        )

    # ------------------------------------------------------
    # 4. Validar el XML recibido
    # ------------------------------------------------------

    if not isinstance(xml_timbrado, str) or not xml_timbrado.strip():
        raise HTTPException(
            status_code=422,
            detail="El XML timbrado está vacío o es inválido"
        )

    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        huge_tree=False
    )

    try:
        root = etree.fromstring(
            xml_timbrado.encode("utf-8"),
            parser=parser
        )

    except (etree.XMLSyntaxError, ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail="El XML timbrado no es válido"
        )

    namespaces = {
        "cfdi": "http://www.sat.gob.mx/cfd/4",
        "tfd": "http://www.sat.gob.mx/TimbreFiscalDigital"
    }

    if root.tag != "{http://www.sat.gob.mx/cfd/4}Comprobante":
        raise HTTPException(
            status_code=422,
            detail="El XML no contiene un Comprobante CFDI 4.0 válido"
        )

    if root.get("Version") != "4.0":
        raise HTTPException(
            status_code=422,
            detail="La versión del CFDI no es 4.0"
        )

    # ------------------------------------------------------
    # 5. Localizar Timbre Fiscal Digital
    # ------------------------------------------------------

    timbre = root.find(
        "cfdi:Complemento/tfd:TimbreFiscalDigital",
        namespaces=namespaces
    )

    if timbre is None:
        raise HTTPException(
            status_code=422,
            detail="El XML no contiene TimbreFiscalDigital"
        )

    # ------------------------------------------------------
    # 6. Verificar UUID
    # ------------------------------------------------------

    uuid_xml = timbre.get("UUID")

    try:
        uuid_normalizado = str(UUID(uuid))
        uuid_xml_normalizado = str(UUID(uuid_xml))

    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=422,
            detail="El UUID del timbrado tiene un formato inválido"
        )

    if uuid_normalizado != uuid_xml_normalizado:
        raise HTTPException(
            status_code=422,
            detail="El UUID no coincide con el XML timbrado"
        )

    # ------------------------------------------------------
    # 7. Obtener FechaTimbrado
    # ------------------------------------------------------

    fecha_timbrado = timbre.get("FechaTimbrado")

    if not fecha_timbrado:
        raise HTTPException(
            status_code=422,
            detail="El timbre no contiene FechaTimbrado"
        )

    try:
        stamped_at = datetime.fromisoformat(fecha_timbrado)

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail="FechaTimbrado tiene un formato inválido"
        )

    # ------------------------------------------------------
    # 8. Validar emisor y receptor
    # ------------------------------------------------------

    emisor = root.find(
        "cfdi:Emisor",
        namespaces=namespaces
    )

    receptor = root.find(
        "cfdi:Receptor",
        namespaces=namespaces
    )

    if emisor is None or receptor is None:
        raise HTTPException(
            status_code=422,
            detail="El XML no contiene emisor o receptor"
        )

    # ------------------------------------------------------
    # 9. Obtener perfil fiscal del emisor
    # ------------------------------------------------------

    statement = select(CompanyTaxProfile).where(
        CompanyTaxProfile.company_id == invoice.company_id,
        CompanyTaxProfile.is_active.is_(True)
    )

    tax_profile = db.scalar(statement)

    if tax_profile is None:
        raise HTTPException(
            status_code=422,
            detail="La empresa no tiene un perfil fiscal activo"
        )

    # ------------------------------------------------------
    # 10. Validar RFC del emisor
    # ------------------------------------------------------

    if emisor.get("Rfc") != tax_profile.tax_identifier:
        raise HTTPException(
            status_code=422,
            detail="El RFC del emisor no coincide con la empresa"
        )

    # Validar régimen fiscal del emisor
    if emisor.get("RegimenFiscal") != tax_profile.tax_regime:
        raise HTTPException(
            status_code=422,
            detail="El régimen fiscal del emisor no coincide"
        )

    # ------------------------------------------------------
    # 11. Validar receptor
    # ------------------------------------------------------

    if invoice.receiver is None:
        raise HTTPException(
            status_code=422,
            detail="La factura no tiene receptor registrado"
        )

    if receptor.get("Rfc") != invoice.receiver.tax_identifier:
        raise HTTPException(
            status_code=422,
            detail="El RFC del receptor no coincide con la factura"
        )

    if receptor.get("RegimenFiscalReceptor") != invoice.receiver.tax_regime:
        raise HTTPException(
            status_code=422,
            detail="El régimen fiscal del receptor no coincide"
        )

    if receptor.get("DomicilioFiscalReceptor") != invoice.receiver.postal_code:
        raise HTTPException(
            status_code=422,
            detail="El domicilio fiscal del receptor no coincide"
        )

    # ------------------------------------------------------
    # 12. Validar importes
    # ------------------------------------------------------

    try:
        xml_subtotal = Decimal(root.get("SubTotal"))
        xml_total = Decimal(root.get("Total"))

    except (TypeError, ValueError, InvalidOperation):
        raise HTTPException(
            status_code=422,
            detail="Los importes del XML son inválidos"
        )

    if not xml_subtotal.is_finite() or not xml_total.is_finite():
        raise HTTPException(
            status_code=422,
            detail="Los importes del XML deben ser finitos"
        )

    if (
        xml_subtotal != invoice.subtotal
        or xml_total != invoice.total
    ):
        raise HTTPException(
            status_code=422,
            detail="Los importes del XML no coinciden con la factura"
        )

    # ------------------------------------------------------
    # 13. Validar moneda
    # ------------------------------------------------------

    if root.get("Moneda") != invoice.currency:
        raise HTTPException(
            status_code=422,
            detail="La moneda del XML no coincide con la factura"
        )

    # ------------------------------------------------------
    # 14. Validar tipo de comprobante
    # ------------------------------------------------------

    if root.get("TipoDeComprobante") != invoice.invoice_type:
        raise HTTPException(
            status_code=422,
            detail="El tipo de comprobante no coincide con la factura"
        )

    # ------------------------------------------------------
    # 15. Guardar resultado
    # ------------------------------------------------------

    invoice.external_uuid = uuid_xml
    invoice.xml_content = xml_timbrado
    invoice.stamped_at = stamped_at
    invoice.status = "timbrado"
    invoice.pac_message = "Timbrado confirmado por el PAC"

    try:
        db.commit()
        db.refresh(invoice)

    except SQLAlchemyError:
        db.rollback()
        raise

    return invoice