"""Create initial NusukCode schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "codes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("normalized_code", sa.String(length=80), nullable=False),
        sa.Column("owner_label", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("shown_count", sa.Integer(), nullable=False),
        sa.Column("copy_count", sa.Integer(), nullable=False),
        sa.Column("report_count", sa.Integer(), nullable=False),
        sa.Column("last_shown_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("normalized_code", name="uq_codes_normalized_code"),
    )
    op.create_index("ix_codes_id", "codes", ["id"])
    op.create_index("ix_codes_normalized_code", "codes", ["normalized_code"])
    op.create_index("ix_codes_status", "codes", ["status"])

    op.create_table(
        "code_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code_id", sa.Integer(), sa.ForeignKey("codes.id"), nullable=False),
        sa.Column("event_type", sa.String(length=24), nullable=False),
        sa.Column("visitor_key", sa.String(length=64), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_code_events_code_id", "code_events", ["code_id"])
    op.create_index("ix_code_events_event_type", "code_events", ["event_type"])
    op.create_index("ix_code_events_visitor_key", "code_events", ["visitor_key"])

    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code_id", sa.Integer(), sa.ForeignKey("codes.id"), nullable=False),
        sa.Column("reason", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_reports_code_id", "reports", ["code_id"])
    op.create_index("ix_reports_status", "reports", ["status"])


def downgrade() -> None:
    op.drop_index("ix_reports_status", table_name="reports")
    op.drop_index("ix_reports_code_id", table_name="reports")
    op.drop_table("reports")
    op.drop_index("ix_code_events_visitor_key", table_name="code_events")
    op.drop_index("ix_code_events_event_type", table_name="code_events")
    op.drop_index("ix_code_events_code_id", table_name="code_events")
    op.drop_table("code_events")
    op.drop_index("ix_codes_status", table_name="codes")
    op.drop_index("ix_codes_normalized_code", table_name="codes")
    op.drop_index("ix_codes_id", table_name="codes")
    op.drop_table("codes")
