from sqlalchemy import (
    String,
    ForeignKey,
    JSON,
    UniqueConstraint
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from app.db.base import Base
from app.models.invoice import Invoice


class InvoiceReceiver(Base):
    __tablename__ = "invoice_receivers"

    __table_args__ = (
        UniqueConstraint(
            "invoice_id",
            name="uq_invoice_receiver"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=False
    )

    tax_identifier: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    tax_regime: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    postal_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    country_specific_data: Mapped[dict] = mapped_column(
        JSON,
        default=dict,
        nullable=False
    )

    invoice: Mapped[Invoice] = relationship(
    back_populates="receiver"
    )