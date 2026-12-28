from fastapi import HTTPException, status

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.user_company import UserCompany
from app.models.company_tax_profile import CompanyTaxProfile

from app.schemas.company_tax_profile import (
    CompanyTaxProfileCreate
)


def create_tax_profile(
    db: Session,
    profile_data: CompanyTaxProfileCreate,
    user_id: int
) -> CompanyTaxProfile:

    # 1. Verificar que la empresa existe
    company = db.get(
        Company,
        profile_data.company_id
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
        UserCompany.role == "admin",
        UserCompany.is_active.is_(True)
    )

    membership = db.scalar(statement)

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para administrar esta empresa"
        )

    # 3. Comprobar que no exista otro perfil
    statement = select(CompanyTaxProfile).where(
        CompanyTaxProfile.company_id == company.id
    )

    existing_profile = db.scalar(statement)

    if existing_profile:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La empresa ya tiene un perfil fiscal"
        )

    # 4. Crear el perfil fiscal
    new_profile = CompanyTaxProfile(
        company_id=company.id,
        tax_identifier=profile_data.tax_identifier.strip().upper(),
        tax_regime=profile_data.tax_regime.strip(),
        tax_address=profile_data.tax_address.strip(),
        postal_code=profile_data.postal_code.strip(),
        country_specific_data=profile_data.country_specific_data,
        is_active=True
    )

    try:
        db.add(new_profile)
        db.commit()
        db.refresh(new_profile)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se pudo registrar el perfil fiscal"
        )

    return new_profile