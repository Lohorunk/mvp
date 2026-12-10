from __future__ import annotations

import statistics
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.scoring import (
    ZONE_GOOD,
    ZONE_LOW,
    ZONE_NODATA,
    ZONE_RESERVE,
    q1,
    zone_for_pct,
)
from app.scoring import BASELINE_SCORE
from app.serializers import data_issue, dcs_out, f1, f2, period_out, sync_rows
from app.services import (
    data_as_of, dcs_for, dcs_stations, get_methodology, get_period, is_current, load_series, series_until,
)

router = APIRouter(prefix="/api/analytics", tags=["Аналитика"])


@router.get("/heatmap", response_model=s.HeatmapOut, summary="Матрица «Станция × 4 направления» и зоны светофора")
def heatmap(
    period_id: int = Query(...),
    methodology_id: int | None = Query(None),
    station_class: int | None = Query(None, ge=3, le=5),
    station_id: int | None = Query(None, description="Станция, которую выделить на распределении"),
    db: Session = Depends(get_db),
    user: m.User = Depends(get_current_user),
) -> s.HeatmapOut:
    period = get_period(db, period_id)
    bundle = get_methodology(db, methodology_id)
    dcs = dcs_for(db, user)
    series = load_series(db, bundle, series_until(db, period, 12), dcs.id)
    data = series[-1]
    bench = data.benchmarks
    stations = {st.id: st for st in dcs_stations(db, dcs.id)}
    meth = bundle.pure

    rows: list[s.HeatRow] = []
    for r in data.results:
        st = stations[r.station_id]
        if station_class and st.station_class != station_class:
            continue
        rows.append(
            s.HeatRow(
                station_id=st.id,
                station_name=st.name,
                station_class=st.station_class,
                is_average=False,
                total_score=f2(r.total_score),
                total_pct=f1(r.pct),
                total_zone=r.zone,
                rank=r.rank,
                penalty_reasons=r.penalty_reasons,
                data_issue=data_issue(bundle, data, st.id),
                penalty=f2(r.penalty),
                cells=[
                    s.HeatCell(
                        direction_code=d.code, pct=f1(d.pct), zone=zone_for_pct(d.pct),
                        contribution=f2(d.contribution), max_contribution=f2(d.max_contribution),
                    )
                    for d in r.directions
                ],
            )
        )
    rows.sort(key=lambda x: (x.rank or 0, -(x.total_score or 0), x.station_name))

    avg_pct = q1(bench.dcs_avg_score * 100 / meth.max_total) if bench.dcs_avg_score is not None else None
    average_row = s.HeatRow(
        station_id=None,
        station_name="Среднее по ДЦС",
        station_class=None,
        is_average=True,
        total_score=f2(bench.dcs_avg_score),
        total_pct=f1(avg_pct),
        total_zone=zone_for_pct(avg_pct),
        rank=None,
        note=f"{bench.total_count} станций",
        cells=[
            s.HeatCell(
                direction_code=d.code,
                pct=f1(bench.dcs_avg_direction_pct.get(d.code, Decimal(0))),
                zone=zone_for_pct(bench.dcs_avg_direction_pct.get(d.code)),
                contribution=f2(bench.dcs_avg_direction_contribution.get(d.code, Decimal(0))),
                max_contribution=f2(meth.direction_max(d.code)),
            )
            for d in meth.directions
        ],
    )

    # Распределение по зонам и проблемные показатели — по выбранному набору станций
    considered = [
        r for r in data.results
        if (not station_class or stations[r.station_id].station_class == station_class)
    ]
    zone_counts = {ZONE_GOOD: 0, ZONE_RESERVE: 0, ZONE_LOW: 0, ZONE_NODATA: 0}
    penalized = 0
    for r in data.results:
        if station_class and stations[r.station_id].station_class != station_class:
            continue
        zone_counts[r.zone] += 1
        penalized += r.penalty > 0

    weak: list[s.WeakIndicator] = []
    for idx, ind in enumerate(meth.indicators):
        vals = [r.indicators[idx] for r in considered]
        if not vals:
            continue
        below = sum(1 for v in vals if v.lost_contribution > 0)
        pct = sum((Decimal(v.score or 0) for v in vals), Decimal(0)) * 100 / (ind.max_score * len(vals))
        weak.append(
            s.WeakIndicator(
                code=ind.code,
                name=ind.name,
                source_system=bundle.indicators[ind.id].source_system,
                weight=f2(ind.weight),
                stations_below_max=below,
                stations_considered=len(vals),
                dcs_avg_pct=f1(q1(pct)),
                total_lost=f2(sum((v.lost_contribution for v in vals), Decimal(0))),
            )
        )
    weak.sort(key=lambda w: (-w.stations_below_max, -w.total_lost, w.code))
    in_cls = (lambda sid: stations[sid].station_class == station_class) if station_class else (lambda sid: True)

    # Сколько станций на норме (итог ≥ 4,00) — за 12 периодов
    norm_history = []
    for pd in series:
        vals = [r for r in pd.results if in_cls(r.station_id)]
        avg = sum((r.total_score for r in vals), Decimal(0)) / len(vals) if vals else None
        norm_history.append(s.NormPoint(
            period_id=pd.period.id, label=pd.period.label, total=len(vals),
            at_norm=sum(1 for r in vals if r.total_score >= BASELINE_SCORE), avg_score=f2(avg),
            is_current=is_current(pd.period),
        ))

    # Распределение итогов: среднее, σ и положение каждой станции (для кривой нормального распределения)
    distribution = None
    if len(considered) >= 2:
        vals = [float(r.total_score) for r in considered]
        mu, sd = statistics.fmean(vals), statistics.pstdev(vals)
        step = Decimal("0.25")
        lo = min(Decimal("2.00"), (min(r.total_score for r in considered) / step).to_integral_value(rounding="ROUND_FLOOR") * step)
        bins = []
        while lo < Decimal("5.00"):
            hi = lo + step
            names = [stations[r.station_id].name for r in considered
                     if lo <= r.total_score < hi or (hi == Decimal("5.00") and r.total_score == hi)]
            bins.append(s.HistBin(lo=f2(lo), hi=f2(hi), count=len(names), stations=names))
            lo = hi
        distribution = s.DistributionOut(
            mean=round(mu, 2), std=round(sd, 2), median=round(statistics.median(vals), 2), bins=bins,
            stations=sorted((
                s.DistStation(station_id=r.station_id, station_name=stations[r.station_id].name,
                              score=f2(r.total_score), z=round((float(r.total_score) - mu) / sd, 2) if sd else 0.0,
                              penalty=f2(r.penalty))
                for r in considered), key=lambda x: (x.score, x.station_name)),
        )

    # Качество данных: станции с неполными данными
    incomplete = []
    for sid, ids in data.missing.items():
        if not in_cls(sid):
            continue
        r = data.by_station[sid]
        inds = [bundle.indicators[i] for i in ids]
        incomplete.append(s.IncompleteStation(
            station_id=sid, station_name=stations[sid].name, filled=r.total_indicators - len(ids),
            total=r.total_indicators, missing=[i.code for i in sorted(inds, key=lambda x: x.sort_order)],
            sources=sorted({i.source_system for i in inds}), carried=bool(data.carried.get(sid)),
        ))

    return s.HeatmapOut(
        period=period_out(period),
        dcs=dcs_out(dcs),
        directions=[
            s.HeatDirection(code=d.code, name=d.name, max_contribution=f2(meth.direction_max(d.code)))
            for d in meth.directions
        ],
        average_row=average_row,
        rows=rows,
        zone_counts=zone_counts,
        penalized_count=penalized,
        top_weak_indicators=weak[:3],
        weak_indicators=weak,
        norm_history=norm_history,
        distribution=distribution,
        incomplete=incomplete,
        syncs=sync_rows(db, bundle),
        data_as_of=data_as_of(period).isoformat(timespec="minutes"),
    )
