"""Штрафные баллы вместо исключения, автоматическая подгрузка: события показателей и синхронизация
источников. Убраны оспаривание данных и журнал ручных загрузок.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09 20:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("data_loads")
    op.drop_table("data_disputes")
    op.execute("DELETE FROM users WHERE role = 'analyst'")

    op.create_table(
        "indicator_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("station_id", sa.Integer(), sa.ForeignKey("stations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("reporting_periods.id", ondelete="CASCADE"), nullable=False),
        sa.Column("indicator_id", sa.Integer(), sa.ForeignKey("indicators.id", ondelete="CASCADE"), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("old_score", sa.Integer(), nullable=True),
        sa.Column("new_score", sa.Integer(), nullable=True),
        sa.Column("fact_text", sa.Text(), nullable=True),
    )
    op.create_index("ix_indicator_events_station_id", "indicator_events", ["station_id"])
    op.create_index("ix_indicator_events_period_id", "indicator_events", ["period_id"])
    op.create_index("ix_indicator_events_occurred_at", "indicator_events", ["occurred_at"])

    op.create_table(
        "source_syncs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_system", sa.String(length=200), nullable=False, unique=True),
        sa.Column("last_sync_at", sa.DateTime(), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ok"),
    )


def downgrade() -> None:
    op.drop_table("source_syncs")
    op.drop_table("indicator_events")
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
    )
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
    )
