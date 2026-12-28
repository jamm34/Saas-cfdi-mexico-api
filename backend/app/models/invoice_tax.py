from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.invoice_receiver import InvoiceReceiver
    from app.models.invoice_item import InvoiceItem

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
from app.models.invoice_item import InvoiceItem


class InvoiceTax(Base):
    __tablename__ = "invoice_taxes"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    invoice_item_id: Mapped[int] = mapped_column(
        ForeignKey("invoice_items.id"),
        nullable=False,
        index=True
    )

    tax_code: Mapped[str] = mapped_column(
        String(3),
        nullable=False
    )

    tax_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    factor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    rate: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 6),
        nullable=True
    )

    base: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        nullable=False
    )

    amount: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 6),
        nullable=True
    )

    invoice_item: Mapped[InvoiceItem] = relationship(
    back_populates="taxes"
    )