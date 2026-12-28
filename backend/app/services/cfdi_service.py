from app.models.invoice import Invoice
from fastapi import HTTPException, status

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.models.invoice_item import InvoiceItem
from app.models.company import Company
from app.models.company_tax_profile import CompanyTaxProfile
from app.models.user_company import UserCompany

from lxml import etree

from app.fiscal.mexico.cfdi_builder import build_cfdi
from app.models.country import Country

from app.fiscal.mexico.validators import validate_rfc
from pathlib import Path

from app.fiscal.mexico.cfdi_signer import sign_cfdi_xml
from app.fiscal.mexico.xml_validator import validate_cfdi_xml   
from app.fiscal.mexico.pac.provider import timbrar_cfdi
from app.fiscal.mexico.pac.exceptions import PACRejectedError
import httpx
from datetime import datetime, timezone


def get_invoice_for_cfdi(
    db: Session,
    invoice_id: int,
    user_id: int
) -> tuple[Invoice, Company, CompanyTaxProfile]:

    # 1. Buscar la factura y verificar permisos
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
            Invoice.is_active.is_(True),
            UserCompany.user_id == user_id,
            UserCompany.role.in_(["admin", "issuer"]),
            UserCompany.is_active.is_(True)
        )
    )

    invoice = db.scalar(statement)

    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Factura no encontrada o sin permisos"
        )
    # 2. Obtener la empresa emisora
    company = db.get(
        Company,
        invoice.company_id
    )

    if company is None or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La empresa emisora no está disponible"
        )
    # Verificar que la empresa pertenece a México
    country = db.get(
        Country,
        company.country_id
    )

    if country is None or country.iso_code != "MX":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El generador CFDI 4.0 solo admite empresas de México"
        )
    # 3. Obtener el perfil fiscal
    statement = select(CompanyTaxProfile).where(
        CompanyTaxProfile.company_id == company.id,
        CompanyTaxProfile.is_active.is_(True)
    )

    tax_profile = db.scalar(statement)

    if tax_profile is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La empresa no tiene un perfil fiscal activo"
        )
    
    return invoice, company, tax_profile


def generate_cfdi_xml(
    db: Session,
    invoice_id: int,
    user_id: int
) -> bytes:

    invoice, company, tax_profile = get_invoice_for_cfdi(
        db=db,
        invoice_id=invoice_id,
        user_id=user_id
    )

    # Construir el XML
    root = build_cfdi(
        invoice=invoice,
        company=company,
        tax_profile=tax_profile
    )

    # Convertir el XML a bytes
    xml_content = etree.tostring(
        root,
        encoding="UTF-8",
        xml_declaration=True,
        pretty_print=True
    )

    return xml_content


def generate_signed_cfdi_xml(
    db: Session,
    invoice_id: int,
    user_id: int,
    certificate_path: Path,
    key_path: Path,
    password: bytes
) -> bytes:

    # 1. Recuperar la factura y generar el XML
    xml_content = generate_cfdi_xml(
        db=db,
        invoice_id=invoice_id,
        user_id=user_id
    )

    # 2. Convertir el XML a un elemento de lxml
    root = etree.fromstring(xml_content)

    # 3. Localizar el XSLT
    xslt_path = (
        Path(__file__).resolve().parent.parent
        / "fiscal"
        / "mexico"
        / "esquemas"
        / "cadenaoriginal_4_0.xslt"
    )

    # 4. Firmar el XML
    signed_root = sign_cfdi_xml(
        root=root,
        certificate_path=certificate_path,
        key_path=key_path,
        password=password,
        xslt_path=xslt_path
    )

   # 5. Convertir el XML firmado a bytes
    signed_xml = etree.tostring(
        signed_root,
        encoding="UTF-8",
        xml_declaration=True,
        pretty_print=False
    )

    # 6. Validar contra el XSD
    is_valid, errors = validate_cfdi_xml(signed_xml)

    if not is_valid:
        raise ValueError(
            f"El XML firmado no cumple el XSD: {errors}"
        )

    return signed_xml


def process_cfdi_timbre(
    db: Session,
    invoice_id: int,
    user_id: int,
    certificate_path: Path,
    key_path: Path,
    password: bytes
) -> dict:

    # 1. Verificar factura y permisos
    invoice, company, tax_profile = get_invoice_for_cfdi(
        db=db,
        invoice_id=invoice_id,
        user_id=user_id
    )

    # 2. Evitar un nuevo envío si ya está timbrada
    if invoice.external_uuid or invoice.status == "timbrado":
        return {
            "invoice_id": invoice_id,
            "status": "YA_TIMBRADO",
            "uuid": invoice.external_uuid,
            "message": "La factura ya fue timbrada."
        }
    if invoice.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"No se puede timbrar una factura en estado {invoice.status}"
        )

    # 1. Generar y firmar antes de reservar la factura
    signed_xml = generate_signed_cfdi_xml(
        db=db,
        invoice_id=invoice_id,
        user_id=user_id,
        certificate_path=certificate_path,
        key_path=key_path,
        password=password
    )

    # 2. Reservar la factura para evitar envíos simultáneos
    reservation = db.execute(
        update(Invoice)
        .where(
            Invoice.id == invoice_id,
            Invoice.status == "draft",
            Invoice.external_uuid.is_(None)
        )
        .values(status="procesando_timbrado")
    )

    if reservation.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="La factura ya está en proceso o no puede timbrarse"
        )

    db.commit()
    db.refresh(invoice)

    # 4. Enviar al proveedor seleccionado
    try:
        result = timbrar_cfdi(
            xml_firmado=signed_xml
        )

    except PACRejectedError as exc:
        invoice.status = "rechazado"

        invoice.pac_message = (
            f"{exc.code}: {exc.message}"
            if exc.code
            else exc.message
        )

        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "RECHAZADO",
            "uuid": None,
            "message": exc.message,
            "code": exc.code
        }

    except httpx.TimeoutException:
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = "Tiempo de espera agotado"
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None,
            "message": "Verificar con el PAC antes de reenviar."
        }

    except httpx.HTTPStatusError as exc:
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = (
            f"Respuesta HTTP {exc.response.status_code}"
        )
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None,
            "message": "El PAC no confirmó el timbrado."
        }

    except (httpx.RequestError, ValueError, KeyError, TypeError):
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = "Resultado del PAC no confirmado"
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None,
            "message": "Debe verificarse el resultado con el PAC."
        }

    # 5. Validar respuesta
    if not isinstance(result, dict) or result.get("status") != 200:
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = "Respuesta no confirmada"
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None
        }

    data = result.get("data")

    if not isinstance(data, dict):
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = "Respuesta sin datos válidos"
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None
        }

    uuid = result.get("uuid")
    xml_timbrado = data.get("xmlTimbrado")

    if (
        not isinstance(uuid, str)
        or not uuid.strip()
        or not isinstance(xml_timbrado, str)
        or not xml_timbrado.strip()
    ):
        invoice.status = "pendiente_verificacion"
        invoice.pac_message = "Timbrado no confirmado"
        db.commit()

        return {
            "invoice_id": invoice_id,
            "status": "PENDIENTE_VERIFICACION",
            "uuid": None
        }

    # 6. Guardar resultado
    invoice.external_uuid = uuid
    invoice.status = "timbrado"
    invoice.xml_content = xml_timbrado
    invoice.stamped_at = datetime.now(timezone.utc)
    invoice.pac_message = "Timbrado confirmado por el PAC"

    db.commit()

    return {
        "invoice_id": invoice_id,
        "status": "TIMBRADO",
        "uuid": uuid,
        "xml_timbrado": xml_timbrado
    }