from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User

from app.schemas.company_tax_profile import (
    CompanyTaxProfileCreate,
    CompanyTaxProfileResponse
)

from app.services.company_tax_profile_service import (
    create_tax_profile
)


router = APIRouter(
    prefix="/api/v1/tax-profiles",
    tags=["Perfiles fiscales"]
)


@router.post(
    "",
    response_model=CompanyTaxProfileResponse,
    status_code=status.HTTP_201_CREATED
)
def register_tax_profile(
    profile_data: CompanyTaxProfileCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_tax_profile(
        db=db,
        profile_data=profile_data,
        user_id=current_user.id
    )