from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.scoring import BASELINE_SCORE, MAX_TOTAL, MIN_STEP
from app.serializers import data_issue, dcs_out, f1, f2, period_out
from app.services import (
    can_view_station,
    data_as_of,
    dcs_for,
    dcs_stations,
    get_methodology,
    get_period,
    get_station,
    load_series,
    series_until,
)

router = APIRouter(prefix="/api", tags=["Рейтинг ДЦС"])

SPARK_LEN = 12


def build_ratings(
    db: Session, user: m.User, period_id: int, methodology_id: int | None, station_id: int | None,
    scope: str, station_class: int | None,
) -> tuple[s.RatingsOut, list]:
    period = get_period(db, period_id)
    bundle = get_methodology(db, methodology_id)
    dcs = dcs_for(db, user)
    focus_id = station_id or user.station_id
    focus = get_station(db, focus_id) if focus_id else None
    stations = {st.id: st for st in dcs_stations(db, dcs.id)}

    series = load_series(db, bundle, series_until(db, period, SPARK_LEN), dcs.id)
    data = series[-1]
    prev = series[-2] if len(series) > 1 else None

    scope_cls = (station_class or (focus.station_class if focus else None)) if scope == "class" else None
    in_scope = (lambda st: st.station_class == scope_cls) if scope_cls else (lambda st: True)
    bench = data.class_bench[scope_cls] if scope_cls else data.benchmarks

    def rank_of(pd, sid):
        return pd.class_rank.get(sid) if scope_cls else pd.by_station[sid].rank

    scoped = [r for r in data.results if in_scope(stations[r.station_id])]
    rank_counts = Counter(rank_of(data, r.station_id) for r in scoped if r.is_eligible)
    ordered = sorted((r for r in scoped if r.is_eligible), key=lambda r: -r.total_score)
    close: set[int] = set()
    for a, b in zip(ordered, ordered[1:]):
        gap = a.total_score - b.total_score
        if Decimal(0) < gap < MIN_STEP:
            close.update({a.station_id, b.station_id})

    rows: list[s.RatingRow] = []
    progress: list[s.ProgressRow] = []
    for r in scoped:
        st = stations[r.station_id]
        rank = rank_of(data, st.id)
        pr = prev.by_station[st.id] if prev else None
        prev_rank = rank_of(prev, st.id) if prev else None
        both = pr is not None and pr.is_eligible and r.is_eligible
        change = f2(r.total_score - pr.total_score) if both else None
        rows.append(
            s.RatingRow(
                station_id=st.id,
                station_name=st.name,
                station_class=st.station_class,
                rank=rank,
                is_tie=rank is not None and rank_counts[rank] > 1,
                total_score=f2(r.total_score),
                pct=f1(r.pct),
                zone=r.zone,
                delta_vs_dcs_avg=f2(r.total_score - bench.dcs_avg_score) if bench.dcs_avg_score is not None else None,
                penalty_reasons=r.penalty_reasons,
                data_issue=data_issue(bundle, data, st.id),
                penalty=f2(r.penalty),
                filled=r.total_indicators - len(data.missing.get(st.id, [])),
                total_indicators=r.total_indicators,
                rank_all=r.rank,
                prev_rank=prev_rank,
                rank_change=(prev_rank - rank) if (prev_rank and rank) else None,
                score_change=change,
                spark=[
                    f2(pd.by_station[st.id].total_score) for pd in series
                ],
                is_close=st.id in close,
                can_open=can_view_station(user, st),
            )
        )
        if both and change and change > 0:
            progress.append(s.ProgressRow(
                station_id=st.id, station_name=st.name, station_class=st.station_class,
                total_score=f2(r.total_score), prev_score=f2(pr.total_score), score_change=change, rank=rank,
            ))
    rows.sort(key=lambda x: (x.rank or 0, -x.total_score, x.station_name))
    progress.sort(key=lambda x: (-x.score_change, x.station_name))

    mine = data.by_station.get(focus.id) if focus else None
    summary = s.RatingSummary(
        leader_name=", ".join(stations[i].name for i in bench.leader_station_ids) or None,
        leader_score=f2(bench.leader_score),
        dcs_avg_score=f2(bench.dcs_avg_score),
        dcs_median_score=f2(bench.dcs_median_score),
        your_station_id=focus.id if focus else None,
        your_score=f2(mine.total_score) if mine else None,
        your_rank=rank_of(data, focus.id) if focus else None,
        eligible_count=bench.eligible_count,
        total_count=bench.total_count,
        baseline_score=float(BASELINE_SCORE),
        max_score=float(MAX_TOTAL),
        scope="class" if scope_cls else "all",
        scope_label=f"{scope_cls} класс" if scope_cls else "Весь ДЦС",
        prev_period_label=prev.period.label if prev else None,
        min_step=float(MIN_STEP),
    )
    out = s.RatingsOut(period=period_out(period), dcs=dcs_out(dcs), summary=summary, rows=rows,
                       top_progress=progress[:5], data_as_of=data_as_of(period).isoformat(timespec="minutes"))
    return out, series


@router.get("/ratings", response_model=s.RatingsOut, summary="Рейтинг станций ДЦС за период")
def ratings(
    period_id: int = Query(...),
    methodology_id: int | None = Query(None),
    station_id: int | None = Query(None, description="Станция, которую выделить как «Ваша станция»"),
    scope: Literal["all", "class"] = Query("all", description="all — весь ДЦС, class — внутри класса станции"),
    station_class: int | None = Query(None, ge=3, le=5),
    search: str | None = Query(None, max_length=100),
    db: Session = Depends(get_db),
    user: m.User = Depends(get_current_user),
) -> s.RatingsOut:
    out, _ = build_ratings(db, user, period_id, methodology_id, station_id, scope, station_class)
    rows = out.rows
    if station_class and scope == "all":
        rows = [x for x in rows if x.station_class == station_class]
    if search:
        needle = search.strip().lower().replace("ё", "е")
        rows = [x for x in rows if needle in x.station_name.lower().replace("ё", "е")]
    out.rows = rows
    return out
