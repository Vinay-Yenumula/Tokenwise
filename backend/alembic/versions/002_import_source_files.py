"""Store imported CSV source files per billing month.

Revision ID: 002_import_source_files
Revises: 001_initial
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002_import_source_files"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "import_source_files",
        sa.Column("billing_month", sa.String(length=7), primary_key=True),
        sa.Column("file_key", sa.String(length=64), primary_key=True),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("import_source_files")
