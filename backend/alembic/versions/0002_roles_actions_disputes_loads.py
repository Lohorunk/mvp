"""Роли пользователей, меры по точкам роста, оспаривание данных, журнал загрузок

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09 17:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("role", sa.String(length=20), nullable=False, server_default="station_chief"))
    op.add_column("users", sa.Column("dcs_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_users_dcs", "users", "dcs_units", ["dcs_id"], ["id"], ondelete="SET NULL")

    op.create_table(
        "improvement_actions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("station_id", sa.Integer(), sa.ForeignKey("stations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("reporting_periods.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_id", sa.Integer(), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner", sa.String(length=200), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("updated_by", sa.String(length=200), nullable=False),
        sa.UniqueConstraint("station_id", "period_id", "indicator_id", name="uq_action"),
        sa.CheckConstraint("status IN ('planned', 'in_progress', 'done')", name="ck_action_status"),
    )
    op.create_index("ix_improvement_actions_station_id", "improvement_actions", ["station_id"])
    op.create_index("ix_improvement_actions_period_id", "improvement_actions", ["period_id"])

    op.create_table(
        "data_disputes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("station_id", sa.Integer(), sa.ForeignKey("stations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("reporting_periods.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_id", sa.Integer(), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author", sa.String(length=200), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("response", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('new', 'review', 'accepted', 'rejected')", name="ck_dispute_status"),
    )
    op.create_index("ix_data_disputes_station_id", "data_disputes", ["station_id"])
    op.create_index("ix_data_disputes_period_id", "data_disputes", ["period_id"])

    op.create_table(
        "data_loads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("reporting_periods.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_system", sa.String(length=200), nullable=False),
        sa.Column("loaded_at", sa.DateTime(), nullable=True),
        sa.Column("planned_at", sa.DateTime(), nullable=False),
        sa.Column("stations_expected", sa.Integer(), nullable=False),
        sa.Column("stations_loaded", sa.Integer(), nullable=False),
        sa.Column("next_update", sa.Date(), nullable=True),
        sa.UniqueConstraint("period_id", "source_system", name="uq_data_load"),
    )
    op.create_index("ix_data_loads_period_id", "data_loads", ["period_id"])


def downgrade() -> None:
    op.drop_table("data_loads")
    op.drop_table("data_disputes")
    op.drop_table("improvement_actions")
    op.drop_constraint("fk_users_dcs", "users", type_="foreignkey")
    op.drop_column("users", "dcs_id")
    op.drop_column("users", "role")
