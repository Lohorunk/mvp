"""Чистый (без БД) сервис расчёта рейтинга, резервов и бенчмарков по ДЦС.

Все величины считаются в Decimal, чтобы эталонные значения (4,70 / 3,05 / 2,35)
совпадали точно, без ошибок двоичной арифметики.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import Iterable, Sequence

MAX_TOTAL = Decimal("5.00")
BASELINE_PCT = Decimal("80")
BASELINE_SCORE = (MAX_TOTAL * BASELINE_PCT / Decimal(100)).quantize(Decimal("0.01"))  # 4.00
RESERVE_PCT = Decimal("50")

STATUS_ELIGIBLE = "eligible"

ZONE_GOOD = "good"
ZONE_RESERVE = "reserve"
ZONE_LOW = "low"
ZONE_NODATA = "nodata"

# Вместо исключения из рейтинга — вычет баллов из итога (итог не опускается ниже 0)
PENALTIES = {
    "has_safety_event": ("Событие по ответственности за работниками станции (Д)", Decimal("1.00")),
    "has_injury": ("Травматический случай с работниками станции (Д)", Decimal("1.00")),
    "has_securing_violation": ("Нарушение норм закрепления подвижного состава", Decimal("0.50")),
}

Q2 = Decimal("0.01")


def q2(value: Decimal) -> Decimal:
    return value.quantize(Q2, rounding=ROUND_HALF_UP)


def q1(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def zone_for_pct(pct: Decimal | None) -> str:
    """Светофор: ≥80 — хорошо, 50–79,9 — есть резерв, <50 — низкий, None — нет данных."""
    if pct is None:
        return ZONE_NODATA
    if pct >= BASELINE_PCT:
        return ZONE_GOOD
    if pct >= RESERVE_PCT:
        return ZONE_RESERVE
    return ZONE_LOW


# --------------------------------------------------------------------------- #
# Методика
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class IndicatorDef:
    id: int
    code: str
    name: str
    direction_code: str
    weight: Decimal
    max_score: int
    sort_order: int = 0

    @property
    def max_contribution(self) -> Decimal:
        return self.weight * self.max_score


@dataclass(frozen=True)
class DirectionDef:
    code: str
    name: str
    sort_order: int = 0


@dataclass(frozen=True)
class Methodology:
    directions: tuple[DirectionDef, ...]
    indicators: tuple[IndicatorDef, ...]

    @property
    def max_total(self) -> Decimal:
        return sum((i.max_contribution for i in self.indicators), Decimal(0))

    def direction_max(self, direction_code: str) -> Decimal:
        return sum(
            (i.max_contribution for i in self.indicators if i.direction_code == direction_code),
            Decimal(0),
        )


# --------------------------------------------------------------------------- #
# Входные данные по станции за период
# --------------------------------------------------------------------------- #
@dataclass
class AssessmentInput:
    station_id: int
    scores: dict[int, int | None]  # indicator_id -> балл (None = не заполнено)
    has_safety_event: bool = False
    has_injury: bool = False
    has_securing_violation: bool = False


@dataclass
class IndicatorResult:
    indicator: IndicatorDef
    score: int | None
    contribution: Decimal
    max_contribution: Decimal
    lost_contribution: Decimal
    pct: Decimal | None

    @property
    def zone(self) -> str:
        return zone_for_pct(self.pct)


@dataclass
class DirectionResult:
    code: str
    name: str
    contribution: Decimal
    max_contribution: Decimal
    pct: Decimal


@dataclass
class StationResult:
    station_id: int
    status: str
    penalty_reasons: list[str]
    penalty: Decimal
    base_score: Decimal  # сумма вкладов до вычета
    total_score: Decimal
    pct: Decimal
    filled: int
    total_indicators: int
    lost_total: Decimal
    indicators: list[IndicatorResult]
    directions: list[DirectionResult]
    rank: int | None = None

    @property
    def is_eligible(self) -> bool:
        return self.status == STATUS_ELIGIBLE

    @property
    def zone(self) -> str:
        return zone_for_pct(self.pct)


def indicator_result(ind: IndicatorDef, score: int | None) -> IndicatorResult:
    if score is not None and not (0 <= score <= ind.max_score):
        raise ValueError(f"Балл {score} вне диапазона 0..{ind.max_score} для {ind.code}")
    max_c = ind.max_contribution
    if score is None:
        return IndicatorResult(ind, None, Decimal(0), max_c, max_c, None)
    contribution = ind.weight * score
    return IndicatorResult(
        indicator=ind,
        score=score,
        contribution=contribution,
        max_contribution=max_c,
        lost_contribution=max_c - contribution,
        pct=q1(Decimal(score) * 100 / ind.max_score),
    )


def compute_station(methodology: Methodology, a: AssessmentInput) -> StationResult:
    ind_results = [indicator_result(i, a.scores.get(i.id)) for i in methodology.indicators]
    filled = sum(1 for r in ind_results if r.score is not None)
    total = sum((r.contribution for r in ind_results), Decimal(0))

    directions = []
    for d in methodology.directions:
        rows = [r for r in ind_results if r.indicator.direction_code == d.code]
        contrib = sum((r.contribution for r in rows), Decimal(0))
        dmax = sum((r.max_contribution for r in rows), Decimal(0))
        directions.append(
            DirectionResult(d.code, d.name, contrib, dmax, q1(contrib * 100 / dmax) if dmax else Decimal(0))
        )

    hits = [(text, pts) for flag, (text, pts) in PENALTIES.items() if getattr(a, flag)]
    penalty = min(total, sum((pts for _, pts in hits), Decimal(0)))
    # Исключений нет: все станции в рейтинге. Отсутствие данных — ошибка обмена с источником;
    # недостающие значения подставляются до расчёта (см. services.load_period), здесь вклад = 0.
    status = STATUS_ELIGIBLE

    max_total = methodology.max_total
    lost_total = sum((r.lost_contribution for r in ind_results if r.score is not None), Decimal(0))
    final = total - penalty
    return StationResult(
        station_id=a.station_id,
        status=status,
        penalty_reasons=[f"{text}: −{str(pts).replace('.', ',')}" for text, pts in hits],
        penalty=penalty,
        base_score=total,
        total_score=final,
        pct=q1(final * 100 / max_total) if max_total else Decimal(0),
        filled=filled,
        total_indicators=len(methodology.indicators),
        lost_total=lost_total,
        indicators=ind_results,
        directions=directions,
    )


def top_losses(result: StationResult, limit: int | None = None) -> list[IndicatorResult]:
    """Точки роста: показатели с lost_contribution > 0 по убыванию потерянных баллов.

    При равной потере выше показатель с меньшим % выполнения, затем по порядку методики.
    """
    rows = [r for r in result.indicators if r.score is not None and r.lost_contribution > 0]
    rows.sort(key=lambda r: (-r.lost_contribution, r.pct if r.pct is not None else 0, r.indicator.sort_order))
    return rows[:limit] if limit else rows


def assign_ranks(results: Iterable[StationResult]) -> None:
    """Спортивная нумерация при ничьей (1, 2, 2, 4). Только для допущенных станций."""
    eligible = sorted((r for r in results if r.is_eligible), key=lambda r: -r.total_score)
    prev_score: Decimal | None = None
    prev_rank = 0
    for idx, r in enumerate(eligible, start=1):
        if prev_score is not None and r.total_score == prev_score:
            r.rank = prev_rank
        else:
            r.rank = idx
            prev_rank = idx
            prev_score = r.total_score
    for r in results:
        if not r.is_eligible:
            r.rank = None


@dataclass
class Benchmarks:
    eligible_count: int
    total_count: int
    dcs_avg_score: Decimal | None
    dcs_median_score: Decimal | None
    leader_score: Decimal | None
    leader_station_ids: list[int]
    dcs_avg_direction_pct: dict[str, Decimal]
    dcs_avg_direction_contribution: dict[str, Decimal]
    dcs_avg_indicator_pct: dict[int, Decimal]
    zone_counts: dict[str, int] = field(default_factory=dict)


def compute_benchmarks(methodology: Methodology, results: Sequence[StationResult]) -> Benchmarks:
    """Средние по ДЦС считаются только по станциям со статусом eligible."""
    eligible = [r for r in results if r.is_eligible]
    n = len(eligible)
    zone_counts = {ZONE_GOOD: 0, ZONE_RESERVE: 0, ZONE_LOW: 0, ZONE_NODATA: 0}
    for r in results:
        zone_counts[r.zone] += 1
    if n == 0:
        return Benchmarks(0, len(results), None, None, None, [], {}, {}, {}, zone_counts)

    totals = [r.total_score for r in eligible]
    avg = sum(totals, Decimal(0)) / n
    leader = max(totals)
    dir_pct: dict[str, Decimal] = {}
    dir_contrib: dict[str, Decimal] = {}
    for d in methodology.directions:
        vals = [next(x for x in r.directions if x.code == d.code) for r in eligible]
        dir_contrib[d.code] = q2(sum((v.contribution for v in vals), Decimal(0)) / n)
        dmax = methodology.direction_max(d.code)
        dir_pct[d.code] = q1(sum((v.contribution for v in vals), Decimal(0)) * 100 / (dmax * n))
    ind_pct: dict[int, Decimal] = {}
    for idx, ind in enumerate(methodology.indicators):
        s = sum((Decimal(r.indicators[idx].score or 0) for r in eligible), Decimal(0))
        ind_pct[ind.id] = q1(s * 100 / (ind.max_score * n))
    return Benchmarks(
        eligible_count=n,
        total_count=len(results),
        dcs_avg_score=q2(avg),
        dcs_median_score=q2(Decimal(median(totals))),
        leader_score=leader,
        leader_station_ids=[r.station_id for r in eligible if r.total_score == leader],
        dcs_avg_direction_pct=dir_pct,
        dcs_avg_direction_contribution=dir_contrib,
        dcs_avg_indicator_pct=ind_pct,
        zone_counts=zone_counts,
    )


def compute_period(
    methodology: Methodology, assessments: Sequence[AssessmentInput]
) -> tuple[list[StationResult], Benchmarks]:
    results = [compute_station(methodology, a) for a in assessments]
    assign_ranks(results)
    return results, compute_benchmarks(methodology, results)


def rank_map(results: Iterable[StationResult]) -> dict[int, int]:
    """Места в произвольной подгруппе (например, внутри класса станций) по тем же правилам ничьей."""
    eligible = sorted((r for r in results if r.is_eligible), key=lambda r: -r.total_score)
    out: dict[int, int] = {}
    prev_score: Decimal | None = None
    prev_rank = 0
    for idx, r in enumerate(eligible, start=1):
        if prev_score is None or r.total_score != prev_score:
            prev_rank, prev_score = idx, r.total_score
        out[r.station_id] = prev_rank
    return out


# Наименьший шаг оценки: один критерий самого лёгкого показателя (вес 0,10 × 1 балл).
# Разрыв между соседями меньше этого шага не считается реальной разницей.
MIN_STEP = Decimal("0.10")
