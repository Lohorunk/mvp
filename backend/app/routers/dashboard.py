from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.scoring import BASELINE_PCT, BASELINE_SCORE, MAX_TOTAL, rank_map, top_losses, zone_for_pct
from app.serializers import (
    data_issue,
    dcs_out,
    event_out,
    f1,
    f2,
    indicator_row,
    methodology_out,
    period_out,
    station_out,
    sync_rows,
)
from app.services import (
    daily_states,
    data_as_of,
    get_methodology,
    get_period,
    load_series,
    period_events,
    series_until,
    station_for_view,
    year_ago,
)

router = APIRouter(prefix="/api", tags=["Обзор станции"])

SPARK_LEN = 12
HISTORY_LEN = 24


def _delta(a: Decimal | None, b: Decimal | None) -> float | None:
    return None if a is None or b is None else f2(a - b)


@router.get("/dashboard", response_model=s.DashboardOut, summary="Все данные главного экрана станции")
def dashboard(
    period_id: int = Query(..., description="ID отчётного периода (месяц или квартал)"),
    station_id: int | None = Query(None, description="ID станции; по умолчанию — станция пользователя"),
    methodology_id: int | None = Query(None, description="ID методики; по умолчанию — активная"),
    db: Session = Depends(get_db),
    user: m.User = Depends(get_current_user),
) -> s.DashboardOut:
    station = station_for_view(db, user, station_id)
    period = get_period(db, period_id)
    bundle = get_methodology(db, methodology_id)
    cls = station.station_class
    cache: dict = {}

    periods = series_until(db, period, HISTORY_LEN)
    series = load_series(db, bundle, periods, station.dcs_id, cache)
    data = series[-1]
    prev = series[-2] if len(series) > 1 else None
    res = data.by_station[station.id]
    bench = data.benchmarks
    gbench = data.class_bench[cls]
    ya_period = year_ago(db, period)
    ya = load_series(db, bundle, [ya_period], station.dcs_id, cache)[0] if ya_period else None

    def has_value(pd) -> bool:
        r = pd.by_station[station.id]
        return r.filled > 0 or bool(pd.carried.get(station.id))

    history: list[s.HistoryPoint] = []
    for pd in series:
        r = pd.by_station[station.id]
        avg = pd.benchmarks.dcs_avg_score
        ok = has_value(pd)
        history.append(
            s.HistoryPoint(
                period_id=pd.period.id,
                label=pd.period.label,
                station_score=f2(r.total_score) if ok else None,
                dcs_avg_score=f2(avg),
                baseline_score=float(BASELINE_SCORE),
                gap=f2(r.total_score - avg) if (ok and avg is not None) else None,
                rank=r.rank,
                group_avg_score=f2(pd.class_bench[cls].dcs_avg_score),
                rank_group=pd.class_rank.get(station.id),
            )
        )

    # Изменения показателей станции, пришедшие с автоматической подгрузкой
    events = [e for e in period_events(db, period, [station.id])]
    last_change = {e.indicator_id: e for e in events}

    assessment = data.flags.get(station.id)
    score_rows = {sc.indicator_id: sc for sc in assessment.scores} if assessment else {}
    spark_series = series[-SPARK_LEN:]
    rows: list[s.IndicatorRow] = []
    for idx, r in enumerate(res.indicators):
        iid = r.indicator.id
        row = indicator_row(
            r, bundle.indicators[iid], bundle.direction_names[r.indicator.direction_code],
            bench.dcs_avg_indicator_pct.get(iid), score_rows.get(iid),
        )
        streak = 0
        for pd in reversed(series):
            x = pd.by_station[station.id].indicators[idx]
            if x.score is not None and x.lost_contribution > 0:
                streak += 1
            else:
                break
        row.loss_streak = streak
        row.spark = [f1(pd.by_station[station.id].indicators[idx].pct) for pd in spark_series]
        row.group_avg_pct = f1(gbench.dcs_avg_indicator_pct.get(iid))
        if iid in data.missing.get(station.id, []):
            row.no_data = True
            row.carried = iid in data.carried.get(station.id, {})
        if iid in last_change:
            row.last_change = event_out(last_change[iid], station, bundle.indicators[iid])
        rows.append(row)
    rows_by_id = {row.id: row for row in rows}

    directions = []
    for d in res.directions:
        avg_pct = bench.dcs_avg_direction_pct.get(d.code)
        g_pct = gbench.dcs_avg_direction_pct.get(d.code)
        directions.append(
            s.DirectionOut(
                code=d.code,
                name=d.name,
                contribution=f2(d.contribution),
                max_contribution=f2(d.max_contribution),
                pct=f1(d.pct),
                zone=zone_for_pct(d.pct),
                dcs_avg_pct=f1(avg_pct),
                dcs_avg_contribution=f2(bench.dcs_avg_direction_contribution.get(d.code)),
                delta_vs_dcs_pct=f1(d.pct - avg_pct) if avg_pct is not None else None,
                baseline_pct=float(BASELINE_PCT),
                lost_contribution=f2(
                    sum(
                        (x.lost_contribution for x in res.indicators
                         if x.indicator.direction_code == d.code and x.score is not None),
                        Decimal(0),
                    )
                ),
                group_avg_pct=f1(g_pct),
                delta_vs_group_pct=f1(d.pct - g_pct) if g_pct is not None else None,
            )
        )

    # Ход итога по дням (для месяцев с автоматической подгрузкой)
    days = daily_states(db, bundle, data, station.dcs_id, cache)
    daily = []
    for ds in days:
        r = ds.by_station[station.id]
        ok = True
        daily.append(s.DailyPoint(
            date=ds.day.isoformat(), station_score=f2(r.total_score) if ok else None,
            group_avg_score=f2(ds.class_bench[cls].dcs_avg_score), dcs_avg_score=f2(ds.benchmarks.dcs_avg_score),
            rank_group=rank_map([x for x in ds.results if data.class_of[x.station_id] == cls]).get(station.id),
            baseline_score=float(BASELINE_SCORE),
        ))
    week_ago = None
    if days:
        target = days[-1].day - timedelta(days=7)
        week_ago = next((p for p in daily if p.date == target.isoformat()), None)
        if week_ago is None and target < days[0].day and prev is not None and has_value(prev):
            week_ago = s.DailyPoint(
                date=target.isoformat(), station_score=f2(prev.by_station[station.id].total_score),
                group_avg_score=None, dcs_avg_score=None, rank_group=prev.class_rank.get(station.id),
                baseline_score=float(BASELINE_SCORE),
            )

    losses = top_losses(res)
    prev_r = prev.by_station[station.id] if prev else None
    prev_ok = prev is not None and has_value(prev)
    prev_rank = prev_r.rank if prev_r else None
    prev_rank_g = prev.class_rank.get(station.id) if prev else None
    rank_g = data.class_rank.get(station.id)
    ya_r = ya.by_station[station.id] if ya else None
    ya_ok = ya is not None and has_value(ya)
    cur_ok = has_value(data)
    kpi = s.KpiOut(
        total_score=f2(res.total_score),
        max_score=float(MAX_TOTAL),
        pct=f1(res.pct),
        zone=res.zone,
        rank=res.rank,
        rank_total=bench.eligible_count,
        stations_total=bench.total_count,
        prev_rank=prev_rank,
        rank_change=(prev_rank - res.rank) if (prev_rank and res.rank) else None,
        prev_period_label=prev.period.label if prev else None,
        dcs_avg_score=f2(bench.dcs_avg_score),
        delta_vs_dcs_avg=_delta(res.total_score, bench.dcs_avg_score),
        baseline_score=float(BASELINE_SCORE),
        delta_vs_baseline=f2(res.total_score - BASELINE_SCORE),
        lost_total=f2(res.lost_total),
        indicators_below_max=len(losses),
        filled=res.total_indicators - len(data.missing.get(station.id, [])),
        total_indicators=res.total_indicators,
        data_issue=data_issue(bundle, data, station.id),
        penalty=f2(res.penalty),
        base_score=f2(res.base_score),
        penalty_reasons=res.penalty_reasons,
        group_label=f"{cls} класс",
        rank_group=rank_g,
        rank_group_total=gbench.eligible_count,
        prev_rank_group=prev_rank_g,
        rank_group_change=(prev_rank_g - rank_g) if (prev_rank_g and rank_g) else None,
        group_avg_score=f2(gbench.dcs_avg_score),
        delta_vs_group_avg=_delta(res.total_score, gbench.dcs_avg_score) if cur_ok else None,
        prev_total_score=f2(prev_r.total_score) if prev_ok else None,
        delta_vs_prev=_delta(res.total_score, prev_r.total_score) if (prev_ok and cur_ok) else None,
        year_ago_label=ya.period.label if ya else None,
        year_ago_score=f2(ya_r.total_score) if ya_ok else None,
        delta_vs_year_ago=_delta(res.total_score, ya_r.total_score) if (ya_ok and cur_ok) else None,
        score_7d_ago=week_ago.station_score if week_ago else None,
        delta_7d=f2(res.total_score - Decimal(str(week_ago.station_score)))
        if (week_ago and week_ago.station_score is not None and cur_ok) else None,
        rank_group_7d_ago=week_ago.rank_group if week_ago else None,
    )
    return s.DashboardOut(
        station=station_out(station),
        period=period_out(period),
        methodology=methodology_out(bundle.orm),
        dcs=dcs_out(station.dcs),
        kpi=kpi,
        directions=directions,
        top_losses=[rows_by_id[x.indicator.id] for x in losses],
        history=history,
        indicators=rows,
        prev_period_label=prev.period.label if prev else None,
        events=[event_out(e, station, bundle.indicators[e.indicator_id]) for e in reversed(events)],
        daily=daily,
        syncs=sync_rows(db, bundle),
        data_as_of=data_as_of(period).isoformat(timespec="minutes"),
    )
