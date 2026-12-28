from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)


class CompanyTaxProfileCreate(BaseModel):

    company_id: int = Field(gt=0)

    tax_identifier: str = Field(
        min_length=5,
        max_length=30
    )

    tax_regime: str = Field(
        min_length=1,
        max_length=20
    )

    tax_address: str = Field(
        min_length=5,
        max_length=255
    )

    postal_code: str = Field(
        min_length=1,
        max_length=20
    )

    country_specific_data: dict = Field(
        default_factory=dict
    )


class CompanyTaxProfileResponse(BaseModel):

    id: int
    company_id: int
    tax_identifier: str
    tax_regime: str
    tax_address: str
    postal_code: str
    country_specific_data: dict
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True
    )