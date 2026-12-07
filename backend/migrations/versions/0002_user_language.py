"""Add preferred_language column to users.

Revision ID: 0002_user_language
Revises: 0001_initial
Create Date: 2026-12-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_user_language"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("preferred_language", sa.String(8), nullable=False, server_default="en"))


def downgrade() -> None:
    op.drop_column("users", "preferred_language")
