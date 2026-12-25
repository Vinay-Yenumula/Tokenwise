"""PostgreSQL models. Money columns use NUMERIC, never float."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class BillingRun(Base):
    __tablename__ = "billing_runs"

    billing_month: Mapped[str] = mapped_column(String(7), primary_key=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    rows_in_file: Mapped[int] = mapped_column(Integer, nullable=False)
    platform_fee_usd: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    days_in_month: Mapped[int] = mapped_column(Integer, nullable=False)

    departments: Mapped[list[Department]] = relationship(back_populates="run", cascade="all, delete-orphan")
    usage_rows: Mapped[list[UsageRow]] = relationship(back_populates="run", cascade="all, delete-orphan")


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("billing_month", "department_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    department_code: Mapped[str] = mapped_column(String(32), nullable=False)
    department_name: Mapped[str] = mapped_column(String(200), nullable=False)
    monthly_budget_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)

    run: Mapped[BillingRun] = relationship(back_populates="departments")


class AppUser(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("billing_month", "user_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    user_email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    employee_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")


class UserDepartmentHistory(Base):
    __tablename__ = "user_department_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    user_email: Mapped[str] = mapped_column(String(320), nullable=False)
    department_code: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    source_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (UniqueConstraint("billing_month", "project_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    project_code: Mapped[str] = mapped_column(String(32), nullable=False)
    project_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    owning_department_code: Mapped[str] = mapped_column(String(32), nullable=False, default="")


class PriceSheetRow(Base):
    __tablename__ = "price_sheet"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    input_usd_per_mtok: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    cached_input_usd_per_mtok: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    output_usd_per_mtok: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    source_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ModelAlias(Base):
    __tablename__ = "model_aliases"
    __table_args__ = (UniqueConstraint("billing_month", "alias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"))
    alias: Mapped[str] = mapped_column(String(120), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)


class UsageRow(Base):
    __tablename__ = "usage_rows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    billing_month: Mapped[str] = mapped_column(ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), index=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_id_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timestamp_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    user_email_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    project_code_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    input_tokens_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cached_input_tokens_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_tokens_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    event_id: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    user_email: Mapped[str] = mapped_column(String(320), nullable=False, default="")
    project_code: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    disposition: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    utc_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cached_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    priced_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    price_effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), nullable=True)
    department_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    attribution: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    run: Mapped[BillingRun] = relationship(back_populates="usage_rows")


class ImportSourceFile(Base):
    __tablename__ = "import_source_files"

    billing_month: Mapped[str] = mapped_column(String(7), primary_key=True)
    file_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
