"""Начальная схема: методика, станции, периоды, оценки

Revision ID: 0001
Revises: 
Create Date: 2026-12-06 17:53:10.867514
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('dcs_units',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('code', sa.String(length=50), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_table('methodology_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=50), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_table('reporting_periods',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('period_type', sa.String(length=10), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('label', sa.String(length=50), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.CheckConstraint("period_type IN ('month', 'quarter')", name='ck_period_type'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_index(op.f('ix_reporting_periods_period_type'), 'reporting_periods', ['period_type'], unique=False)
    op.create_table('directions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('methodology_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=10), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['methodology_id'], ['methodology_versions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('methodology_id', 'code', name='uq_direction_code')
    )
    op.create_index(op.f('ix_directions_methodology_id'), 'directions', ['methodology_id'], unique=False)
    op.create_table('stations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('dcs_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('station_class', sa.Integer(), nullable=False),
    sa.CheckConstraint('station_class IN (3, 4, 5)', name='ck_station_class'),
    sa.ForeignKeyConstraint(['dcs_id'], ['dcs_units.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_stations_dcs_id'), 'stations', ['dcs_id'], unique=False)
    op.create_table('indicators',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('direction_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=10), nullable=False),
    sa.Column('name', sa.String(length=300), nullable=False),
    sa.Column('source_system', sa.String(length=200), nullable=False),
    sa.Column('weight', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('max_score', sa.Integer(), nullable=False),
    sa.Column('criteria_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.CheckConstraint('max_score > 0', name='ck_indicator_max_score'),
    sa.CheckConstraint('weight > 0', name='ck_indicator_weight'),
    sa.ForeignKeyConstraint(['direction_id'], ['directions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('direction_id', 'code', name='uq_indicator_code')
    )
    op.create_index(op.f('ix_indicators_direction_id'), 'indicators', ['direction_id'], unique=False)
    op.create_table('station_period_assessments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('station_id', sa.Integer(), nullable=False),
    sa.Column('period_id', sa.Integer(), nullable=False),
    sa.Column('methodology_id', sa.Integer(), nullable=False),
    sa.Column('has_safety_event', sa.Boolean(), nullable=False),
    sa.Column('has_injury', sa.Boolean(), nullable=False),
    sa.Column('has_securing_violation', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['methodology_id'], ['methodology_versions.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['period_id'], ['reporting_periods.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['station_id'], ['stations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('station_id', 'period_id', 'methodology_id', name='uq_assessment')
    )
    op.create_index(op.f('ix_station_period_assessments_methodology_id'), 'station_period_assessments', ['methodology_id'], unique=False)
    op.create_index(op.f('ix_station_period_assessments_period_id'), 'station_period_assessments', ['period_id'], unique=False)
    op.create_index(op.f('ix_station_period_assessments_station_id'), 'station_period_assessments', ['station_id'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.String(length=100), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('full_name', sa.String(length=200), nullable=False),
    sa.Column('position', sa.String(length=200), nullable=False),
    sa.Column('station_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['station_id'], ['stations.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('username')
    )
    op.create_table('indicator_scores',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('assessment_id', sa.Integer(), nullable=False),
    sa.Column('indicator_id', sa.Integer(), nullable=False),
    sa.Column('fact_text', sa.Text(), nullable=True),
    sa.Column('score', sa.Integer(), nullable=True),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['assessment_id'], ['station_period_assessments.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['indicator_id'], ['indicators.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('assessment_id', 'indicator_id', name='uq_indicator_score')
    )
    op.create_index(op.f('ix_indicator_scores_assessment_id'), 'indicator_scores', ['assessment_id'], unique=False)
    op.create_index(op.f('ix_indicator_scores_indicator_id'), 'indicator_scores', ['indicator_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_indicator_scores_indicator_id'), table_name='indicator_scores')
    op.drop_index(op.f('ix_indicator_scores_assessment_id'), table_name='indicator_scores')
    op.drop_table('indicator_scores')
    op.drop_table('users')
    op.drop_index(op.f('ix_station_period_assessments_station_id'), table_name='station_period_assessments')
    op.drop_index(op.f('ix_station_period_assessments_period_id'), table_name='station_period_assessments')
    op.drop_index(op.f('ix_station_period_assessments_methodology_id'), table_name='station_period_assessments')
    op.drop_table('station_period_assessments')
    op.drop_index(op.f('ix_indicators_direction_id'), table_name='indicators')
    op.drop_table('indicators')
    op.drop_index(op.f('ix_stations_dcs_id'), table_name='stations')
    op.drop_table('stations')
    op.drop_index(op.f('ix_directions_methodology_id'), table_name='directions')
    op.drop_table('directions')
    op.drop_index(op.f('ix_reporting_periods_period_type'), table_name='reporting_periods')
    op.drop_table('reporting_periods')
    op.drop_table('methodology_versions')
    op.drop_table('dcs_units')
