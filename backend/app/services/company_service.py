from fastapi import HTTPException, status

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.country import Country
from app.models.user_company import UserCompany

from app.schemas.company import CompanyCreate


def create_company(
    db: Session,
    company_data: CompanyCreate,
    user_id: int
) -> Company:

    # Verificar que el país existe
    country = db.get(
        Country,
        company_data.country_id
    )

    if country is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El país seleccionado no existe"
        )

    # Crear la empresa
    new_company = Company(
        name=company_data.name.strip(),
        country_id=country.id,
        is_active=True
    )

    try:
        db.add(new_company)

        # Obtener el ID antes de confirmar la transacción
        db.flush()

        # Asociar el usuario con la empresa
        membership = UserCompany(
            user_id=user_id,
            company_id=new_company.id,
            role="admin",
            is_active=True
        )

        db.add(membership)

        # Confirmar ambas operaciones
        db.commit()

        db.refresh(new_company)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se pudo registrar la empresa por un conflicto de datos"
        )

    except SQLAlchemyError:
        db.rollback()
        raise

    return new_company