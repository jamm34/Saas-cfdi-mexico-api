from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.schemas.invoice import InvoiceCreate
from app.services.invoice_service import create_invoice

from app.services.invoice_service import get_invoice
from app.schemas.invoice import InvoiceResponse
from fastapi import HTTPException

from app.core.fiscal_config import get_cfdi_config
from app.services.cfdi_service import process_cfdi_timbre

from sqlalchemy import select
from app.models.user_company import UserCompany

from fastapi import Response

from app.services.cfdi_service import generate_signed_cfdi_xml
from app.models.company_tax_profile import CompanyTaxProfile
from lxml import etree
import os
import httpx

from app.fiscal.mexico.pac.sw_consulta import consultar_cfdi_sw


router = APIRouter(
    prefix="/api/v1/invoices",
    tags=["Facturas"]
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED
)
def register_invoice(
    invoice_data: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    invoice = create_invoice(
        db=db,
        invoice_data=invoice_data,
        user_id=current_user.id
    )

    return {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "status": invoice.status,
        "subtotal": str(invoice.subtotal),
        "total": str(invoice.total),
        "message": "Factura registrada como borrador"
    }

@router.get(
    "/{invoice_id}",
    response_model=InvoiceResponse
)
def read_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    return get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id
    )


@router.post("/{invoice_id}/stamp")
def stamp_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Verificar permisos para emitir facturas
    invoice = get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id
    )

    statement = select(UserCompany).where(
        UserCompany.user_id == current_user.id,
        UserCompany.company_id == invoice.company_id,
        UserCompany.role.in_(["admin", "issuer"]),
        UserCompany.is_active.is_(True)
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para timbrar facturas de esta empresa"
        )

        # Evitar timbrar nuevamente una factura certificada
    if invoice.external_uuid or invoice.status.lower() == "timbrado":
        raise HTTPException(
            status_code=409,
            detail="La factura ya tiene un timbrado registrado"
        )

    # No reenviar facturas con resultado pendiente de verificar
    if invoice.status.lower() == "pendiente_verificacion":
        raise HTTPException(
            status_code=409,
            detail="Debe verificarse el resultado del intento anterior"
        )

    # Cargar configuración fiscal
    try:
        config = get_cfdi_config()
    except (ValueError, FileNotFoundError):
        raise HTTPException(
            status_code=503,
            detail="Configuración fiscal no disponible"
        )

    # Procesar el CFDI
    return process_cfdi_timbre(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id,
        certificate_path=config["certificate_path"],
        key_path=config["key_path"],
        password=config["password"]
    )


@router.post("/{invoice_id}/sign")
def sign_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # 1. Recuperar factura
    invoice = get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id
    )

    # 2. Verificar permisos de emisión
    statement = select(UserCompany).where(
        UserCompany.user_id == current_user.id,
        UserCompany.company_id == invoice.company_id,
        UserCompany.role.in_(["admin", "issuer"]),
        UserCompany.is_active.is_(True)
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para firmar esta factura"
        )

    # 3. Comprobar estado
    if invoice.external_uuid or invoice.status.lower() == "timbrado":
        raise HTTPException(
            status_code=409,
            detail="La factura ya tiene un timbrado registrado"
        )

    if invoice.status.lower() == "pendiente_verificacion":
        raise HTTPException(
            status_code=409,
            detail="La factura tiene un resultado pendiente de verificar"
        )

    # 4. Recuperar configuración
    try:
        config = get_cfdi_config()
    except (ValueError, FileNotFoundError):
        raise HTTPException(
            status_code=503,
            detail="Configuración fiscal no disponible"
        )

    # 5. Verificar que el certificado de pruebas
    # corresponde al emisor configurado
    tax_profile = db.scalar(
        select(CompanyTaxProfile).where(
            CompanyTaxProfile.company_id == invoice.company_id,
            CompanyTaxProfile.is_active.is_(True)
        )
    )

    if tax_profile is None:
        raise HTTPException(
            status_code=422,
            detail="La empresa no tiene perfil fiscal activo"
        )

    # Restricción temporal del prototipo:
    # el CSD configurado pertenece a esta empresa de pruebas.
    if tax_profile.tax_identifier != "EWE1709045U0":
        raise HTTPException(
            status_code=403,
            detail="No hay un certificado de pruebas configurado para esta empresa"
        )

    # 6. Generar y firmar XML
    try:
        signed_xml = generate_signed_cfdi_xml(
            db=db,
            invoice_id=invoice_id,
            user_id=current_user.id,
            certificate_path=config["certificate_path"],
            key_path=config["key_path"],
            password=config["password"]
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="No se pudo generar un CFDI válido"
        ) from exc

    # 7. Devolver el XML firmado
    return Response(
        content=signed_xml,
        media_type="application/xml",
        headers={
            "Content-Disposition": (
                f'attachment; filename="cfdi_{invoice_id}_firmado.xml"'
            )
        }
    )

@router.get("/{invoice_id}/status")
def get_invoice_status(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Recuperar factura respetando los permisos
    invoice = get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id
    )

    # Determinar si existe un timbrado registrado
    is_stamped = bool(invoice.external_uuid)

    return {
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "status": invoice.status,
        "is_stamped": is_stamped,
        "uuid": invoice.external_uuid,
        "stamped_at": (
            invoice.stamped_at.isoformat()
            if invoice.stamped_at
            else None
        ),
        "pac_message": invoice.pac_message,
        "message": (
            "La factura tiene un timbrado registrado"
            if is_stamped
            else "La factura todavía no tiene un timbrado registrado"
        )
    }

@router.get("/{invoice_id}/verify")
def verify_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Recuperar factura respetando los permisos
    invoice = get_invoice(
        db=db,
        invoice_id=invoice_id,
        user_id=current_user.id
    )

    # Comprobar que existe un UUID
    if not invoice.external_uuid:
        raise HTTPException(
            status_code=409,
            detail="La factura no tiene un UUID timbrado"
        )

    # Obtener token del entorno
    token = os.getenv("SW_TOKEN")

    if not token:
        raise HTTPException(
            status_code=503,
            detail="SW Sapien no está configurado"
        )

    # Consultar proveedor externo
    try:
        result = consultar_cfdi_sw(
            uuid=invoice.external_uuid,
            token=token
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Tiempo de espera agotado al consultar SW Sapien"
        )

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "SW Sapien devolvió HTTP "
                f"{exc.response.status_code}"
            )
        )

    except (httpx.RequestError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="No se pudo verificar el CFDI con SW Sapien"
        )

    return {
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "local_status": invoice.status,
        "uuid": invoice.external_uuid,
        "provider": "SW Sapien",
        "external_verification": result
    }