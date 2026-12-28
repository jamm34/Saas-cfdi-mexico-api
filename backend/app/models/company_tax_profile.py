from sqlalchemy import String, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.company import Company


class CompanyTaxProfile(Base):
    __tablename__ = "company_tax_profiles"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id"),
        nullable=False,
        unique=True
    )

    tax_identifier: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    tax_regime: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    tax_address: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    postal_code: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    country_specific_data: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    company: Mapped["Company"] = relationship()