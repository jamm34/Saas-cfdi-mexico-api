from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from typing_extensions import Self


class InvoiceTaxCreate(BaseModel):

    tax_code: Literal["001", "002", "003"]

    tax_type: Literal["traslado", "retencion"]

    factor_type: Literal["Tasa", "Cuota", "Exento"]

    rate: Decimal | None = Field(
        default=None,
        ge=0
    )

    base: Decimal = Field(
        gt=0
    )

    amount: Decimal | None = Field(
        default=None,
        ge=0
    )

    @model_validator(mode="after")
    def validate_tax(self) -> Self:

        if self.factor_type == "Exento":
            if self.rate is not None or self.amount is not None:
                raise ValueError(
                    "Un impuesto exento no debe incluir tasa ni importe"
                )

        else:
            if self.rate is None or self.amount is None:
                raise ValueError(
                    "Los impuestos con Tasa o Cuota requieren tasa e importe"
                )

        return self


class InvoiceTaxResponse(BaseModel):
    id: int
    tax_code: str
    tax_type: str
    factor_type: str
    rate: Decimal | None
    base: Decimal
    amount: Decimal | None

    model_config = ConfigDict(from_attributes=True)