from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CompanyCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=255
    )

    country_id: int = Field(
        gt=0
    )


class CompanyResponse(BaseModel):
    id: int
    name: str
    country_id: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )