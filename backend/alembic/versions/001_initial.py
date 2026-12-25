"""Initial Tokenwise schema.

Revision ID: 001_initial
Revises:
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "billing_runs",
        sa.Column("billing_month", sa.String(length=7), primary_key=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("rows_in_file", sa.Integer(), nullable=False),
        sa.Column("platform_fee_usd", sa.Numeric(18, 2), nullable=False),
        sa.Column("days_in_month", sa.Integer(), nullable=False),
    )
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("department_code", sa.String(length=32), nullable=False),
        sa.Column("department_name", sa.String(length=200), nullable=False),
        sa.Column("monthly_budget_usd", sa.Numeric(18, 2), nullable=True),
        sa.UniqueConstraint("billing_month", "department_code"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("user_email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("employee_type", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("billing_month", "user_email"),
    )
    op.create_table(
        "user_department_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("user_email", sa.String(length=320), nullable=False),
        sa.Column("department_code", sa.String(length=32), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("source_order", sa.Integer(), nullable=False),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("project_code", sa.String(length=32), nullable=False),
        sa.Column("project_name", sa.String(length=200), nullable=False),
        sa.Column("owning_department_code", sa.String(length=32), nullable=False),
        sa.UniqueConstraint("billing_month", "project_code"),
    )
    op.create_table(
        "price_sheet",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("input_usd_per_mtok", sa.Numeric(18, 6), nullable=False),
        sa.Column("cached_input_usd_per_mtok", sa.Numeric(18, 6), nullable=False),
        sa.Column("output_usd_per_mtok", sa.Numeric(18, 6), nullable=False),
        sa.Column("source_order", sa.Integer(), nullable=False),
    )
    op.create_table(
        "model_aliases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("alias", sa.String(length=120), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.UniqueConstraint("billing_month", "alias"),
    )
    op.create_table(
        "usage_rows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("billing_month", sa.String(length=7), sa.ForeignKey("billing_runs.billing_month", ondelete="CASCADE"), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("event_id_raw", sa.Text(), nullable=False),
        sa.Column("timestamp_raw", sa.Text(), nullable=False),
        sa.Column("user_email_raw", sa.Text(), nullable=False),
        sa.Column("project_code_raw", sa.Text(), nullable=False),
        sa.Column("model_raw", sa.Text(), nullable=False),
        sa.Column("input_tokens_raw", sa.Text(), nullable=False),
        sa.Column("cached_input_tokens_raw", sa.Text(), nullable=False),
        sa.Column("output_tokens_raw", sa.Text(), nullable=False),
        sa.Column("status_raw", sa.Text(), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("user_email", sa.String(length=320), nullable=False),
        sa.Column("project_code", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("disposition", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=64), nullable=True),
        sa.Column("timestamp_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("utc_date", sa.Date(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("cached_input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("priced_model", sa.String(length=120), nullable=True),
        sa.Column("price_effective_from", sa.Date(), nullable=True),
        sa.Column("cost_usd", sa.Numeric(24, 12), nullable=True),
        sa.Column("department_code", sa.String(length=32), nullable=True),
        sa.Column("attribution", sa.String(length=16), nullable=True),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_usage_rows_billing_month", "usage_rows", ["billing_month"])
    op.create_index("ix_usage_rows_event_id", "usage_rows", ["event_id"])
    op.create_index("ix_usage_rows_disposition", "usage_rows", ["disposition"])
    op.create_index("ix_usage_rows_reason", "usage_rows", ["reason"])


def downgrade() -> None:
    op.drop_table("usage_rows")
    op.drop_table("model_aliases")
    op.drop_table("price_sheet")
    op.drop_table("projects")
    op.drop_table("user_department_history")
    op.drop_table("users")
    op.drop_table("departments")
    op.drop_table("billing_runs")
