"""Слой доступа к данным: загружает методику и оценки из БД и передаёт их в чистый сервис расчёта."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import models as m
from app.config import now
from app.scoring import (
    AssessmentInput,
    Benchmarks,
    DirectionDef,
    IndicatorDef,
    Methodology,
    StationResult,
    compute_benchmarks,
    compute_period,
    rank_map,
)

ROLE_STATION = "station_chief"
ROLE_GROUP = "group_head"


@dataclass
class MethodologyBundle:
    orm: m.MethodologyVersion
    pure: Methodology
    indicators: dict[int, m.Indicator]
    direction_names: dict[str, str]


@dataclass
class PeriodData:
    period: m.ReportingPeriod
    results: list[StationResult]
    by_station: dict[int, StationResult]
    benchmarks: Benchmarks
    flags: dict[int, m.StationPeriodAssessment]
    class_of: dict[int, int]
    class_bench: dict[int, Benchmarks]
    class_rank: dict[int, int]
    # Ошибки обмена: показатели, данные по которым не поступили (station_id → indicator_id),
    # и подставленные вместо них значения за прошлый период
    missing: dict[int, list[int]] = field(default_factory=dict)
    carried: dict[int, dict[int, int]] = field(default_factory=dict)


def get_methodology(db: Session, methodology_id: int | None) -> MethodologyBundle:
    stmt = select(m.MethodologyVersion).options(
        selectinload(m.MethodologyVersion.directions).selectinload(m.Direction.indicators)
    )
    if methodology_id is not None:
        stmt = stmt.where(m.MethodologyVersion.id == methodology_id)
    else:
        stmt = stmt.where(m.MethodologyVersion.is_active.is_(True)).order_by(m.MethodologyVersion.id.desc())
    meth = db.scalars(stmt).first()
    if meth is None:
        raise HTTPException(404, "Методика не найдена")
    directions: list[DirectionDef] = []
    indicators: list[IndicatorDef] = []
    orm_ind: dict[int, m.Indicator] = {}
    for d in sorted(meth.directions, key=lambda x: x.sort_order):
        directions.append(DirectionDef(d.code, d.name, d.sort_order))
        for i in sorted(d.indicators, key=lambda x: x.sort_order):
            indicators.append(
                IndicatorDef(i.id, i.code, i.name, d.code, Decimal(i.weight), i.max_score, i.sort_order)
            )
            orm_ind[i.id] = i
    return MethodologyBundle(
        orm=meth,
        pure=Methodology(tuple(directions), tuple(indicators)),
        indicators=orm_ind,
        direction_names={d.code: d.name for d in directions},
    )


def get_period(db: Session, period_id: int) -> m.ReportingPeriod:
    period = db.get(m.ReportingPeriod, period_id)
    if period is None:
        raise HTTPException(404, "Период не найден")
    return period


def get_station(db: Session, station_id: int) -> m.Station:
    station = db.get(m.Station, station_id)
    if station is None:
        raise HTTPException(404, "Станция не найдена")
    return station


def dcs_stations(db: Session, dcs_id: int) -> list[m.Station]:
    return list(db.scalars(select(m.Station).where(m.Station.dcs_id == dcs_id).order_by(m.Station.name)))


def load_period(db: Session, bundle: MethodologyBundle, period: m.ReportingPeriod, dcs_id: int) -> PeriodData:
    stations = dcs_stations(db, dcs_id)
    ids = [s.id for s in stations]
    assessments = db.scalars(
        select(m.StationPeriodAssessment)
        .options(selectinload(m.StationPeriodAssessment.scores))
        .where(
            m.StationPeriodAssessment.period_id == period.id,
            m.StationPeriodAssessment.methodology_id == bundle.orm.id,
            m.StationPeriodAssessment.station_id.in_(ids),
        )
    ).all()
    by_station_assessment = {a.station_id: a for a in assessments}
    all_ids = list(bundle.indicators)
    raw = {
        st.id: ({sc.indicator_id: sc.score for sc in a.scores} if (a := by_station_assessment.get(st.id)) else {})
        for st in stations
    }
    missing = {sid: [i for i in all_ids if sc.get(i) is None] for sid, sc in raw.items()}
    missing = {sid: v for sid, v in missing.items() if v}
    # Нет данных — это сбой обмена, а не повод исключать станцию: берём значение за прошлый период
    carried: dict[int, dict[int, int]] = {}
    if missing:
        prev = prev_period(db, period)
        if prev is not None:
            prev_rows = db.execute(
                select(m.StationPeriodAssessment.station_id, m.IndicatorScore.indicator_id, m.IndicatorScore.score)
                .join(m.IndicatorScore, m.IndicatorScore.assessment_id == m.StationPeriodAssessment.id)
                .where(
                    m.StationPeriodAssessment.period_id == prev.id,
                    m.StationPeriodAssessment.methodology_id == bundle.orm.id,
                    m.StationPeriodAssessment.station_id.in_(list(missing)),
                )
            ).all()
            prev_scores = {(sid, iid): sc for sid, iid, sc in prev_rows}
            for sid, ids in missing.items():
                vals = {i: prev_scores[(sid, i)] for i in ids if prev_scores.get((sid, i)) is not None}
                if vals:
                    carried[sid] = vals
                    raw[sid].update(vals)
    inputs: list[AssessmentInput] = []
    for st in stations:
        a = by_station_assessment.get(st.id)
        if a is None:
            inputs.append(AssessmentInput(station_id=st.id, scores=raw[st.id]))
            continue
        inputs.append(
            AssessmentInput(
                station_id=st.id,
                scores=raw[st.id],
                has_safety_event=a.has_safety_event,
                has_injury=a.has_injury,
                has_securing_violation=a.has_securing_violation,
            )
        )
    results, bench = compute_period(bundle.pure, inputs)
    class_of = {st.id: st.station_class for st in stations}
    class_bench: dict[int, Benchmarks] = {}
    class_rank: dict[int, int] = {}
    for cls in sorted(set(class_of.values())):
        group = [r for r in results if class_of[r.station_id] == cls]
        class_bench[cls] = compute_benchmarks(bundle.pure, group)
        class_rank.update(rank_map(group))
    return PeriodData(
        period=period,
        results=results,
        by_station={r.station_id: r for r in results},
        benchmarks=bench,
        flags=by_station_assessment,
        class_of=class_of,
        class_bench=class_bench,
        class_rank=class_rank,
        missing=missing,
        carried=carried,
    )


def periods_of_type(db: Session, period_type: str) -> list[m.ReportingPeriod]:
    return list(
        db.scalars(
            select(m.ReportingPeriod)
            .where(m.ReportingPeriod.period_type == period_type)
            .order_by(m.ReportingPeriod.sort_order)
        )
    )


def series_until(db: Session, period: m.ReportingPeriod, limit: int | None = None) -> list[m.ReportingPeriod]:
    """Периоды того же типа до выбранного включительно (последние limit штук)."""
    items = [p for p in periods_of_type(db, period.period_type) if p.sort_order <= period.sort_order]
    return items[-limit:] if limit else items


def load_series(
    db: Session, bundle: MethodologyBundle, periods: list[m.ReportingPeriod], dcs_id: int,
    cache: dict[int, PeriodData] | None = None,
) -> list[PeriodData]:
    cache = {} if cache is None else cache
    out = []
    for p in periods:
        if p.id not in cache:
            cache[p.id] = load_period(db, bundle, p, dcs_id)
        out.append(cache[p.id])
    return out


def prev_period(db: Session, period: m.ReportingPeriod) -> m.ReportingPeriod | None:
    return db.scalar(
        select(m.ReportingPeriod).where(
            m.ReportingPeriod.period_type == period.period_type,
            m.ReportingPeriod.sort_order == period.sort_order - 1,
        )
    )


def is_current(period: m.ReportingPeriod) -> bool:
    """Период ещё идёт: данные в нём обновляются автоматически по мере поступления."""
    return period.start_date <= now().date() <= period.end_date


def data_as_of(period: m.ReportingPeriod) -> datetime:
    """На какой момент актуальны данные периода: для текущего — последняя синхронизация, для прошлых — конец периода."""
    if is_current(period):
        return now()
    return datetime.combine(period.end_date, datetime.max.time()).replace(microsecond=0, second=0)


@dataclass
class DayState:
    day: date
    results: list[StationResult]
    by_station: dict[int, StationResult]
    benchmarks: Benchmarks
    class_bench: dict[int, Benchmarks]


def period_events(db: Session, period: m.ReportingPeriod, station_ids: list[int]) -> list[m.IndicatorEvent]:
    return list(db.scalars(
        select(m.IndicatorEvent)
        .where(m.IndicatorEvent.period_id == period.id, m.IndicatorEvent.station_id.in_(station_ids))
        .order_by(m.IndicatorEvent.occurred_at, m.IndicatorEvent.id)
    ))


def daily_states(
    db: Session, bundle: MethodologyBundle, data: PeriodData, dcs_id: int,
    cache: dict[int, PeriodData] | None = None,
) -> list[DayState]:
    """Ход итогов по дням месяца: от итога прошлого месяца применяются изменения показателей
    в порядке поступления. Для месяцев без событий (закрыты до автоматической подгрузки) — пусто."""
    period = data.period
    if period.period_type != "month":
        return []
    events = period_events(db, period, list(data.by_station))
    prev = prev_period(db, period)
    if not events or prev is None:
        return []
    base = load_series(db, bundle, [prev], dcs_id, cache)[0]
    state: dict[int, dict[int, int | None]] = {}
    for sid in data.by_station:
        a = base.flags.get(sid)
        state[sid] = {sc.indicator_id: sc.score for sc in a.scores} if a else {}
    end = min(period.end_date, now().date())
    out: list[DayState] = []
    i = 0
    d = period.start_date
    while d <= end:
        while i < len(events) and events[i].occurred_at.date() <= d:
            e = events[i]
            state[e.station_id][e.indicator_id] = e.new_score
            i += 1
        inputs = []
        for sid, scores in state.items():
            a = data.flags.get(sid)
            inputs.append(AssessmentInput(
                station_id=sid, scores=dict(scores),
                has_safety_event=bool(a and a.has_safety_event), has_injury=bool(a and a.has_injury),
                has_securing_violation=bool(a and a.has_securing_violation),
            ))
        results, bench = compute_period(bundle.pure, inputs)
        cb = {}
        for cls in sorted(set(data.class_of.values())):
            cb[cls] = compute_benchmarks(bundle.pure, [r for r in results if data.class_of[r.station_id] == cls])
        out.append(DayState(d, results, {r.station_id: r for r in results}, bench, cb))
        d += timedelta(days=1)
    return out


def year_ago(db: Session, period: m.ReportingPeriod) -> m.ReportingPeriod | None:
    start = period.start_date.replace(year=period.start_date.year - 1)
    return db.scalar(
        select(m.ReportingPeriod).where(
            m.ReportingPeriod.period_type == period.period_type, m.ReportingPeriod.start_date == start
        )
    )


# ----------------------------- доступ по ролям ----------------------------- #
def user_dcs_id(user: m.User) -> int:
    if user.dcs_id:
        return user.dcs_id
    if user.station:
        return user.station.dcs_id
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Пользователь не привязан к ДЦС")


def can_view_station(user: m.User, station: m.Station) -> bool:
    if user.role == ROLE_STATION:
        return station.id == user.station_id
    return station.dcs_id == user_dcs_id(user)


def default_station_id(db: Session, user: m.User) -> int:
    if user.station_id:
        return user.station_id
    first = db.scalar(select(m.Station).where(m.Station.dcs_id == user_dcs_id(user)).order_by(m.Station.name))
    if first is None:
        raise HTTPException(404, "В ДЦС нет станций")
    return first.id


def station_for_view(db: Session, user: m.User, station_id: int | None) -> m.Station:
    station = get_station(db, station_id or default_station_id(db, user))
    if not can_view_station(user, station):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет доступа к данным этой станции")
    return station


def dcs_for(db: Session, user: m.User) -> m.DcsUnit:
    dcs = db.get(m.DcsUnit, user_dcs_id(user))
    if dcs is None:
        raise HTTPException(404, "ДЦС не найден")
    return dcs
