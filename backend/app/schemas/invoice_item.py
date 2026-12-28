from decimal import Decimal
from pydantic import BaseModel, Field

from app.schemas.invoice_tax import InvoiceTaxCreate
from pydantic import ConfigDict
from app.schemas.invoice_tax import InvoiceTaxResponse

class InvoiceItemCreate(BaseModel):

    product_code: str = Field(
        min_length=8,
        max_length=8
    )

    unit_code: str = Field(
        min_length=1,
        max_length=10
    )

    description: str = Field(
        min_length=1,
        max_length=1000
    )

    quantity: Decimal = Field(gt=0)

    unit_price: Decimal = Field(ge=0)

    discount: Decimal = Field(
        default=Decimal("0"),
        ge=0
    )

    taxes: list[InvoiceTaxCreate] = Field(
        default_factory=list
    )


class InvoiceItemResponse(BaseModel):
    id: int
    product_code: str
    unit_code: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount: Decimal
    amount: Decimal
    taxes: list[InvoiceTaxResponse]

    model_config = ConfigDict(from_attributes=True)