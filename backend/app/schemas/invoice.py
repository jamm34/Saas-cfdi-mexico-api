from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.invoice_item import InvoiceItemCreate

from datetime import datetime
from pydantic import ConfigDict

from app.schemas.invoice_item import InvoiceItemResponse
from app.schemas.invoice_receiver import InvoiceReceiverResponse

from pydantic import field_validator

from app.fiscal.mexico.validators import validate_rfc


class InvoiceCreate(BaseModel):

    company_id: int = Field(gt=0)

    invoice_number: str = Field(
        min_length=1,
        max_length=50
    )

    currency: str = Field(
        default="MXN",
        min_length=3,
        max_length=3
    )

    invoice_type: Literal["I"] = "I"

    receiver_rfc: str = Field(
        min_length=12,
        max_length=13
    )

    receiver_name: str = Field(
        min_length=1,
        max_length=255
    )

    receiver_tax_regime: str = Field(
        min_length=3,
        max_length=3
    )

    receiver_postal_code: str = Field(
        min_length=5,
        max_length=5
    )

    cfdi_use: str = Field(
        min_length=3,
        max_length=3
    )

    payment_method: Literal["PUE", "PPD"]

    payment_form: str = Field(
        min_length=2,
        max_length=2
    )

    items: list[InvoiceItemCreate] = Field(
        min_length=1
    )


@field_validator("receiver_rfc")
@classmethod
def validate_receiver_rfc(cls, value: str) -> str:

    normalized_rfc = value.strip().upper()

    if not validate_rfc(normalized_rfc):
        raise ValueError(
            "El RFC del receptor tiene un formato incorrecto"
        )

    return normalized_rfc


class InvoiceResponse(BaseModel):
    id: int
    company_id: int
    invoice_number: str
    invoice_type: str
    currency: str
    payment_method: str | None
    payment_form: str | None
    subtotal: Decimal
    total: Decimal
    status: str
    created_at: datetime

    receiver: InvoiceReceiverResponse
    items: list[InvoiceItemResponse]

    model_config = ConfigDict(from_attributes=True)