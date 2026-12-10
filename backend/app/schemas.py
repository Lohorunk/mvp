"""Pydantic v2-схемы ответов API. Числа отдаются как float, округлённые до 0,01."""
from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(examples=["chief"])
    password: str = Field(examples=["demo123"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StationOut(BaseModel):
    id: int
    name: str
    station_class: int
    dcs_id: int


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    position: str
    role: str
    role_label: str
    home: str  # стартовый экран роли
    can_switch_station: bool
    can_drill_down: bool
    station: StationOut | None


class DcsOut(BaseModel):
    id: int
    name: str
    code: str


class PeriodOut(BaseModel):
    id: int
    period_type: str
    code: str
    label: str
    start_date: str
    end_date: str
    sort_order: int
    is_current: bool = False  # период идёт, данные подгружаются автоматически


class MethodologyOut(BaseModel):
    id: int
    code: str
    name: str
    is_active: bool


class FilterDefaults(BaseModel):
    station_id: int | None
    methodology_id: int | None
    month_period_id: int | None
    quarter_period_id: int | None


class FiltersOut(BaseModel):
    dcs_units: list[DcsOut]
    stations: list[StationOut]
    months: list[PeriodOut]
    quarters: list[PeriodOut]
    methodologies: list[MethodologyOut]
    defaults: FilterDefaults
    baseline_pct: float
    baseline_score: float
    max_score: float


# ---------------------------- Dashboard ---------------------------- #
class CriterionLevel(BaseModel):
    score: int
    text: str


class IndicatorRow(BaseModel):
    id: int
    code: str
    name: str
    short_name: str
    direction_code: str
    direction_name: str
    source_system: str
    weight: float
    score: int | None
    max_score: int
    contribution: float
    max_contribution: float
    lost_contribution: float
    pct: float | None
    zone: str
    dcs_avg_pct: float | None
    fact_text: str | None
    comment: str | None
    criteria: list[CriterionLevel]
    how_to_max: str
    why: str = ""
    group_avg_pct: float | None = None
    loss_streak: int = 0
    spark: list[float | None] = []
    no_data: bool = False  # данные не поступили из источника (сбой обмена)
    carried: bool = False  # показано значение за прошлый период
    last_change: "EventOut | None" = None  # последнее изменение балла в периоде


class KpiOut(BaseModel):
    total_score: float
    max_score: float
    pct: float
    zone: str
    rank: int | None
    rank_total: int
    stations_total: int
    prev_rank: int | None
    rank_change: int | None
    prev_period_label: str | None
    dcs_avg_score: float | None
    delta_vs_dcs_avg: float | None
    baseline_score: float
    delta_vs_baseline: float
    lost_total: float
    indicators_below_max: int
    filled: int
    total_indicators: int
    data_issue: str | None = None  # сбой обмена с источником
    penalty: float = 0
    base_score: float = 0  # сумма вкладов до вычета штрафа
    penalty_reasons: list[str] = []
    group_label: str
    rank_group: int | None
    rank_group_total: int
    prev_rank_group: int | None
    rank_group_change: int | None
    group_avg_score: float | None
    delta_vs_group_avg: float | None
    prev_total_score: float | None
    delta_vs_prev: float | None
    year_ago_label: str | None
    year_ago_score: float | None
    delta_vs_year_ago: float | None
    score_7d_ago: float | None = None
    delta_7d: float | None = None
    rank_group_7d_ago: int | None = None


class DirectionOut(BaseModel):
    code: str
    name: str
    contribution: float
    max_contribution: float
    pct: float
    zone: str
    dcs_avg_pct: float | None
    dcs_avg_contribution: float | None
    delta_vs_dcs_pct: float | None
    baseline_pct: float
    lost_contribution: float
    group_avg_pct: float | None = None
    delta_vs_group_pct: float | None = None


class HistoryPoint(BaseModel):
    period_id: int
    label: str
    station_score: float | None
    dcs_avg_score: float | None
    baseline_score: float
    gap: float | None
    rank: int | None
    group_avg_score: float | None = None
    rank_group: int | None = None


class SyncOut(BaseModel):
    source_system: str
    last_sync_at: str
    minutes_ago: int
    interval_minutes: int
    status: str  # ok | delayed
    indicators: list[str]


class EventOut(BaseModel):
    occurred_at: str
    station_id: int
    station_name: str
    indicator_id: int
    code: str
    short_name: str
    old_score: int | None
    new_score: int | None
    max_score: int
    delta: float  # изменение итога станции, баллов
    fact_text: str | None


class DailyPoint(BaseModel):
    date: str
    station_score: float | None
    group_avg_score: float | None
    dcs_avg_score: float | None
    rank_group: int | None
    baseline_score: float


class DashboardOut(BaseModel):
    station: StationOut
    period: PeriodOut
    methodology: MethodologyOut
    dcs: DcsOut
    kpi: KpiOut
    directions: list[DirectionOut]
    top_losses: list[IndicatorRow]
    history: list[HistoryPoint]
    indicators: list[IndicatorRow]
    prev_period_label: str | None = None
    events: list[EventOut] = []
    daily: list[DailyPoint] = []
    syncs: list[SyncOut] = []
    data_as_of: str = ""


# ---------------------------- Ratings ---------------------------- #
class RatingRow(BaseModel):
    station_id: int
    station_name: str
    station_class: int
    rank: int | None
    is_tie: bool
    total_score: float
    pct: float
    zone: str
    delta_vs_dcs_avg: float | None
    penalty_reasons: list[str]
    data_issue: str | None = None
    penalty: float = 0
    filled: int
    total_indicators: int
    rank_all: int | None = None
    prev_rank: int | None = None
    rank_change: int | None = None
    score_change: float | None = None
    spark: list[float | None] = []
    is_close: bool = False
    can_open: bool = False


class ProgressRow(BaseModel):
    station_id: int
    station_name: str
    station_class: int
    total_score: float
    prev_score: float
    score_change: float
    rank: int | None


class RatingSummary(BaseModel):
    leader_name: str | None
    leader_score: float | None
    dcs_avg_score: float | None
    dcs_median_score: float | None
    your_station_id: int | None
    your_score: float | None
    your_rank: int | None
    eligible_count: int
    total_count: int
    baseline_score: float
    max_score: float
    scope: str = "all"
    scope_label: str = ""
    prev_period_label: str | None = None
    min_step: float = 0.1


class RatingsOut(BaseModel):
    period: PeriodOut
    dcs: DcsOut
    summary: RatingSummary
    rows: list[RatingRow]
    top_progress: list[ProgressRow] = []
    data_as_of: str = ""


# ---------------------------- Heatmap ---------------------------- #
class HeatCell(BaseModel):
    direction_code: str
    pct: float
    zone: str
    contribution: float
    max_contribution: float


class HeatRow(BaseModel):
    station_id: int | None
    station_name: str
    station_class: int | None
    is_average: bool
    total_score: float | None
    total_pct: float | None
    total_zone: str
    rank: int | None
    note: str = ""
    penalty_reasons: list[str] = []
    data_issue: str | None = None
    penalty: float = 0
    cells: list[HeatCell]


class WeakIndicator(BaseModel):
    code: str
    name: str
    source_system: str
    weight: float
    stations_below_max: int
    stations_considered: int
    dcs_avg_pct: float
    total_lost: float


class HeatDirection(BaseModel):
    code: str
    name: str
    max_contribution: float


class HeatmapOut(BaseModel):
    period: PeriodOut
    dcs: DcsOut
    directions: list[HeatDirection]
    average_row: HeatRow
    rows: list[HeatRow]
    zone_counts: dict[str, int]
    penalized_count: int
    top_weak_indicators: list[WeakIndicator]
    weak_indicators: list[WeakIndicator] = []
    norm_history: list["NormPoint"] = []
    distribution: "DistributionOut | None" = None
    incomplete: list["IncompleteStation"] = []
    syncs: list[SyncOut] = []
    data_as_of: str = ""


class NormPoint(BaseModel):
    period_id: int
    label: str
    at_norm: int  # станций с итогом ≥ нормы
    total: int  # станций с результатом
    avg_score: float | None
    is_current: bool


class DistStation(BaseModel):
    station_id: int
    station_name: str
    score: float
    z: float  # отклонение от среднего в σ
    penalty: float


class HistBin(BaseModel):
    lo: float
    hi: float
    count: int
    stations: list[str]


class DistributionOut(BaseModel):
    mean: float
    std: float
    median: float
    stations: list[DistStation]
    bins: list[HistBin] = []  # гистограмма итогов, шаг 0,25


class IncompleteStation(BaseModel):
    """Сбой обмена: по станции не поступили данные части показателей."""
    station_id: int
    station_name: str
    filled: int
    total: int
    missing: list[str]
    sources: list[str]
    carried: bool = True  # подставлены значения за прошлый период


# ---------------------------- Методика ---------------------------- #
class MethodologyIndicator(BaseModel):
    id: int
    code: str
    name: str
    short_name: str
    source_system: str
    weight: float
    max_score: int
    max_contribution: float
    criteria: list[CriterionLevel]
    how_to_max: str
    why: str


class MethodologyDirection(BaseModel):
    code: str
    name: str
    max_contribution: float
    indicators: list[MethodologyIndicator]


class MethodologyFull(BaseModel):
    id: int
    code: str
    name: str
    max_score: float
    baseline_pct: float
    baseline_score: float
    reserve_pct: float
    min_step: float
    penalties: list["PenaltyOut"]
    directions: list[MethodologyDirection]


class PenaltyOut(BaseModel):
    reason: str
    points: float


class NotificationOut(BaseModel):
    kind: str  # red_zone | drop | penalty | data
    title: str
    text: str
    station_id: int | None
    indicator_id: int | None
    period_id: int | None


HeatmapOut.model_rebuild()
IndicatorRow.model_rebuild()
MethodologyFull.model_rebuild()
