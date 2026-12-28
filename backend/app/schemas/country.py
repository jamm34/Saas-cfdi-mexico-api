from pydantic import BaseModel, Field, ConfigDict


class CountryCreate(BaseModel):
    iso_code: str = Field(
        min_length=2,
        max_length=2
    )

    name: str = Field(
        min_length=2,
        max_length=100
    )


class CountryResponse(BaseModel):
    id: int
    iso_code: str
    name: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)