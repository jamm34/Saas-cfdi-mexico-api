from pydantic import BaseModel, ConfigDict


class InvoiceReceiverResponse(BaseModel):
    id: int
    tax_identifier: str
    name: str
    tax_regime: str
    postal_code: str
    country_specific_data: dict

    model_config = ConfigDict(from_attributes=True)