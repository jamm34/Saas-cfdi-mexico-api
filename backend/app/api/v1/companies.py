from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User

from app.schemas.company import (
    CompanyCreate,
    CompanyResponse
)

from app.services.company_service import create_company


router = APIRouter(
    prefix="/api/v1/companies",
    tags=["Empresas"]
)


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED
)
def register_company(
    company_data: CompanyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_company(
        db=db,
        company_data=company_data,
        user_id=current_user.id
    )