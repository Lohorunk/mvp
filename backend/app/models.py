"""ORM-модели. Вся методика (направления, показатели, веса, критерии) хранится в БД."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DcsUnit(Base):
    __tablename__ = "dcs_units"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(50), unique=True)

    stations: Mapped[list["Station"]] = relationship(back_populates="dcs")


class Station(Base):
    __tablename__ = "stations"
    __table_args__ = (CheckConstraint("station_class IN (3, 4, 5)", name="ck_station_class"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dcs_id: Mapped[int] = mapped_column(ForeignKey("dcs_units.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    station_class: Mapped[int] = mapped_column(Integer)

    dcs: Mapped[DcsUnit] = relationship(back_populates="stations")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(200))
    position: Mapped[str] = mapped_column(String(200))
    station_id: Mapped[int | None] = mapped_column(ForeignKey("stations.id", ondelete="SET NULL"))
    # station_chief — оцениваемый (видит свою станцию), group_head — руководитель ДЦС (все станции ДЦС).
    role: Mapped[str] = mapped_column(String(20), default="station_chief", server_default="station_chief")
    dcs_id: Mapped[int | None] = mapped_column(ForeignKey("dcs_units.id", ondelete="SET NULL"), nullable=True)

    station: Mapped[Station | None] = relationship()
    dcs: Mapped[DcsUnit | None] = relationship()


class MethodologyVersion(Base):
    __tablename__ = "methodology_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    directions: Mapped[list["Direction"]] = relationship(
        back_populates="methodology", order_by="Direction.sort_order"
    )


class Direction(Base):
    __tablename__ = "directions"
    __table_args__ = (UniqueConstraint("methodology_id", "code", name="uq_direction_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    methodology_id: Mapped[int] = mapped_column(
        ForeignKey("methodology_versions.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(Integer)

    methodology: Mapped[MethodologyVersion] = relationship(back_populates="directions")
    indicators: Mapped[list["Indicator"]] = relationship(
        back_populates="direction", order_by="Indicator.sort_order"
    )


class Indicator(Base):
    __tablename__ = "indicators"
    __table_args__ = (
        UniqueConstraint("direction_id", "code", name="uq_indicator_code"),
        CheckConstraint("weight > 0", name="ck_indicator_weight"),
        CheckConstraint("max_score > 0", name="ck_indicator_max_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    direction_id: Mapped[int] = mapped_column(ForeignKey("directions.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(300))
    source_system: Mapped[str] = mapped_column(String(200))
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    max_score: Mapped[int] = mapped_column(Integer)
    # {"levels": [{"score": 0, "text": "..."}, ...], "how_to_max": "...", "short": "..."}
    criteria_json: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer)

    direction: Mapped[Direction] = relationship(back_populates="indicators")


class ReportingPeriod(Base):
    __tablename__ = "reporting_periods"
    __table_args__ = (
        CheckConstraint("period_type IN ('month', 'quarter')", name="ck_period_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    period_type: Mapped[str] = mapped_column(String(10), index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    label: Mapped[str] = mapped_column(String(50))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    sort_order: Mapped[int] = mapped_column(Integer)


class StationPeriodAssessment(Base):
    __tablename__ = "station_period_assessments"
    __table_args__ = (
        UniqueConstraint("station_id", "period_id", "methodology_id", name="uq_assessment"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("reporting_periods.id", ondelete="CASCADE"), index=True)
    methodology_id: Mapped[int] = mapped_column(
        ForeignKey("methodology_versions.id", ondelete="CASCADE"), index=True
    )
    has_safety_event: Mapped[bool] = mapped_column(Boolean, default=False)
    has_injury: Mapped[bool] = mapped_column(Boolean, default=False)
    has_securing_violation: Mapped[bool] = mapped_column(Boolean, default=False)

    scores: Mapped[list["IndicatorScore"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class IndicatorScore(Base):
    __tablename__ = "indicator_scores"
    __table_args__ = (
        UniqueConstraint("assessment_id", "indicator_id", name="uq_indicator_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("station_period_assessments.id", ondelete="CASCADE"), index=True
    )
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"), index=True)
    fact_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # NULL = показатель не заполнен (данные не поступили)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped[StationPeriodAssessment] = relationship(back_populates="scores")


class IndicatorEvent(Base):
    """Изменение балла показателя станции внутри периода (приходит с автоматической подгрузкой из источника).
    Из цепочки событий строится ход итога по дням текущего месяца и лента «Последние изменения»."""
    __tablename__ = "indicator_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("reporting_periods.id", ondelete="CASCADE"), index=True)
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    old_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    new_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fact_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class SourceSync(Base):
    """Состояние автоматической синхронизации с системой-источником (последний успешный обмен)."""
    __tablename__ = "source_syncs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_system: Mapped[str] = mapped_column(String(200), unique=True)
    last_sync_at: Mapped[datetime] = mapped_column(DateTime)
    interval_minutes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="ok")  # ok | delayed
