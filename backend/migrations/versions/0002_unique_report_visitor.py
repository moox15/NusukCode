"""Enforce one report event per code and visitor.

Revision ID: 0002_report_dedupe
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_report_dedupe"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_code_events_report_visitor",
        "code_events",
        ["code_id", "visitor_key"],
        unique=True,
        sqlite_where=sa.text("event_type = 'report' AND visitor_key IS NOT NULL"),
        postgresql_where=sa.text("event_type = 'report' AND visitor_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_code_events_report_visitor", table_name="code_events")
