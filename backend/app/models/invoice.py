from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.invoice_receiver import InvoiceReceiver
    from app.models.invoice_item import InvoiceItem
    
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Numeric,
    Text
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.company import Company


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        nullable=False,
        index=True
    )

    invoice_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    invoice_type: Mapped[str] = mapped_column(
    String(1),
    default="I",
    nullable=False
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True
    )

    payment_form: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="MXN",
        nullable=False
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        default=Decimal("0"),
        nullable=False
    )

    total: Mapped[Decimal] = mapped_column(
        Numeric(18, 6),
        default=Decimal("0"),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="draft",
        nullable=False
    )

    external_uuid: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    xml_content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    stamped_at: Mapped[datetime | None] = mapped_column(
    DateTime(timezone=True),
    nullable=True
    )

    pac_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    receiver: Mapped["InvoiceReceiver"] = relationship(
    back_populates="invoice",
    uselist=False
    )

    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice"
    )

    company: Mapped[Company] = relationship()