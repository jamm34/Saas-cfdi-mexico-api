from fastapi import HTTPException, status

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.country import Country
from app.schemas.country import CountryCreate


def create_country(
    db: Session,
    country_data: CountryCreate
) -> Country:

    iso_code = country_data.iso_code.upper().strip()
    name = country_data.name.strip()

    # Verificar si el país ya existe
    statement = select(Country).where(
        Country.iso_code == iso_code
    )

    existing_country = db.scalar(statement)

    if existing_country:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El país ya está registrado"
        )

    # Crear el país
    new_country = Country(
        iso_code=iso_code,
        name=name,
        is_active=False
    )

    try:
        db.add(new_country)
        db.commit()
        db.refresh(new_country)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El país ya está registrado"
        )

    return new_country