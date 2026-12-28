    
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.invoice_tax import InvoiceTax
from decimal import Decimal

from sqlalchemy import (
    String,
    ForeignKey,
    Numeric
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from app.db.base import Base
from app.models.invoice import Invoice




class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=False,
        index=True
    )

    product_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    unit_code: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        String(1000),
        nullable=False
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        nullable=False
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        nullable=False
    )

    discount: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        default=Decimal("0"),
        nullable=False
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        nullable=False
    )

    invoice: Mapped[Invoice] = relationship(
    back_populates="items"
    )

    taxes: Mapped[list["InvoiceTax"]] = relationship(
        back_populates="invoice_item"
    )