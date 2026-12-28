from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import require_admin
from app.models.user import User

from app.schemas.country import (
    CountryCreate,
    CountryResponse
)

from app.services.country_service import create_country


router = APIRouter(
    prefix="/api/v1/countries",
    tags=["Países"]
)


@router.post(
    "",
    response_model=CountryResponse,
    status_code=status.HTTP_201_CREATED
)
def register_country(
    country_data: CountryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return create_country(db, country_data)